# MCP (Model Context Protocol) — placeholder, Phase 4

Two distinct roles, kept apart from `app/connectors` (bulk ingestion):

- **MCP client** — lets Clause & Effect call external tools *while answering* (e.g. "look up the
  live Salesforce opportunity", "create a Jira ticket"). Would live in `app/mcp/client.py` and be
  invoked by the agent orchestrator, with every tool call checked against the persona's
  permissions and logged for audit. Write actions require explicit user confirmation.
- **MCP server** — exposes Clause & Effect's own capabilities (permission-aware search, document
  fetch) to other AI clients such as Claude Desktop. Would live in `app/mcp/server.py` and reuse
  `Retriever` + `policy.can_access` so the same access rules apply.

Nothing here is implemented until the core app is stable.
