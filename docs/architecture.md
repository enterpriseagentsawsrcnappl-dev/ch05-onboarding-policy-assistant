# Architecture: HR onboarding assistant

This diagram shows the assistant, its tools and the role checks that limit what each part can do. The REST routes in `app/main.py` and the MCP server in `app/mcp_server.py` reach the store, and only the chat route runs the `OnboardingAssistant` loop in `app/agent.py`. The Amazon Bedrock, Bedrock Guardrails and IAM parts are represented in code or not used; the role checks are code-level, not AWS IAM evaluation.

```mermaid
flowchart LR
  Employee["Employee, sets X-Employee-Id"] --> API["app/main.py REST routes"]
  MCPClient["MCP client"] --> MCP["app/mcp_server.py FastMCP tools"]
  API --> Assistant["app/agent.py OnboardingAssistant loop"]
  API --> Writes["explicit write routes, equipment and orientation"]
  MCP --> Writes
  Assistant --> Roles["app/tools.py ASSISTANT_ROLE and role_allows"]
  Writes --> Tools["app/tools.py TOOL_ROLES tools"]
  Assistant --> Search["search_handbook"]
  Assistant --> Model["app/llm.py IntentModel"]
  Assistant --> Audit["record_audit"]
  Writes --> Audit
  Tools --> Store["app/store.py Store"]
  Search --> Store
  Audit --> Store
  Model --> Offline["OfflineModel, keyword intent"]
  Model --> Bedrock["BedrockModel with guardrailConfig, not called in tests"]
  Store --> Postgres["PostgresStore, local stand-in for DynamoDB"]
  Store --> Memory["MemoryStore, tests and demo"]
```
