# MCP and agent tool invocations

This sequence shows how the assistant's loop checks each tool against its role before calling it, and how MCP hosts reach the tools in `app/mcp_server.py`. The loop's only permitted tool is the handbook search, so a write tool called from the loop is denied. The MCP write tools call `request_equipment` and `book_orientation` directly, so they are not run through the assistant's role check.

```mermaid
sequenceDiagram
  participant A as app/agent.py OnboardingAssistant
  participant T as app/tools.py
  participant H as MCP host
  participant MCP as app/mcp_server.py
  participant S as app/store.py Store
  A->>T: _call(search_handbook), role_allows handbook:read
  alt role allows
    T->>S: search handbook
    T-->>A: hits with ids for citation
  else role does not allow
    A-->>A: denied, ToolDenied raised
  end
  H->>MCP: handbook.search(query)
  MCP->>T: search_handbook
  T->>S: search handbook
  MCP-->>H: sections with ids
  H->>MCP: equipment.request(employee_id, item)
  MCP->>T: request_equipment
  T->>S: write equipment request
  MCP-->>H: submitted record
  H->>MCP: orientation.book(employee_id, date, slot)
  MCP->>T: book_orientation
  T->>S: write booking
  MCP-->>H: booking record
```
