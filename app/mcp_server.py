"""MCP server exposing the onboarding tools (Model Context Protocol, FastMCP).

Run over stdio for an MCP client:  python -m app.mcp_server
The employee id is the one the host verified. The two write tools run only when an MCP client calls
them explicitly; the assistant's own loop never calls them.
"""

from __future__ import annotations

from typing import Any

from mcp.server.fastmcp import FastMCP

from app import tools as onboard_tools
from app.config import Settings, get_settings
from app.llm import IntentModel, build_model
from app.store import Store, build_store

mcp = FastMCP("onboarding-policy-assistant")
_ctx: dict[str, Any] = {}


def bind(store: Store, model: IntentModel, settings: Settings) -> None:
    _ctx.update(store=store, model=model, settings=settings)


def _ensure() -> None:
    if "store" not in _ctx:
        settings = get_settings()
        bind(build_store(settings.database_url), build_model(settings), settings)


@mcp.tool(name="handbook.search")
def handbook_search(query: str) -> list[dict[str, Any]]:
    """Handbook sections that match the query, with ids for citation."""
    _ensure()
    return onboard_tools.search_handbook(_ctx["store"], query)


@mcp.tool(name="equipment.request")
def equipment_request(employee_id: str, item: str) -> dict[str, Any]:
    """Submit an equipment request for an active employee. Item: laptop, monitor, headset, keyboard, mouse or phone."""
    _ensure()
    return onboard_tools.request_equipment(_ctx["store"], employee_id, item)


@mcp.tool(name="orientation.book")
def orientation_book(employee_id: str, date: str, slot: str) -> dict[str, Any]:
    """Book an orientation slot (morning or afternoon) on the first Monday of a month, ISO date."""
    _ensure()
    return onboard_tools.book_orientation(_ctx["store"], employee_id, date, slot)


if __name__ == "__main__":
    mcp.run()
