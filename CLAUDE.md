# CLAUDE.md — project context for AI coding assistants

## What this is
Clause & Effect: an enterprise RAG demo for **BetterCallAI** (fictional legal-tech company,
LegalZoom-like business model). "Clause & Effect" (tagline: *Every clause counts.*) is
its internal AI assistant; products are branded "BetterCallAI <Product>". This repo was cloned
from the earlier "Legalish Brain" project and rebranded. Dual purpose: a learning environment and a polished demo.

## Stack
FastAPI (Python 3.12, uv) · ChromaDB (local persistent) · SQLite (plain `sqlite3`) · OpenAI
(chat + embeddings) · React 19 + TypeScript + Vite + Tailwind v4.

## Architectural decisions
1. **No RAG framework** (LangChain/LlamaIndex). The pipeline is ~300 readable lines so each step
   can be explained. Keep it that way.
2. **Provider interfaces** (`providers/llm|embeddings|vectorstore/base.py`). New vendors implement
   the interface and register in the factory. Nothing outside `providers/` imports a vendor SDK.
3. **Composition root** is `app/deps.py`. It is the only place that chooses implementations.
4. **Permissions enforced in the backend, twice**: a Chroma `where` filter *and* a Python
   `can_access()` re-check of every hit. Restricted text must never reach the LLM or the client.
   Only a *count* of withheld chunks is surfaced. **Client ethical walls**: `privileged`
   documents carry a `client` and are readable only by the Legal Counsel persona for that client
   (`Persona.client`); client-scoped personas read nothing else; executives are outside the
   wall; walled documents are never counted as withheld and 404 like missing ones
   (`policy.counts_as_withheld`). Matter files come only from seed data, never uploads.
5. **Retrieved text is untrusted**: wrapped in `<source>` tags, tag-like text neutralised
   (`rag/prompts.sanitize`), system prompt says sources are data, not instructions.
6. **Offline mode**: `mock` LLM (extractive) + `local` hashing embeddings when no API key. Keeps
   tests deterministic and the demo free. Each embedding model gets its own Chroma collection;
   the app re-indexes from SQLite when a collection is empty.
7. **Insufficient evidence**: no hits above threshold → LLM is not called; canned answer. The LLM
   is also instructed to emit `INSUFFICIENT_PHRASE`, which the service detects.
8. **Streaming** via SSE events: `conversation → retrieval → token* → done | error`.
9. **Simulated identity** via `X-Persona` header; replace `deps.current_persona()` for SSO.
10. **Enterprise Search** (`app/search/service.py`): keyword = SQLite FTS5 (`chunks_fts`, porter
    stemming, BM25, title x3 / heading x1.5); semantic = the Chroma collection; hybrid = RRF with
    k=60. User terms are always quoted before reaching FTS5 (no query-syntax injection). Results
    are deduplicated to one per document. `blocked_count` = restricted docs that would have made
    the top `limit` of an unrestricted search. The FTS index is written by the ingestion pipeline
    next to the vectors; startup re-indexes if either index is empty.
11. **Playground and evals** (`app/playground/service.py`, `app/evals/runner.py`): one stateless,
    non-streaming `PlaygroundService.run(question, persona, RunConfig)` returns sources, the exact
    prompt, usage, cost and latency. Evals reuse it per question (each with its own persona), so
    the Playground and evals share one code path. Eval runs are stored in `eval_runs` as JSON.
12. **Observability**: every request writes one metrics-only row to `ai_requests`, tagged
    `kind` = chat / playground / eval. `observability/metrics.py` aggregates it; cost uses
    `observability/pricing.py` (the configured model uses the `LLM_PRICE_*` settings). Never add
    question, answer or document text to `ai_requests`.
13. **Enterprise context layer** (`app/context/`): `ranking.py` (relevance x signals x
    lifecycle, drop superseded when the replacement is present), `guardrails.py` (input/context/
    output checks; monitor vs enforce), `governance.py` (access reason, lineage, `ai_audit`
    record), `cache.py` (permission-scoped answer cache). Ranking also applies a context budget
    (`CONTEXT_BUDGET`). Playground toggles per run (`RunConfig.ranking`, `.guardrails`,
    `.cache`; evals always disable the cache); the Assistant runs
    with `ENTERPRISE_RANKING` and `GUARDRAILS_ENABLED` (default on). Permissions are never a
    toggle. `ai_audit` is metadata-only, like `ai_requests`.
14. **Hosting** (`Dockerfile`, `render.yaml`, `DEPLOY.md`): one container; FastAPI serves the
    React build when `FRONTEND_DIST` has an index.html. `core/access.py` = shared-password gate
    (`ACCESS_PASSWORD`, signed cookie with a visitor id that scopes conversations via
    `conversations.owner`), per-IP rate limits on LLM routes; `providers/llm/budget.py` =
    `DAILY_BUDGET_USD` cap with mock fallback; `ALLOW_DOCUMENT_CHANGES=false` = read-only
    Knowledge Hub. All off by default. Single instance only (in-memory limiter and cache).
15. Synthetic data is Markdown with YAML front matter in `data/seed/documents`; metadata in the
    front matter (department, doc_type, sensitivity, client, source, customers, products,
    lifecycle, superseded_by) flows into
    SQLite and Chroma metadata.

## Conventions
- Python: type hints, small modules, dataclasses for value objects, no global state outside
  `deps.get_container()`. Tests must run offline (`tests/conftest.py` forces mock providers).
- Frontend: function components, `lib/api.ts` is the only place that calls `fetch`, Tailwind
  utility classes plus a few shared classes in `index.css` (`card`, `btn-*`, `input`, `chip`).
- Label unimplemented features clearly (P2/P3 badges). Label synthetic data as synthetic.
- Never log secrets or document contents by default.

## Commands
`make dev` · `make test` · `make reset` · backend tests: `cd backend && uv run pytest`.

## Phase status
Legal Counsel persona (ACME only) with client ethical walls (3 matters, `matter-*.md`).
Startup seeding adds new or edited seed documents. Phases 1–3 complete (assistant, ingestion, Knowledge Hub, personas, Enterprise Search, AI
Playground, Observability, Evaluations) plus the enterprise context layer (ranking signals,
guardrails, governance/audit). Phase 4 started with cloud hosting on Render (DEPLOY.md).
Next: connectors, MCP, GraphRAG, agents.
