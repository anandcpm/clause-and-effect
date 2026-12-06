# Clause & Effect

***Every clause counts.***

An enterprise AI demo: a permission-aware RAG assistant over the synthetic internal knowledge
of BetterCallAI, a fictional legal-tech company. Built to **learn** modern enterprise AI
architecture and to **demo** it in solutions-engineering conversations.

> All company data is synthetic. Access control is simulated, not production authentication.

## What works today (Phases 1–3)

| Feature | Status |
|---|---|
| AI Assistant: streaming answers, inline citations, expandable sources, follow-ups, history, feedback | ✅ |
| "Insufficient evidence" detection (threshold gate + grounded prompt) | ✅ |
| Ingestion: PDF, DOCX, Markdown, TXT → chunks → embeddings → ChromaDB | ✅ |
| Knowledge Hub: browse, upload, re-index, delete, status, chunk counts | ✅ |
| 45 synthetic documents (one deliberately superseded) across 8 departments + entity graph for GraphRAG | ✅ |
| Demo personas with backend-enforced document permissions | ✅ |
| Enterprise Search: keyword (BM25), semantic, hybrid (RRF), side-by-side compare, filters, highlighted excerpts | ✅ |
| Home, Customer Stories, Data Sources, light/dark mode | ✅ |
| Offline demo mode (no API key needed) | ✅ |
| Better Call AI (AI Playground): two pipelines side by side (LLM only vs RAG, semantic/keyword/hybrid), live knobs, exact prompt, tokens, cost, latency; chunking lab | ✅ |
| Observability: requests, cost, p50/p95 latency, tokens, refusal and access-control rates, breakdowns, recent requests | ✅ |
| Evaluations: 13-question set scored on retrieval, citations, answers, refusals, permission leaks, stale sources and guardrails; run history | ✅ |
| Enterprise context layer: signal-based ranking (freshness, authority, lifecycle, engagement, team), guardrails (PII, prompt injection, poisoned passages, grounding, legal-advice disclaimer), per-source lineage, a metadata-only audit trail, and cost control (context budget, permission-scoped answer cache, no spend on blocked requests). The Playground's **A vs B demo** compares it with LLM only / LLM + RAG across accuracy, cost, guardrails, security and governance | ✅ |
| Connectors, MCP, agents, GraphRAG | 🔜 Phase 4 (see ROADMAP.md) |

## Quick start (macOS)

Prerequisites: [uv](https://docs.astral.sh/uv/) (Python manager) and Node.js 20+.

```bash
make env        # creates .env from .env.example — add OPENAI_API_KEY (optional)
make install    # backend deps (uv) + frontend deps (npm)
make seed       # index the synthetic dataset (also happens automatically on first start)
make dev        # backend :8000 + frontend :5173
```

Open **http://localhost:5173**. API docs: http://localhost:8000/docs.

### With or without an OpenAI key

- **No key → offline demo mode.** Embeddings use a local hashing model and answers are
  *extractive* (sentences picked from retrieved passages, with citations). Everything —
  retrieval, citations, permissions, streaming — works with zero cost. Badge shows
  "Offline demo mode".
- **With `OPENAI_API_KEY`** → OpenAI embeddings (`text-embedding-3-small`) and a generative
  model (`LLM_MODEL`, default `gpt-4.1-mini`). Restart the backend; documents are re-embedded
  automatically into a new vector collection.

## Commands

| Command | What it does |
|---|---|
| `make install` | Install dependencies |
| `make env` | Create `.env` from the template |
| `make seed` | Load/refresh the synthetic dataset |
| `make reset` | Wipe documents, vectors, chats, metrics — then re-seed |
| `make dev` | Run backend + frontend |
| `make backend` / `make frontend` | Run one side only |
| `make test` | Backend tests (offline) + frontend type-check |
| `make qa-env` / `make qa-up` | Run the PROD image locally as QA at http://localhost:8080 (Docker) |
| `make smoke` | Smoke-test QA, or PROD with `URL=https://…` |

## Hosting it for others

`render.yaml` deploys the app to Render as one container with a persistent disk, behind a
shared password, with per-visitor rate limits and a daily OpenAI spend cap. `make qa-up` runs
the same image locally as a QA environment at http://localhost:8080. Step-by-step
instructions: [DEPLOY.md](DEPLOY.md).

## Project layout

```
backend/app/
  core/          settings (.env), logging with secret redaction
  providers/     llm/ embeddings/ vectorstore/ — swappable interfaces + implementations
  ingestion/     extract → chunk → embed → store
  rag/           retriever (permission-filtered), prompts, chat service (SSE)
  search/        enterprise search: keyword (FTS5/BM25), semantic, hybrid (RRF)
  playground/    configurable single-shot RAG runs + chunking preview
  evals/         evaluation runner and scoring
  observability/ pricing table and dashboard aggregation
  permissions/   simulated personas + access policy
  db/            SQLite repository (documents, conversations, metrics)
  api/routes/    REST + streaming endpoints
  connectors/ mcp/ agents/ graph/   Phase 4 extension points (interfaces/notes only)
backend/tests/   pytest suite (runs fully offline)
frontend/src/    React + TypeScript + Tailwind UI
data/seed/       synthetic documents + entities.json
data/eval/       evaluation questions (Evaluations page)
data/runtime/    SQLite, Chroma, uploads (git-ignored; DATA_DIR)
```

## Security notes

- API keys live only in the backend `.env`; the browser talks to `/api` and never sees them.
- `.env` and `data/runtime/` are git-ignored.
- Logs exclude prompts and document text unless `LOG_SENSITIVE_CONTENT=true`; API keys are redacted.
- CORS origins are configurable (`CORS_ORIGINS`).

More: [ARCHITECTURE-OVERVIEW.md](ARCHITECTURE-OVERVIEW.md) (visual tour) · [ARCHITECTURE.md](ARCHITECTURE.md) · [LEARNING.md](LEARNING.md) · [DEMO.md](DEMO.md) ·
[ROADMAP.md](ROADMAP.md) · [CLAUDE.md](CLAUDE.md)
