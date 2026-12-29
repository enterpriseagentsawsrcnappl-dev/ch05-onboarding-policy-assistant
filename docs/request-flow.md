# Request flow: one chat message

This sequence follows one `POST /v1/chat` request from the employee header check through the intent model and the assistant's own role to the answer, the proposal or the refusal. A policy question runs `search_handbook` with the handbook read role, while equipment and orientation requests only return a proposal. Every outcome is written to the audit log before the response is returned.

```mermaid
sequenceDiagram
  participant E as Employee
  participant API as app/main.py
  participant A as app/agent.py OnboardingAssistant
  participant M as app/llm.py IntentModel
  participant T as app/tools.py
  participant S as app/store.py Store
  E->>API: POST /v1/chat with X-Employee-Id and message
  API->>A: ask(employee_id, message)
  A->>T: active_employee(employee_id)
  T->>S: read employee
  alt unknown or inactive employee
    A->>T: record_audit denied
    A-->>API: denied
  else active employee
    A->>M: intent(message)
    M-->>A: policy, equipment, orientation or out_of_scope
    alt policy question
      A->>T: role_allows handbook:read, search_handbook
      T->>S: search handbook
      alt handbook match
        A->>T: record_audit answered
        A-->>API: answered with citations
      else no match
        A-->>API: refused
      end
    else equipment or orientation
      A->>T: record_audit proposed
      A-->>API: proposed action, nothing written
    else out of scope
      A->>T: record_audit refused
      A-->>API: refused with reason
    end
  end
  API-->>E: ChatOut with kind, text, citations, trace
```
