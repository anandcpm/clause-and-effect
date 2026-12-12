# Architecture

## System overview

```mermaid
flowchart LR
  subgraph Browser
    UI[React + Vite UI<br/>persona switcher]
  end
  subgraph Backend[FastAPI backend]
    API[REST + SSE routes]
    AUTH[current_persona()<br/>simulated identity]
    RAG[RAG ChatService]
    RET[Retriever<br/>+ access policy]
    ING[Ingestion pipeline]
    REPO[(SQLite<br/>docs · chats · metrics)]
  end
  VDB[(ChromaDB<br/>vectors + metadata)]
  LLM{{LLM provider<br/>OpenAI / mock}}
  EMB{{Embedding provider<br/>OpenAI / local}}

  UI -- "/api (X-Persona header)" --> API
  API --> AUTH --> RAG --> RET --> VDB
  RET --> EMB
  RAG --> LLM
  API --> ING --> EMB
  ING --> VDB
  ING --> REPO
  RAG --> REPO
```

API keys exist only in the backend. In dev, Vite proxies `/api` to FastAPI; in Docker (QA and PROD), FastAPI serves the built frontend itself.

New to the project? Start with the picture-first tour in [ARCHITECTURE-OVERVIEW.md](ARCHITECTURE-OVERVIEW.md).

## Ingestion flow (steps 1–5)

```mermaid
sequenceDiagram
  participant U as Knowledge Hub / seed script
  participant P as IngestionPipeline
  participant X as Extractor
  participant C as Chunker
  participant E as Embeddings
  participant V as ChromaDB
  participant S as SQLite
  U->>P: file bytes + metadata
  P->>X: extract_text (PDF/DOCX/MD/TXT, YAML front matter)
  P->>S: insert document (status=pending)
  P->>C: chunk_text(size, overlap) — heading-aware
  P->>E: embed("title + heading + chunk")
  P->>V: upsert vectors + metadata (department, sensitivity, …)
  P->>S: status=indexed, chunk_count
```

## Question-answering flow (steps 6–10)

```mermaid
sequenceDiagram
  participant B as Browser
  participant A as /api/chat/stream
  participant R as Retriever
  participant V as ChromaDB
  participant L as LLM
  B->>A: question + X-Persona
  A-->>B: event: conversation
  A->>R: retrieve(question, persona)
  R->>V: query(embedding, where = persona filter)
  R->>R: re-check can_access() on every hit; apply similarity threshold
  R->>V: unfiltered query → count withheld chunks only
  A-->>B: event: retrieval (sources, blocked_count)
  alt no hits above threshold
    A-->>B: tokens: "I don't have enough information…" (LLM not called)
  else hits
    A->>L: system prompt + history + <sources> + <question>
    L-->>A: streamed deltas
    A-->>B: event: token …
  end
  A->>A: parse [n] citations, follow-ups, usage, cost; log metrics
  A-->>B: event: done
```

## Enterprise Search flow (Phase 2)

```mermaid
flowchart LR
  Q[query + filters + X-Persona] --> T[query_terms<br/>lowercase, drop stopwords]
  T --> K["Keyword: SQLite FTS5<br/>MATCH quoted terms · BM25<br/>+ SQL access clause"]
  Q --> S["Semantic: embed query →<br/>Chroma where = filters AND persona"]
  K --> P1[can_access re-check]
  S --> P2[can_access re-check<br/>+ similarity threshold]
  P1 --> F{mode}
  P2 --> F
  F -- keyword --> R[rank by BM25]
  F -- semantic --> R2[rank by cosine]
  F -- hybrid --> RRF["RRF: Σ 1/(60 + rank)"]
  R & R2 & RRF --> D[one result per document<br/>excerpt + highlight stems]
  D --> O[results + blocked_count + latency]
```

The FTS5 table `chunks_fts` holds the same chunks as Chroma (written in the same ingestion
step), so keyword and semantic results refer to identical `document_id::chunk_index` ids and can
be fused. In production this would be OpenSearch/Elasticsearch (BM25) plus a vector index, or
PostgreSQL with `tsvector` + pgvector.

## Playground and evaluation flow (Phase 3)

```mermaid
flowchart LR
  PG[Playground page<br/>config A + config B] -->|POST /playground/run ×2| PS
  EV[Evaluations page] -->|POST /evals/runs| ER[EvalRunner<br/>questions.json]
  ER -->|each question as its own persona| PS[PlaygroundService.run]
  PS --> M{mode}
  M -- llm_only --> L[LLM: system prompt + question]
  M -- rag --> RT{retrieval}
  RT -- semantic --> SEM[Retriever<br/>Chroma + threshold]
  RT -- keyword --> KW[SearchService.keyword_chunks<br/>FTS5 BM25]
  RT -- hybrid --> H[both, fused with RRF]
  SEM & KW & H --> G{any hits?}
  G -- no --> NE[insufficient evidence<br/>LLM not called]
  G -- yes --> L2[LLM: build_messages]
  L & L2 & NE --> LOG[(ai_requests<br/>kind = playground / eval)]
  ER --> SC[score: retrieval_hit · citation ·<br/>answer_contains · refusal · no_leak ·<br/>current_source · guardrail]
  SC --> DB[(eval_runs)]
  LOG --> OBS[GET /metrics/overview → Observability page]
```

The Playground is stateless (no conversation history) and non-streaming, so one response can
carry the whole trace: sources with scores and ranks, the exact prompt, usage, cost and latency.
Evals call the same `PlaygroundService.run`, so what you inspect in the Playground is exactly what
the evals measure. Permission checks are identical to the Assistant's. `ai_requests` holds only
metrics (never questions, answers or document text), which is why the dashboard can show it.

## Enterprise context layer

```mermaid
flowchart LR
  Q[question + persona] --> IG[input guardrails<br/>PII redaction · injection block]
  IG -- blocked --> AUD
  IG --> C{answer cache<br/>question + access scope<br/>+ corpus version}
  C -- hit, $0 --> AUD
  C -- miss --> R[permission-aware retrieval<br/>Chroma where + can_access]
  R -->|top_k × 3 candidates| RK[EnterpriseRanker<br/>relevance × signals × lifecycle]
  RK --> SS[drop superseded<br/>if replacement present<br/>+ context budget]
  SS --> CG[context guardrail<br/>quarantine embedded instructions]
  CG --> LLM[LLM]
  LLM --> OG[output guardrails<br/>PII · grounding · UPL note]
  OG --> AUD[(ai_audit<br/>metadata only)]
```

`app/context/` holds the pieces: `ranking.py`, `guardrails.py`, `governance.py` and `cache.py`
(in-memory, per process, keyed by the redacted question, the asker's access scope and a corpus
version, so an answer is never served to someone with different permissions). The
Playground toggles ranking (`relevance` / `enterprise`) and guardrails (monitor / enforce) per run;
permissions are never a toggle. The Assistant runs with both on (output guardrails excepted,
because its answer is streamed). `ai_audit` stores which documents were used (and cited), how many
were withheld, which guardrails acted and the outcome, never question or answer text. Executives
see every record via `GET /api/audit`; other personas see their own.

## Permission model (simulated)

| Persona | Departments ("department" docs) | Confidential |
|---|---|---|
| Sales Representative | Sales, Customer Success, Product Management | ✗ |
| Customer Success Manager | Customer Success, Customer Support, Sales, Product Management | ✗ |
| Engineering Manager | Engineering, Product Management, Customer Support | ✗ |
| Executive | all | ✓ |
| Legal Counsel · ACME | ACME's `privileged` matter files only (Nova Software and Horizon Capital matters have no counsel persona) | ✗ |

Documents tagged `company` are visible to everyone except Legal Counsel. Enforcement happens in
`Retriever` (Chroma `where` filter + Python re-check), in keyword search (SQL condition +
re-check) and in every document endpoint (`403`). The frontend never filters for security.

**Client ethical walls.** Matter files carry `sensitivity: privileged` and a `client`. Only the
Legal Counsel assigned to that client can read them, and a client-scoped persona reads nothing
else. Executives are outside the wall. Walled-off documents are also left out of every
withheld/hidden count and return `404` like a missing document (`policy.counts_as_withheld`),
so their existence is not revealed. The answer cache is keyed by client; uploads cannot be
`privileged` or carry a `client`. Tests: `backend/tests/test_client_isolation.py`.

## Provider interfaces

```mermaid
classDiagram
  class LLMProvider { +stream_chat(messages) +complete(messages) }
  class EmbeddingProvider { +embed(texts) +default_threshold }
  class VectorStore { +upsert() +query(where) +delete_document() }
  LLMProvider <|-- OpenAIProvider
  LLMProvider <|-- MockProvider
  LLMProvider <|.. AnthropicProvider : future
  LLMProvider <|.. OllamaProvider : future
  EmbeddingProvider <|-- OpenAIEmbeddings
  EmbeddingProvider <|-- LocalHashEmbeddings
  VectorStore <|-- ChromaVectorStore
  VectorStore <|.. PgVectorStore : future
```

`OPENAI_BASE_URL` already allows any OpenAI-compatible endpoint (Azure OpenAI, vLLM, Ollama's
OpenAI API).

## Extension points (Phase 4, not implemented)

```mermaid
flowchart TB
  subgraph Ingestion side
    CONN[connectors/base.py<br/>Drive · Slack · Jira · Confluence · GitHub · Salesforce · Gong] --> ING[IngestionPipeline]
    JOBS[Scheduled jobs<br/>sync · re-index · evals] --> CONN
  end
  subgraph Answer side
    AG[agents/ orchestrator<br/>tool calling, multi-agent] --> MCPC[mcp/ client → external tools]
    AG --> RET[Retriever]
    GR[graph/ GraphRAG<br/>entities.json] --> RET
  end
  MCPS[mcp/ server] --> RET
  SSO[SSO / OIDC] --> P[current_persona()]
```

Connectors (bulk ingestion) and MCP (live tool use at answer time) are separate on purpose:
different security models, latencies and failure modes.

## Data stores

| Store | Holds | Production equivalent |
|---|---|---|
| SQLite `clause_effect.db` | documents (+full text, lifecycle), FTS5 keyword index of chunks, conversations, messages, request metrics, feedback, views, eval runs, audit trail | PostgreSQL (+ tsvector / OpenSearch) |
| ChromaDB `chroma/` | chunk text, vectors, filterable metadata; one collection per embedding model | pgvector, OpenSearch, Pinecone |
| `uploads/` | original uploaded files | S3 / GCS / Azure Blob |

All under `DATA_DIR` (default `data/runtime`, `/data` in Docker).

## Cloud deployment

**Today (Render, see [DEPLOY.md](DEPLOY.md)):** one container built from the root `Dockerfile`.
FastAPI serves `/api` and the React build from the same origin; SQLite, Chroma and uploads
live on a persistent disk at `/data`. `core/access.py` adds the shared-password gate (signed
HttpOnly cookie carrying a random visitor id, which scopes conversations), per-IP rate limits
on the routes that call the LLM, and `providers/llm/budget.py` wraps the model so that once the
day's logged cost reaches `DAILY_BUDGET_USD` answers come from the offline mock. All of it is
off unless configured, so local development is unchanged. One instance only.

**Scaling out later.** The container maps onto managed services:

| | AWS | Google Cloud | Azure |
|---|---|---|---|
| Frontend | S3 + CloudFront | Cloud Storage + CDN / Cloud Run | Static Web Apps |
| Backend | ECS Fargate / App Runner | Cloud Run | Container Apps |
| SQLite → | RDS PostgreSQL | Cloud SQL | Azure Database for PostgreSQL |
| Chroma → | RDS + pgvector / OpenSearch | Cloud SQL + pgvector / Vertex Vector Search | PG + pgvector / AI Search |
| Uploads → | S3 | GCS | Blob Storage |
| Secrets | Secrets Manager | Secret Manager | Key Vault |
| SSO | Cognito / Okta | Identity Platform / Okta | Entra ID |

Steps: (1) implement `PgVectorStore` and a Postgres repository, (2) object-storage upload
adapter, (3) OIDC in `current_persona()` replacing the shared password, (4) move the rate limiter
and answer cache to Redis, (5) push the image to a registry and deploy with secrets injected
as env vars. Single-instance
Chroma/SQLite must not be scaled horizontally — move to managed databases first.
