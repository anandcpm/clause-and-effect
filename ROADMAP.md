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

## ✅ Phase 3.5 — Enterprise context layer (done)
Shows what an enterprise Work AI platform adds on top of "a vector search + an LLM".
- ✅ Enterprise ranking (`app/context/ranking.py`): re-rank a larger candidate pool by relevance ×
  freshness, authority (document type), engagement (views) and team affinity × lifecycle; drop
  superseded documents when their replacement was retrieved. A superseded 2025 discount policy
  in the seed data shows why.
- ✅ Guardrails (`app/context/guardrails.py`): PII redaction (in and out), prompt-injection
  blocking, quarantine of passages with embedded AI instructions, grounding share, UPL
  legal-advice disclaimer. Monitor mode reports what each check would have done.
- ✅ Governance (`app/context/governance.py`): access rule, owner, date and lifecycle per source;
  `ai_audit` table + `GET /api/audit` (own records; executives see all); Observability audit trail
- ✅ Playground: Enterprise toggles, six A/B scenarios, pipeline trace, signal bars, "left out by
  ranking" and quarantine lists. Evals: `current_source` and `guardrail` checks, 3 new questions.
- ✅ The Assistant runs with enterprise ranking, input/context guardrails and audit records on
  (`ENTERPRISE_RANKING`, `GUARDRAILS_ENABLED`)
- ✅ Cost control: context budget (passages under 75% of the best enterprise score are not
  sent), permission-scoped answer cache (`app/context/cache.py`), no spend on blocked requests;
  every B run reports tokens and dollars saved
- ✅ Playground **A vs B demo** tab (default): A = LLM only / LLM + RAG, B = enterprise context
  layer, five aligned benefit rows; the detailed controls moved to **Advanced lab**
- ⬜ Answer cache for the Assistant (multi-turn context makes the key harder); shared Redis cache
- ⬜ Output guardrails for the streamed Assistant (buffer, or check per sentence)
- ⬜ Learned ranking signals (click-through, citations in helpful answers), trained PII/jailbreak
  classifiers, retention policies and audit export

## 🟡 Phase 4 — Enterprise extensibility
- ✅ Cloud hosting for sharing externally: one Docker image (FastAPI serves the React build),
  Render Blueprint with a persistent disk, shared-password sign-in, per-IP rate limits, a daily
  OpenAI spend cap with offline fallback, private conversations per visitor and a read-only
  Knowledge Hub ([DEPLOY.md](DEPLOY.md))
- Live connectors via `connectors/base.py` (Drive, Slack, Jira, Confluence, GitHub, Salesforce, Gong)
- MCP client (tools at answer time) and MCP server (expose permission-aware search)
- Agent orchestration, tool calling, multi-agent workflows, scheduled jobs
- GraphRAG over `entities.json`
- PostgreSQL + pgvector, object storage, SSO (OIDC), more than one instance
