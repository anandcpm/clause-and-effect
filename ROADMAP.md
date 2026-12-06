# Roadmap

## ✅ Phase 1 — Minimum viable application (done)
- App shell, branding, light/dark mode, sidebar with live vs planned features
- Synthetic dataset: 44 documents, 8 departments, entity graph; seed/reset scripts
- Ingestion: PDF, DOCX, Markdown, TXT → heading-aware chunking → embeddings → ChromaDB
- RAG assistant: streaming, citations, expandable sources, follow-ups, history, feedback
- Insufficient-evidence detection; prompt-injection hardening
- Provider interfaces (LLM, embeddings, vector store) + offline mode
- Local scripts, Makefile, Docker + Compose, automated tests (40, offline)

## 🟡 Phase 2 — Enterprise intelligence (partly done)
- ✅ Knowledge Hub: browse, upload, re-index, delete, status, chunk count
- ✅ Demo personas + backend-enforced document permissions, withheld-chunk count
- ✅ Customer Stories and Data Sources pages
- ⬜ Enterprise Search page: keyword (SQLite FTS5/BM25), semantic, hybrid (reciprocal rank fusion)
- ⬜ Filters by department, document type, source; highlighted excerpts

## ⬜ Phase 3 — AI learning and observability
- AI Playground: LLM-only vs RAG, keyword vs semantic, live knobs (model, temperature, chunk
  size/overlap, Top K, threshold, system prompt), context viewer, tokens, cost, latency
- Observability dashboard (data already logged in `ai_requests` and `feedback`)
- Evaluation runner over `data/eval/questions.json`: retrieval hit rate, citation accuracy,
  answer keyword checks, permission-leak checks; LLM-as-judge groundedness later

## ⬜ Phase 4 — Enterprise extensibility
- Live connectors via `connectors/base.py` (Drive, Slack, Jira, Confluence, GitHub, Salesforce, Gong)
- MCP client (tools at answer time) and MCP server (expose permission-aware search)
- Agent orchestration, tool calling, multi-agent workflows, scheduled jobs
- GraphRAG over `entities.json`
- PostgreSQL + pgvector, object storage, SSO (OIDC), cloud deployment
