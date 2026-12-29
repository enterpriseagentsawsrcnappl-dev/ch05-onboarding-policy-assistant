import asyncio

from app import mcp_server


def _call(name, args):
    return asyncio.run(mcp_server.mcp.call_tool(name, args))


def test_mcp_exposes_the_three_onboarding_tools():
    names = {t.name for t in asyncio.run(mcp_server.mcp.list_tools())}
    assert names == {"handbook.search", "equipment.request", "orientation.book"}


def test_mcp_equipment_request_writes_only_when_called(store, settings=None):
    from app.config import Settings
    from app.llm import OfflineModel
    mcp_server.bind(store, OfflineModel(), Settings())
    assert "submitted" in str(_call("equipment.request", {"employee_id": "EMP-0001", "item": "mouse"}))
    assert len(store.list("equipment_request")) == 1


def test_mcp_handbook_search_returns_citations(store):
    from app.config import Settings
    from app.llm import OfflineModel
    mcp_server.bind(store, OfflineModel(), Settings())
    assert "HB-8.1" in str(_call("handbook.search", {"query": "passwords multi-factor"}))
