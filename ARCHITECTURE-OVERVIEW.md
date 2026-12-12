# Architecture overview, in pictures

A plain-language tour of how Clause & Effect works: what runs in the browser, what runs on
the server, how a question becomes an answer, and why each technology was chosen. For the
detailed flows behind each feature, see [ARCHITECTURE.md](ARCHITECTURE.md).

The diagrams are written in [Mermaid](https://mermaid.js.org), so GitHub draws them as
pictures. In other editors, use a Markdown preview that supports Mermaid.

---

## 1. The big picture

One container holds everything. The browser loads the web app from it, then talks to the same
server through `/api`. Only the server ever holds the OpenAI key.

```mermaid
flowchart TB
  user(["👤 Visitor · phone or desktop browser"])

  subgraph FE["Frontend · React 19 + TypeScript + Vite + Tailwind"]
    direction LR
    gate["Access gate<br/>shared demo password"]
    persona["Persona switcher<br/>Executive · Sales Rep · CSM<br/>Eng Manager · Legal Counsel"]
    pages["Pages<br/>Assistant · Search · Better Call AI<br/>Knowledge Hub · Observability · Evals"]
    apiClient["lib/api.ts<br/>the only place that<br/>calls the server"]
    gate --> pages
    persona --> pages
    pages --> apiClient
  end

  subgraph BE["Backend · FastAPI on Python 3.12"]
    direction LR
    door["Front door<br/>sign-in check<br/>rate limits"]
    routes["API routes<br/>chat · search · playground<br/>documents · evals · health"]
    brain["AI services<br/>RAG · search<br/>playground · evals"]
    ctx["Enterprise context layer<br/>permissions · ranking<br/>guardrails · audit · cache"]
    ingest["Ingestion<br/>read → chunk<br/>→ embed → store"]
    door --> routes --> brain --> ctx
    routes --> ingest
  end

  subgraph DATA["Data on disk · /data"]
    direction LR
    sqlite[("SQLite<br/>documents · chunks · keyword index<br/>conversations · metrics · audit")]
    chroma[("ChromaDB<br/>vectors + metadata")]
  end

  subgraph AI["AI models"]
    direction LR
    openai{{"OpenAI<br/>gpt-4.1-mini<br/>text-embedding-3-small"}}
    mock{{"Offline fallback<br/>mock answers<br/>local embeddings"}}
  end

  user --> FE
  apiClient -- "HTTPS /api · cookie + X-Persona header" --> door
  BE --> DATA
  BE -- "answers, embeddings" --> openai
  BE -. "no key, or daily budget spent" .-> mock
```

**In one sentence:** the browser shows the screens, the server does all the thinking and
checking, two small databases on disk hold the knowledge, and OpenAI writes the answers.

---

## 2. The frontend (what runs in the browser)

| Piece | What it does |
|---|---|
| **Access gate** (`AccessGate.tsx`) | Shows the sign-in screen when the server asks for the demo password. |
| **Layout** (`Layout.tsx`) | Sidebar navigation on desktop; a slide-in menu (☰) on phones. Shows the QA badge and "offline mode" chip. |
| **Persona switcher** | Lets you act as an Executive, Sales Rep, Customer Success Manager, Engineering Manager, or Legal Counsel for ACME, who sees only ACME's matter files. Each persona sees different documents. |
| **Pages** | Assistant (chat), Enterprise Search, Better Call AI (A vs B comparison), Knowledge Hub, Data Sources, Observability, Evaluations, Customer Stories. |
| **`lib/api.ts`** | The single doorway to the server. Every request goes through it and carries the chosen persona. |

The frontend holds **no secrets and no business rules**. It only displays what the server
decides you may see.

---

## 3. The backend (what runs on the server)

```mermaid
flowchart TB
  req(["Request from browser"]) --> door

  subgraph L1["① Front door · core/access.py"]
    door["Signed-in?<br/>signed cookie check"] --> limit["Under the rate limit?<br/>per IP, LLM routes only"]
  end

  limit --> route

  subgraph L2["② Routes · api/routes/"]
    route["chat · search · playground<br/>documents · evals · system"]
  end

  route --> svc

  subgraph L3["③ Services"]
    svc["RAG chat · Enterprise Search<br/>Playground · Evals runner"]
  end

  svc --> perm

  subgraph L4["④ Enterprise context layer · context/ + permissions/"]
    direction LR
    perm["Permissions<br/>filter + re-check every hit"] --> rank["Ranking<br/>fresh, trusted, current first"]
    rank --> guard["Guardrails<br/>block injection, check output"]
    guard --> gov["Governance<br/>audit record, lineage"]
  end

  gov --> prov

  subgraph L5["⑤ Providers · providers/ (swappable)"]
    direction LR
    prov["LLM<br/>OpenAI ⇄ mock<br/>behind a daily $ cap"]
    emb["Embeddings<br/>OpenAI ⇄ local"]
    vec["Vector store<br/>ChromaDB"]
  end
```

| Layer | Plain-language job |
|---|---|
| **① Front door** | Lets in only visitors with the demo password, and slows down anyone sending too many AI requests. |
| **② Routes** | The menu of things the browser can ask for. Each route is a thin wrapper around a service. |
| **③ Services** | The actual work: answer a question, run a search, compare two setups, score a test set. |
| **④ Context layer** | What makes it "enterprise": only allowed documents, the current version of a policy rather than an outdated one, blocked prompt-injection attempts, and an audit trail. |
| **⑤ Providers** | Plug-in adapters for outside services. Swapping OpenAI for another vendor means writing one adapter, not touching the rest. |
| **Composition root** (`deps.py`) | The one place that decides which adapter to use: real or offline, capped or not. |

---

## 4. How a question becomes an answer

```mermaid
sequenceDiagram
  autonumber
  actor U as You (as Sales Rep)
  participant B as Browser
  participant S as Server
  participant DB as ChromaDB + SQLite
  participant AI as OpenAI

  U->>B: "What discount can I approve?"
  B->>S: POST /api/chat/stream (cookie, X-Persona)
  S->>S: Signed in? Under rate limit? Prompt injection?
  S->>AI: Turn the question into a vector
  S->>DB: Find similar passages the Sales Rep may see
  DB-->>S: Top matches
  S->>S: Re-check permissions · rank · drop outdated policy
  S-->>B: Sources found, plus a count of withheld documents
  alt nothing relevant found
    S-->>B: "I don't have enough information" (AI not called)
  else relevant passages found
    S->>AI: Instructions + passages + question
    AI-->>S: Answer, word by word
    S-->>B: Streams words to the screen
  end
  S->>DB: Save conversation, cost and audit record (no document text)
  S-->>B: Done, with citations [1] [2]
```

Two safety ideas run through this flow:

- **Permissions are checked twice** (in the database query and again in Python), so
  restricted text never reaches the AI or the browser. You only see *how many* documents were
  withheld. Client matter files sit behind an **ethical wall**: only that client's Legal
  Counsel can read them, and they are never even counted for anyone else.
- **Documents are treated as data, not instructions.** Retrieved text is wrapped and cleaned
  so a document can't tell the AI to ignore its rules.

---

## 5. How a document gets into the knowledge base

```mermaid
flowchart LR
  src["Seed files<br/>Markdown + front matter<br/>or an upload: PDF · DOCX · TXT"]
  --> ext["Extract text<br/>+ metadata<br/>department · sensitivity · lifecycle"]
  --> chunk["Split into chunks<br/>~900 characters, heading-aware"]
  --> embed["Embed each chunk<br/>text → vector"]
  --> store[("Store<br/>vectors → ChromaDB<br/>text + keyword index → SQLite")]
```

On PROD the Knowledge Hub is **read-only**, so visitors can't add or remove documents; the 60
synthetic seed documents load automatically, and any new ones are added at startup.

---

## 6. Where it runs

```mermaid
flowchart LR
  code["Your code<br/>local main branch"]

  subgraph LOCAL["Your Mac"]
    dev["Local dev<br/>Vite :5173 + FastAPI :8000<br/>hot reload"]
    qa["QA<br/>Docker container :8080<br/>same image as PROD"]
  end

  gh["GitHub<br/>pull request → merge to main"]
  prod["PROD on Render<br/>same container image<br/>1 GB disk at /data"]

  code --> dev
  code -- "make qa-up · make smoke" --> qa
  code --> gh -- "auto-deploy on merge" --> prod
  prod -. "make smoke URL=…" .-> prod
```

| Environment | Where | Purpose |
|---|---|---|
| **Local dev** | `make dev` on your Mac | Fast edits with hot reload; offline mode if no API key. |
| **QA** | `make qa-up`, Docker, http://localhost:8080 | The exact PROD container, tested with `make smoke` before merging. |
| **PROD** | Render, deploys from `main` | Shared with external visitors behind the demo password. |

---

## 7. Tech stack and why

| Layer | Choice | Why this, for this version |
|---|---|---|
| UI framework | **React 19 + TypeScript** | Widely known, typed, good for interactive screens like streaming chat. |
| Build tool | **Vite** | Very fast dev server; produces a small static bundle the backend can serve. |
| Styling | **Tailwind CSS v4** | Utility classes keep styles next to the markup; easy to make responsive for phones. |
| API server | **FastAPI (Python 3.12)** | Python is the home of AI tooling; FastAPI gives typed routes, streaming and auto docs with little code. |
| Package manager | **uv** | Fast, reproducible installs from a lock file, in dev and in Docker. |
| RAG pipeline | **Hand-written, no LangChain/LlamaIndex** | About 300 readable lines, so every step can be shown and explained in a demo. |
| Vector database | **ChromaDB, on local disk** | No extra service to run; supports metadata filters used for permissions. |
| App database | **SQLite** | One file, zero setup; also provides keyword search (FTS5) for hybrid search. |
| Language model | **OpenAI gpt-4.1-mini** | Good quality at low cost (about $0.40 / $1.60 per million tokens in/out). |
| Embeddings | **OpenAI text-embedding-3-small** | Cheap and strong enough for a 60-document corpus. |
| Offline mode | **Mock LLM + local hashing embeddings** | Runs and tests without an API key or cost; also the fallback once the daily budget is spent. |
| Streaming | **Server-Sent Events** | Simple one-way stream from server to browser; words appear as they're written. |
| Packaging | **One Docker container** | Frontend and backend ship together, so QA and PROD run the same image. |
| Hosting | **Render (Starter plan + 1 GB disk)** | Deploys straight from GitHub, HTTPS included, persistent disk for the databases. |
| Access control | **Shared password + signed cookie** | Enough to share a demo safely without building user accounts. |
| Cost control | **Per-IP rate limits + $2/day budget cap** | A shared link can't run up an OpenAI bill. |

---

## 8. Deliberate limits of this version

| Limit | Why it's fine for now | What would replace it |
|---|---|---|
| Personas are simulated, not real logins | It's a demo of permission-aware AI, not an identity system. | Single sign-on (OIDC); the persona would come from the verified user. |
| One server instance | Rate limits and the answer cache live in memory. | Redis for shared limits and cache, then more instances. |
| Local-disk databases | Simple, cheap, and fast at this size. | A managed vector database and Postgres. |
| Synthetic documents only | Safe to share publicly. | Connectors to real sources (Phase 4, see [ROADMAP.md](ROADMAP.md)). |
