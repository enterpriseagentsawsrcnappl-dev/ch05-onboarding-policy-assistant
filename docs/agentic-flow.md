# Agentic flow: the onboarding assistant loop

This state diagram shows one run of `OnboardingAssistant.ask` in `app/agent.py`, from the active-employee check to the outcome. The loop takes one of four outcomes, answered, proposed, refused or denied, and writes an audit record for each. It can call only the handbook search, because its role `ASSISTANT_ROLE` grants `handbook:read` alone, and a call to any other tool raises `ToolDenied`.

```mermaid
stateDiagram-v2
  [*] --> CheckEmployee
  CheckEmployee --> Denied: unknown or inactive employee
  CheckEmployee --> Classify: active employee
  Classify --> SearchHandbook: policy intent
  Classify --> Proposed: equipment or orientation intent
  Classify --> Refused: out of scope intent
  SearchHandbook --> Answered: handbook match with score 1 or more
  SearchHandbook --> Refused: no handbook match
  SearchHandbook --> Denied: handbook scope missing
  Proposed --> [*]: nothing written, employee confirms via API or MCP
  Answered --> [*]
  Refused --> [*]
  Denied --> [*]
```
