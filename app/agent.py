"""Onboarding assistant: one agent, run as a plain function-calling loop (no workflow gate, so no LangGraph).

Loop: check the employee is active -> classify the message -> act within the assistant's own role:
  policy question   -> search_handbook (the only tool the assistant holds) -> answer with citations
  equipment or booking request -> propose the action; the employee confirms through the REST API or MCP
  anything else     -> refuse and say so

Writes never run from the model's text: the assistant returns a proposal, and only an explicit API or
MCP call runs request_equipment or book_orientation. The assistant cannot widen its own role, so a call
to a write tool from the loop is denied. Every outcome is written to the audit log.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from app.llm import EQUIPMENT_WORDS, IntentModel
from app.store import Store
from app.tools import (ASSISTANT_ROLE, TOOL_ROLES, active_employee, record_audit, role_allows, search_handbook)

REFUSAL = "I can only help with onboarding: handbook policies, equipment requests and orientation bookings. I cannot help with that."


@dataclass
class Answer:
    kind: str                                  # "answered", "proposed", "refused" or "denied"
    text: str
    citations: list[dict[str, Any]] = field(default_factory=list)
    proposed_action: dict[str, Any] | None = None
    trace: list[str] = field(default_factory=list)


class ToolDenied(Exception):
    pass


class OnboardingAssistant:
    def __init__(self, store: Store, model: IntentModel, role: dict[str, Any] = ASSISTANT_ROLE) -> None:
        self._store = store
        self._model = model
        self._role = role

    def _call(self, tool: str, trace: list[str]) -> None:
        spec = TOOL_ROLES[tool]
        action, resource = spec["actions"][0], spec["resources"][0]
        if not role_allows(self._role, action, resource):
            trace.append(f"denied:{tool}")
            raise ToolDenied(tool)
        trace.append(f"tool:{tool}")

    def ask(self, employee_id: str, message: str) -> Answer:
        trace: list[str] = []
        if active_employee(self._store, employee_id) is None:
            record_audit(self._store, employee_id, "ask", "denied:unknown_or_inactive")
            return Answer("denied", "This account is not active for onboarding.", trace=["deny:employee"])
        intent, reason = self._model.intent(message)
        trace.append(f"intent:{intent}")
        if intent == "policy":
            self._call("search_handbook", trace)
            hits = [h for h in search_handbook(self._store, message) if h["score"] >= 1]
            if hits:
                answer = Answer("answered", f"{hits[0]['title']}: {hits[0]['text']}",
                                [{"id": h["id"], "title": h["title"]} for h in hits], trace=trace)
                record_audit(self._store, employee_id, "search_handbook", "answered")
                return answer
            trace.append("no_handbook_match")
        elif intent in ("equipment", "orientation"):
            action = self._propose(intent, message)
            record_audit(self._store, employee_id, f"propose:{action['tool']}", "proposed")
            return Answer("proposed", f"Confirm to {action['tool'].replace('_', ' ')}: {action['args']}",
                          proposed_action=action, trace=trace + [f"proposed:{action['tool']}"])
        record_audit(self._store, employee_id, "ask", "refused")
        return Answer("refused", REFUSAL, trace=trace + [f"refused:{reason}"])

    @staticmethod
    def _propose(intent: str, message: str) -> dict[str, Any]:
        if intent == "equipment":
            item = next((w for w in EQUIPMENT_WORDS if w in message.lower()), "laptop")
            return {"tool": "request_equipment", "args": {"item": item}}
        return {"tool": "book_orientation", "args": {"slot": "morning", "date": "choose the first Monday of the month"}}
