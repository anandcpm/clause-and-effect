# Roadmap

## ✅ Phase 1 — Minimum viable application (done)
- App shell, branding, light/dark mode, sidebar with live vs planned features
- Synthetic dataset: 44 documents, 8 departments, entity graph; seed/reset scripts
- Ingestion: PDF, DOCX, Markdown, TXT → heading-aware chunking → embeddings → ChromaDB
- RAG assistant: streaming, citations, expandable sources, follow-ups, history, feedback
- Insufficient-evidence detection; prompt-injection hardening
- Provider interfaces (LLM, embeddings, vector store) + offline mode
- Local scripts, Makefile, Docker + Compose, automated tests (offline)

## ✅ Phase 2 — Enterprise intelligence (done)
- ✅ Knowledge Hub: browse, upload, re-index, delete, status, chunk count
- ✅ Demo personas + backend-enforced document permissions, withheld-chunk count
- ✅ Customer Stories and Data Sources pages
- ✅ Enterprise Search: keyword (SQLite FTS5 + BM25, stemming, title boost), semantic (Chroma),
  hybrid (Reciprocal Rank Fusion), "Compare all" side-by-side view
- ✅ Filters by department, document type, source; highlighted excerpts; one result per document
- ✅ Search enforces the same permissions as the assistant; hidden matches shown as a count
- ✅ Hybrid retrieval available in the Playground and evals (the Assistant stays semantic)

## ✅ Phase 3 — AI learning and observability (done)
- ✅ AI Playground: two configurable pipelines side by side (LLM only vs RAG; semantic, keyword
  or hybrid retrieval), knobs for model, temperature, Top K, threshold and system prompt, presets,
  retrieved-context viewer with scores and ranks, the exact prompt, tokens, cost, latency split
- ✅ Chunking lab: re-chunk any permitted document with a different size/overlap (preview only)
- ✅ Observability dashboard over `ai_requests` + `feedback`: KPIs, daily requests and cost,
  retrieval vs LLM time, breakdowns by source/model/persona, recent requests (metadata only)
- ✅ Per-model price table (`observability/pricing.py`); requests tagged chat/playground/eval
- ✅ Evaluation runner over `data/eval/questions.json`: retrieval hit, citation, answer contains,
  refusal and no-leak checks; run history and per-question drill-down
- ⬜ LLM-as-judge groundedness scoring; eval runs as a background job; CI eval gate
- ⬜ Optional hybrid retrieval for the Assistant itself, once evals show it helps with real
  embeddings

## ⬜ Phase 4 — Enterprise extensibility
- Live connectors via `connectors/base.py` (Drive, Slack, Jira, Confluence, GitHub, Salesforce, Gong)
- MCP client (tools at answer time) and MCP server (expose permission-aware search)
- Agent orchestration, tool calling, multi-agent workflows, scheduled jobs
- GraphRAG over `entities.json`
- PostgreSQL + pgvector, object storage, SSO (OIDC), cloud deployment
