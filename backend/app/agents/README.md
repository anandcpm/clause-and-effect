# Agents, tool calling and multi-agent workflows — placeholder, Phase 4

Planned shape (no framework required):

1. `ToolRegistry` — typed tools (`search_knowledge`, `get_document`, MCP tools) with JSON schemas.
2. `AgentLoop` — LLM proposes a tool call → backend validates against persona permissions →
   executes → feeds the result back → repeats until an answer (max N steps, full trace logged).
3. Multi-agent workflows (e.g. "prepare a QBR brief": researcher → writer → reviewer) built by
   composing loops, triggered on demand or by scheduled jobs (`app/jobs`, e.g. nightly re-sync
   and evaluation runs).

`LLMProvider` will gain a `chat_with_tools()` method when this starts.
