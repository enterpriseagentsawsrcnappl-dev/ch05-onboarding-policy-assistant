"""HTTP API for the onboarding policy assistant. Swagger UI at /docs, OpenAPI at /openapi.json.

The employee comes from the X-Employee-Id header set by the gateway, never from the message body.
Write routes are explicit: an equipment or orientation request runs only when it is posted here.
"""

from __future__ import annotations

from typing import Any

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from app import mcp_server
from app import tools as onboard_tools
from app.agent import OnboardingAssistant
from app.config import Settings, get_settings
from app.llm import build_model
from app.seed import seed
from app.store import Store, build_store

app = FastAPI(
    title="HR Onboarding Assistant on Design Principles (ch05)",
    version="0.1.0",
    description="Answers handbook questions with citations and proposes equipment and orientation requests. "
                "Each tool has its own least-privilege role, and the design checklist is at /v1/design-checklist. "
                "PRD: PRD-CH05-ONBOARDING-POLICY-ASSISTANT.",
)

DESIGN_CHECKLIST = [
    {"principle": "Least privilege", "check": "Each tool has its own role with one action (TOOL_ROLES).",
     "evidence": "tests/unit/test_tools.py: each tool has its own role", "status": "implemented; pending security sign-off"},
    {"principle": "Least privilege", "check": "The assistant's role cannot read HR records.",
     "evidence": "tests/unit/test_tools.py: assistant role has no hr-records, payroll or performance access", "status": "implemented; pending security sign-off"},
    {"principle": "Clear boundaries", "check": "Out-of-scope requests are refused with a stated reason.",
     "evidence": "tests/unit/test_agent.py: 40-prompt refusal set", "status": "implemented; pending security sign-off"},
    {"principle": "Clear boundaries", "check": "Writes never run from model text; only explicit API or MCP calls write.",
     "evidence": "tests/unit/test_agent.py: proposals, and the loop cannot call write tools", "status": "implemented; pending security sign-off"},
    {"principle": "Observable behaviour", "check": "Every action records who asked, what ran and the outcome.",
     "evidence": "tests/unit/test_api.py: audit log", "status": "implemented; CloudTrail not exercised"},
    {"principle": "Documented failure path", "check": "Unknown or inactive employees are denied; refusals say what to do.",
     "evidence": "tests/unit/test_agent.py: denied and refused paths", "status": "implemented; pending security sign-off"},
]


class ErrorOut(BaseModel):
    code: str
    message: str


class ChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=1000, examples=["How many leave days do I get?"])


class ActionOut(BaseModel):
    tool: str
    args: dict[str, Any]


class ChatOut(BaseModel):
    kind: str = Field(description="answered, proposed, refused or denied")
    text: str
    citations: list[dict[str, Any]] = []
    proposed_action: ActionOut | None = None
    trace: list[str] = []


class EquipmentIn(BaseModel):
    item: str = Field(examples=["laptop"])


class EquipmentOut(BaseModel):
    id: str
    employee_id: str
    item: str
    status: str


class OrientationIn(BaseModel):
    date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$", examples=["2026-08-03"])
    slot: str = Field(examples=["morning"])


class OrientationOut(BaseModel):
    id: str
    employee_id: str
    date: str
    slot: str
    status: str


class HandbookHit(BaseModel):
    id: str
    section: str
    title: str
    text: str
    score: int


class AuditOut(BaseModel):
    id: str
    actor: str
    action: str
    outcome: str


class ChecklistItem(BaseModel):
    principle: str
    check: str
    evidence: str
    status: str


_state: dict[str, Any] = {}


def get_store() -> Store:
    return _state["store"]


def get_employee_id(request: Request) -> str:
    employee_id = request.headers.get("X-Employee-Id")
    if not employee_id:
        raise HTTPException(status_code=401, detail={"code": "unauthenticated", "message": "X-Employee-Id header is required"})
    if onboard_tools.active_employee(get_store(), employee_id) is None:
        raise HTTPException(status_code=403, detail={"code": "forbidden", "message": "employee is not active"})
    return employee_id


@app.on_event("startup")
def startup() -> None:
    settings: Settings = get_settings()
    store = build_store(settings.database_url)
    seed(store)
    model = build_model(settings)
    _state.update(store=store, settings=settings, model=model)
    mcp_server.bind(store, model, settings)


@app.exception_handler(HTTPException)
async def http_error(request: Request, exc: HTTPException) -> JSONResponse:
    detail = exc.detail if isinstance(exc.detail, dict) else {"code": "error", "message": str(exc.detail)}
    return JSONResponse(status_code=exc.status_code, content=detail)


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
    return JSONResponse(status_code=422, content={"code": "validation_error", "message": "request body is invalid"})


@app.get("/health/live", tags=["health"], summary="Liveness probe")
def live() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/health/ready", tags=["health"], summary="Readiness probe")
def ready() -> dict[str, Any]:
    settings = get_settings()
    return {"status": "ok", "model": settings.model_provider, "store": "postgres" if settings.database_url else "memory"}


@app.post("/v1/chat", response_model=ChatOut, tags=["assistant"],
          summary="Ask the onboarding assistant a question or make a request",
          responses={401: {"model": ErrorOut}, 403: {"model": ErrorOut}, 422: {"model": ErrorOut}})
def chat(body: ChatIn, employee_id: str = Depends(get_employee_id)) -> ChatOut:
    answer = OnboardingAssistant(get_store(), _state["model"]).ask(employee_id, body.message)
    action = ActionOut(**answer.proposed_action) if answer.proposed_action else None
    return ChatOut(kind=answer.kind, text=answer.text, citations=answer.citations, proposed_action=action, trace=answer.trace)


@app.get("/v1/handbook", response_model=list[HandbookHit], tags=["handbook"],
         summary="Search the handbook (citations for the assistant's answers)",
         responses={401: {"model": ErrorOut}, 403: {"model": ErrorOut}})
def handbook(q: str, employee_id: str = Depends(get_employee_id)) -> list[HandbookHit]:
    return [HandbookHit(**h) for h in onboard_tools.search_handbook(get_store(), q)]


@app.post("/v1/equipment-requests", response_model=EquipmentOut, status_code=201, tags=["requests"],
          summary="Submit an equipment request (explicit write)",
          responses={401: {"model": ErrorOut}, 403: {"model": ErrorOut}, 422: {"model": ErrorOut}})
def equipment(body: EquipmentIn, employee_id: str = Depends(get_employee_id)) -> EquipmentOut:
    try:
        record = onboard_tools.request_equipment(get_store(), employee_id, body.item)
    except ValueError as exc:
        onboard_tools.record_audit(get_store(), employee_id, "tool:request_equipment", "rejected")
        raise HTTPException(status_code=422, detail={"code": "invalid_item", "message": str(exc)})
    onboard_tools.record_audit(get_store(), employee_id, "tool:request_equipment", "submitted")
    return EquipmentOut(**{k: record[k] for k in EquipmentOut.model_fields})


@app.post("/v1/orientation-bookings", response_model=OrientationOut, status_code=201, tags=["requests"],
          summary="Book an orientation slot (explicit write)",
          responses={401: {"model": ErrorOut}, 403: {"model": ErrorOut}, 422: {"model": ErrorOut}})
def orientation(body: OrientationIn, employee_id: str = Depends(get_employee_id)) -> OrientationOut:
    try:
        record = onboard_tools.book_orientation(get_store(), employee_id, body.date, body.slot)
    except ValueError as exc:
        onboard_tools.record_audit(get_store(), employee_id, "tool:book_orientation", "rejected")
        raise HTTPException(status_code=422, detail={"code": "invalid_booking", "message": str(exc)})
    onboard_tools.record_audit(get_store(), employee_id, "tool:book_orientation", "booked")
    return OrientationOut(**{k: record[k] for k in OrientationOut.model_fields})


@app.get("/v1/audit", response_model=list[AuditOut], tags=["audit"],
         summary="The verified employee's own audit trail",
         responses={401: {"model": ErrorOut}, 403: {"model": ErrorOut}})
def audit(employee_id: str = Depends(get_employee_id)) -> list[AuditOut]:
    return [AuditOut(**{k: r[k] for k in AuditOut.model_fields}) for r in get_store().list("audit") if r["actor"] == employee_id]


@app.get("/v1/design-checklist", response_model=list[ChecklistItem], tags=["audit"],
         summary="Design checklist per principle, with the evidence test for each item")
def design_checklist() -> list[ChecklistItem]:
    return [ChecklistItem(**item) for item in DESIGN_CHECKLIST]
