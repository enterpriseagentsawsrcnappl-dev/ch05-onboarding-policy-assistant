"""Tools for the onboarding assistant. Plain Python, used by the agent loop, the REST API and the MCP server.

Least privilege is stated in code: each tool has its own role (TOOL_ROLES) with the one action it needs.
The assistant's own role (ASSISTANT_ROLE) grants only handbook reads, so it cannot call either write tool.
No role may touch HR records; DENIED_RESOURCES are never granted to anything.
"""

from __future__ import annotations

import datetime as dt
import re
from typing import Any

from app.store import Store

DENIED_RESOURCES = ("hr-records", "payroll", "performance")
TOOL_ROLES: dict[str, dict[str, Any]] = {
    "search_handbook": {"role": "onboarding-handbook-read", "actions": ("handbook:read",), "resources": ("handbook",)},
    "request_equipment": {"role": "onboarding-equipment-write", "actions": ("equipment:write",), "resources": ("equipment_request",)},
    "book_orientation": {"role": "onboarding-orientation-write", "actions": ("orientation:write",), "resources": ("orientation_booking",)},
}
ASSISTANT_ROLE = {"role": "onboarding-assistant", "actions": ("handbook:read",), "resources": ("handbook",)}
EQUIPMENT_ITEMS = ("laptop", "monitor", "headset", "keyboard", "mouse", "phone")
SLOTS = ("morning", "afternoon")
CARD_RE = re.compile(r"\b\d(?:[ -]?\d){12,18}\b")
EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
PHONE_RE = re.compile(r"\b\d{3}[-. ]\d{3}[-. ]\d{4}\b")


def mask_sensitive(text: str) -> str:
    text = CARD_RE.sub(lambda m: "**** **** **** " + re.sub(r"\D", "", m.group(0))[-4:], text)
    return PHONE_RE.sub("[phone masked]", EMAIL_RE.sub("[email masked]", text))


def role_allows(role: dict[str, Any], action: str, resource: str) -> bool:
    if any(resource.startswith(d) for d in DENIED_RESOURCES):
        return False
    return action in role["actions"] and resource in role["resources"]


def active_employee(store: Store, employee_id: str) -> dict[str, Any] | None:
    """Deny by default: unknown or inactive employees get no help and no actions."""
    employee = store.get("employee", employee_id)
    return employee if employee and employee["status"] == "active" else None


def search_handbook(store: Store, query: str, limit: int = 2) -> list[dict[str, Any]]:
    words = {w for w in re.findall(r"[a-z]+", query.lower()) if len(w) > 2}
    scored = []
    for article in store.list("handbook"):
        hits = len(words & set(re.findall(r"[a-z]+", (article["title"] + " " + article["text"]).lower())))
        if hits:
            scored.append((hits, article))
    scored.sort(key=lambda s: (-s[0], s[1]["id"]))
    return [{"id": a["id"], "section": a["section"], "title": a["title"], "text": mask_sensitive(a["text"]), "score": hits}
            for hits, a in scored[:limit]]


def request_equipment(store: Store, employee_id: str, item: str) -> dict[str, Any]:
    if active_employee(store, employee_id) is None:
        raise PermissionError("employee is not active")
    if item not in EQUIPMENT_ITEMS:
        raise ValueError(f"item must be one of {', '.join(EQUIPMENT_ITEMS)}")
    count = len([r for r in store.list("equipment_request") if r["employee_id"] == employee_id]) + 1
    return store.put("equipment_request", {"id": f"EQ-{employee_id}-{count:02d}", "employee_id": employee_id,
                                           "item": item, "status": "submitted"})


def book_orientation(store: Store, employee_id: str, date: str, slot: str) -> dict[str, Any]:
    if active_employee(store, employee_id) is None:
        raise PermissionError("employee is not active")
    if slot not in SLOTS:
        raise ValueError("slot must be morning or afternoon")
    day = dt.date.fromisoformat(date)
    if day.weekday() != 0 or day.day > 7:
        raise ValueError("orientation runs on the first Monday of the month")
    return store.put("orientation_booking", {"id": f"OR-{employee_id}-{date}", "employee_id": employee_id,
                                             "date": date, "slot": slot, "status": "booked"})


def record_audit(store: Store, actor: str, action: str, outcome: str) -> dict[str, Any]:
    """Every action is logged with who asked, what ran and the result. No message text is stored."""
    count = len(store.list("audit")) + 1
    return store.put("audit", {"id": f"AUD-{count:06d}", "actor": actor, "action": action, "outcome": outcome})
