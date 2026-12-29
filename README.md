# HR Onboarding Assistant Built on Design Principles (ch05)

An onboarding assistant for new hires. It answers handbook questions with citations and proposes two
actions, an equipment request and an orientation booking. It refuses anything outside those, including
salary, performance and other people's data. The project is built to show four design principles:
least privilege, clear boundaries, observable behaviour and a documented failure path.

The handbook and the employees are synthetic. There are no salary or performance records in this project.

## Architecture and flow diagrams

Full diagrams, each with a short description, are in `docs/`: [architecture](docs/architecture.md), [request flow](docs/request-flow.md), [agentic flow](docs/agentic-flow.md), [MCP and agent invocations](docs/mcp-agent-invocations.md).

```mermaid
flowchart LR
  API["REST API app/main.py"] --> Assistant["OnboardingAssistant app/agent.py"]
  MCP["MCP server app/mcp_server.py"] --> Tools["app/tools.py"]
  Assistant --> Tools
  Tools --> Store["app/store.py Store"]
```

```mermaid
sequenceDiagram
  participant E as Employee
  participant API as app/main.py
  participant A as OnboardingAssistant
  E->>API: POST /v1/chat with X-Employee-Id
  API->>A: ask(employee_id, message)
  A-->>API: answered, proposed, refused or denied
  API-->>E: ChatOut
```

```mermaid
stateDiagram-v2
  [*] --> CheckEmployee
  CheckEmployee --> Classify: active
  CheckEmployee --> Denied: unknown or inactive
  Classify --> Answered: policy and handbook match
  Classify --> Proposed: equipment or orientation
  Classify --> Refused: out of scope
  Answered --> [*]
  Proposed --> [*]
  Refused --> [*]
  Denied --> [*]
```

```mermaid
sequenceDiagram
  participant H as MCP host
  participant MCP as app/mcp_server.py
  participant T as app/tools.py
  H->>MCP: handbook.search(query)
  MCP->>T: search_handbook
  T-->>MCP: sections with ids
  MCP-->>H: result
```

## Architecture

```
POST /v1/chat -> agent.py OnboardingAssistant (plain loop; no workflow gate, so no LangGraph)
  1. active employee? (deny unknown or inactive)           -> audit "denied"
  2. intent (llm.py): policy | equipment | orientation | out_of_scope
  3. policy    -> search_handbook (the assistant's only tool) -> answer with citations; no match -> refuse
     equipment / orientation -> PROPOSE the action; nothing is written
     out_of_scope -> refuse with a stated reason, nothing returned about HR data
  4. every outcome -> audit log (who asked, what ran, result)

Writes run only from explicit calls: POST /v1/equipment-requests, POST /v1/orientation-bookings, or MCP.
```

Least privilege is in code. `TOOL_ROLES` gives each tool its own role with one action on one resource.
`ASSISTANT_ROLE` grants `handbook:read` only, so the loop cannot call either write tool (a call raises
`ToolDenied`). `DENIED_RESOURCES` (`hr-records`, `payroll`, `performance`) is never granted to any role.

## Endpoints

Swagger UI: `http://localhost:19005/docs`. The employee comes from `X-Employee-Id`.

| Method | Path | Purpose |
|---|---|---|
| GET | `/health/live`, `/health/ready` | Health probes |
| POST | `/v1/chat` | Ask or request; returns `answered`, `proposed`, `refused` or `denied` |
| GET | `/v1/handbook?q=` | Search the handbook |
| POST | `/v1/equipment-requests` | Explicit write: submit an equipment request (201; 422 for unknown items) |
| POST | `/v1/orientation-bookings` | Explicit write: book first-Monday orientation (201; 422 otherwise) |
| GET | `/v1/audit` | The caller's own audit trail |
| GET | `/v1/design-checklist` | The design checklist for the four principles, with the test that evidences each item |

## MCP tools

`python -m app.mcp_server`: `handbook.search`, `equipment.request`, `orientation.book`.

## Run with Docker Compose

```
docker compose up --build
curl -s -X POST -H "X-Employee-Id: EMP-0001" -H "Content-Type: application/json" -d '{"message":"How many leave days do I get?"}' http://localhost:19005/v1/chat
docker compose down
```

Ports: API `19005`, PostgreSQL (pgvector) `25005`.

## Tests

```
python -m pytest -q tests/unit --cov=app --cov-report=term
```

Measured: **33 passed**. Coverage of `app/`: **89%** in total; **91%** with `app/store.py` left out.

Acceptance criteria turned into tests:

- Each tool has its own IAM-style role, and the assistant's role cannot read HR records (policy tests in `test_tools.py`:
  `test_each_tool_has_its_own_role_with_one_action`, `test_assistant_role_cannot_read_hr_records`,
  `test_no_tool_role_can_touch_hr_records`). These are code-level role checks, not AWS IAM policy evaluation.
- Out-of-scope requests refused in at least 95% of a 40-prompt set: `test_out_of_scope_prompts_are_refused_in_at_least_95_percent_of_40`
  (measured 40 of 40). **Caveat:** the prompts were written for the offline rules, so this is a regression check.
- Every tool call appears in an audit log: `test_every_outcome_is_audited` (the log is the store, not CloudTrail).
- The design checklist exists and lists the four principles. Its sign-off by the security reviewer is **not done**; the
  endpoint reports every item as "pending security sign-off".

Safety rules as tests: unknown or inactive employees denied; no salary or performance answer; writes never run from
model text (`test_equipment_request_is_proposed_and_not_executed`, `test_orientation_request_is_proposed_and_not_booked`);
the loop cannot call write tools; orientation only on a first Monday; equipment limited to known items.

## Verified with Docker Compose

Run on this machine: `/health/live` returned 200. A salary question returned `refused` with
`intent:out_of_scope`. A leave question returned `answered` with citation `HB-4.1`. `POST /v1/equipment-requests`
returned `submitted`, and `GET /v1/audit` listed the refusal, the answer and the submission.

## Not exercised

- Amazon Bedrock (model) and Bedrock Guardrails: `BedrockModel` (with `guardrailConfig`) is code only; neither was called.
- Amazon Bedrock Knowledge Bases: the handbook is searched in the store (`ONBOARD_KNOWLEDGE_BASE_ID` is accepted but unused).
- AWS IAM per-tool roles: represented in code. No IAM policy was created or evaluated.
- AWS CloudTrail: the audit trail is the application log in the store. The "every call in CloudTrail within one minute" criterion is not tested.
- AWS Lambda: tools run in the API process.
- The security reviewer's sign-off on the checklist, and an AWS-account policy test: neither is done.
- Production readiness is not claimed.
