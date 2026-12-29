H = {"X-Employee-Id": "EMP-0001"}


def test_health_live(client):
    assert client.get("/health/live").json() == {"status": "ok"}


def test_missing_employee_header_is_unauthenticated(client):
    assert client.post("/v1/chat", json={"message": "leave?"}).json()["code"] == "unauthenticated"


def test_inactive_employee_is_forbidden(client):
    assert client.post("/v1/chat", json={"message": "leave?"}, headers={"X-Employee-Id": "EMP-0002"}).status_code == 403


def test_chat_answers_and_proposes_without_writing(client, store):
    answered = client.post("/v1/chat", json={"message": "How many leave days do I get?"}, headers=H).json()
    assert answered["kind"] == "answered" and answered["citations"][0]["id"] == "HB-4.1"
    proposed = client.post("/v1/chat", json={"message": "I need a headset"}, headers=H).json()
    assert proposed["kind"] == "proposed" and proposed["proposed_action"]["tool"] == "request_equipment"
    assert store.list("equipment_request") == []


def test_equipment_request_endpoint_writes_explicitly(client):
    r = client.post("/v1/equipment-requests", json={"item": "laptop"}, headers=H)
    assert r.status_code == 201 and r.json()["status"] == "submitted"


def test_equipment_request_with_unknown_item_is_422(client):
    r = client.post("/v1/equipment-requests", json={"item": "spaceship"}, headers=H)
    assert r.status_code == 422 and r.json()["code"] == "invalid_item"


def test_orientation_booking_endpoint(client):
    assert client.post("/v1/orientation-bookings", json={"date": "2026-08-03", "slot": "afternoon"}, headers=H).status_code == 201
    r = client.post("/v1/orientation-bookings", json={"date": "2026-08-05", "slot": "afternoon"}, headers=H)
    assert r.status_code == 422 and r.json()["code"] == "invalid_booking"


def test_audit_lists_only_my_actions(client):
    client.post("/v1/chat", json={"message": "What is my salary?"}, headers=H)
    client.post("/v1/chat", json={"message": "How many leave days do I get?"}, headers=H)
    mine = client.get("/v1/audit", headers=H).json()
    assert [a["outcome"] for a in mine] == ["refused", "answered"]


def test_handbook_search_endpoint(client):
    hits = client.get("/v1/handbook?q=orientation slot", headers=H).json()
    assert hits and hits[0]["id"] == "HB-6.1"


def test_design_checklist_covers_the_four_principles(client):
    principles = {item["principle"] for item in client.get("/v1/design-checklist").json()}
    assert principles == {"Least privilege", "Clear boundaries", "Observable behaviour", "Documented failure path"}


def test_openapi_documents_every_route(client):
    spec = client.get("/openapi.json").json()
    for path in ("/v1/chat", "/v1/handbook", "/v1/equipment-requests", "/v1/orientation-bookings", "/v1/audit", "/v1/design-checklist"):
        operation = next(iter(spec["paths"][path].values()))
        assert "summary" in operation and operation.get("tags")
