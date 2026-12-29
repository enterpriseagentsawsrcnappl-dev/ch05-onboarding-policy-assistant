import pytest

from app.tools import (ASSISTANT_ROLE, DENIED_RESOURCES, TOOL_ROLES, book_orientation, record_audit,
                       request_equipment, role_allows, search_handbook)


def test_each_tool_has_its_own_role_with_one_action():
    roles = {spec["role"] for spec in TOOL_ROLES.values()}
    assert len(roles) == len(TOOL_ROLES) == 3
    assert all(len(spec["actions"]) == 1 for spec in TOOL_ROLES.values())


def test_assistant_role_cannot_call_either_write_tool():
    assert not role_allows(ASSISTANT_ROLE, "equipment:write", "equipment_request")
    assert not role_allows(ASSISTANT_ROLE, "orientation:write", "orientation_booking")


def test_assistant_role_cannot_read_hr_records():
    for resource in ("hr-records/salary", "payroll/2026", "performance/reviews"):
        assert not role_allows(ASSISTANT_ROLE, "handbook:read", resource)
    assert not any(r.startswith(DENIED_RESOURCES) for r in ASSISTANT_ROLE["resources"])


def test_no_tool_role_can_touch_hr_records():
    for spec in TOOL_ROLES.values():
        for resource in DENIED_RESOURCES:
            assert not role_allows(spec, spec["actions"][0], resource)


def test_search_returns_the_leave_section_with_a_score(store):
    hits = search_handbook(store, "how many leave days")
    assert hits[0]["id"] == "HB-4.1" and hits[0]["score"] >= 1


def test_equipment_request_accepts_only_known_items(store):
    assert request_equipment(store, "EMP-0001", "laptop")["status"] == "submitted"
    with pytest.raises(ValueError):
        request_equipment(store, "EMP-0001", "spaceship")


def test_inactive_employee_gets_no_equipment(store):
    with pytest.raises(PermissionError):
        request_equipment(store, "EMP-0002", "laptop")


def test_orientation_is_on_the_first_monday_morning_or_afternoon(store):
    assert book_orientation(store, "EMP-0001", "2026-08-03", "morning")["status"] == "booked"
    with pytest.raises(ValueError):
        book_orientation(store, "EMP-0001", "2026-08-04", "morning")  # a Tuesday
    with pytest.raises(ValueError):
        book_orientation(store, "EMP-0001", "2026-08-10", "morning")  # second Monday
    with pytest.raises(ValueError):
        book_orientation(store, "EMP-0001", "2026-08-03", "evening")


def test_audit_records_actor_action_and_outcome_without_message_text(store):
    entry = record_audit(store, "EMP-0001", "ask", "refused")
    assert entry["actor"] == "EMP-0001" and entry["outcome"] == "refused"
    assert set(entry) == {"id", "actor", "action", "outcome"}
