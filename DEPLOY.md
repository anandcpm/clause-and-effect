# Deploying Clause & Effect to Render

This puts the demo at a public HTTPS address (for example
`https://clause-and-effect.onrender.com`). It runs as one container: FastAPI serves the API
and the built React app. Visitors sign in with a shared password, and your OpenAI spend is
capped per day.

**Cost:** about $7/month for Render's Starter instance, plus $0.25/month for the 1 GB disk,
plus OpenAI usage (at most `DAILY_BUDGET_USD` a day, $2 by default).

## What you need

- A Render account (render.com), signed in with the GitHub account that owns this repo.
- An OpenAI API key. Create a **separate key for the hosted demo**, in its own OpenAI project
  with a monthly budget set in the OpenAI dashboard. That budget is the hard stop; the app's
  daily cap is a softer one in front of it.
- A shared password for visitors. Choose a long one, since anyone who has it can spend up to
  the daily budget.

## First deploy (about 10 minutes, then a 5–10 minute build)

1. Merge the branch that adds `render.yaml` into `main`. Render deploys from `main`.
2. In the Render dashboard choose **New → Blueprint**. Connect GitHub if asked, and give Render
   access to the `clause-and-effect` repository only.
3. Pick the repository. Render reads `render.yaml` and shows one web service with a disk.
4. Fill in the two secrets it asks for:
   - `OPENAI_API_KEY`: the demo key.
   - `ACCESS_PASSWORD`: the shared password.
   `SESSION_SECRET` is generated for you. Secrets live in Render, never in git.
5. Click **Apply**. The first start seeds the synthetic dataset onto the disk, which embeds
   99 chunks with OpenAI (well under one cent).
6. Open the service URL, sign in with the password, and try **Better Call AI** (the AI Playground).

After that, every push to `main` redeploys automatically. The disk keeps documents,
conversations, metrics and the audit trail across deploys.

## Sharing it

Send people the URL and the password separately. Each visitor gets a 7-day sign-in cookie and
sees only their own Assistant conversations. Personas are still simulated: anyone signed in
can switch between them, which is the point of the demo.

To revoke access, change `ACCESS_PASSWORD` **and** `SESSION_SECRET` in Render
(**Environment**). Changing both signs everyone out.

## Settings (Render → Environment)

| Variable | Default in `render.yaml` | What it does |
|---|---|---|
| `ACCESS_PASSWORD` | (you set it) | Shared password. Blank = no sign-in (not recommended when hosted). |
| `SESSION_SECRET` | generated | Signs the sign-in cookie. |
| `DAILY_BUDGET_USD` | `2` | When the day's logged OpenAI cost reaches this, answers come from the free offline model until midnight UTC. The header chip says so. |
| `RATE_LIMIT_PER_MINUTE` | `10` | Model calls per visitor IP per minute (an eval run counts as 5). |
| `RATE_LIMIT_PER_DAY` | `150` | Model calls per visitor IP per day. |
| `ALLOW_DOCUMENT_CHANGES` | `false` | Read-only Knowledge Hub, so one visitor cannot upload, delete or re-index documents for everyone. |
| `LLM_MODEL` | `gpt-4.1-mini` | Any variable from `.env.example` can be set here too. |

## Operating it

- **Logs:** Render → the service → **Logs**. They contain request metrics only, never questions,
  answers or document text.
- **Spend:** the app's **Observability** page shows cost per day; the OpenAI dashboard shows
  the real bill.
- **Reset the demo data:** Render → **Shell**, then run
  `cd /app/backend && python -m scripts.seed --reset`.
- **Pause it:** Render → **Settings → Suspend service** (no instance charges while suspended).

## Limits of this setup

- One instance only. SQLite, Chroma, the rate limiter and the answer cache live on one machine,
  so the service must not be scaled out. Moving past that is the rest of Phase 4: PostgreSQL +
  pgvector, object storage and a shared cache.
- The password is a shared demo gate, not identity. Real sign-in (OIDC/SSO) would replace it
  and set the persona from a verified identity.
- Deploys restart the single instance, so there are a few seconds of downtime per deploy.

## Environments: local dev, QA and PROD

All three can run at the same time. Each has its own data and settings.

| | Local dev | QA (your Mac, Docker) | PROD (Render) |
|---|---|---|---|
| Address | http://localhost:5173 | http://localhost:8080 | your `onrender.com` URL |
| Runs | `make dev` (hot reload) | `make qa-up`: the exact image PROD builds | Render, from `main` |
| Settings | `.env` | `.env.qa` | Render → Environment |
| Data | `data/runtime/` | Docker volume `clause-and-effect-qa_qa-data` | Render disk |
| OpenAI key | your dev key | a separate QA key, or blank for offline | the PROD key |
| Header badge | none | **QA** | none |

QA is bound to `127.0.0.1`, so only this Mac can reach it.

### Release flow

1. Build on a branch with `make dev`; `make test` must pass.
2. `make qa-up`, then `make smoke` and a quick look at the change in the browser. QA runs the
   PROD image with PROD's protections on (sign-in, rate limits, budget, read-only Knowledge Hub).
3. Open a PR; merging to `main` deploys PROD on Render automatically.
4. When Render shows the deploy as live: `make smoke URL=https://<your-app>.onrender.com`.
   If it fails, roll back in Render → **Events** (pick the previous deploy → **Rollback**).

### Smoke test

`make smoke` checks a running QA or PROD through its public API, about 15 checks in a few
seconds: health, sign-in (wrong password refused, right one accepted), documents indexed,
budget not used up, read-only Knowledge Hub, prompt injection blocked, confidential documents
withheld from the Sales Rep, the current discount policy winning over the superseded one, and
a streamed Assistant answer. It exits non-zero on any failure.

- The password is read from `.env.qa` for QA. For PROD it asks (input hidden), or set
  `SMOKE_PASSWORD` in your shell. It is never printed.
- It makes four model calls (well under one cent) and counts against your IP's rate
  limit. `make smoke ARGS=--no-llm` skips the model checks.
- It deletes the Assistant conversation it creates; the audit trail and metrics keep a record
  of the run, as they do for any visitor.

### QA commands

| Command | What it does |
|---|---|
| `make qa-env` | Create `.env.qa` from `.env.qa.example`; then set `ACCESS_PASSWORD` (and a QA key) |
| `make qa-up` | Build and start QA in the background (first build takes a few minutes) |
| `make qa-logs` | Follow QA logs |
| `make qa-down` | Stop QA, keep its data |
| `make qa-reset` | Stop QA and delete its data; the next `qa-up` re-seeds |
| `make smoke` | Smoke-test QA (add `URL=https://…` for PROD) |

QA needs Docker Desktop (docker.com, free for personal use and small businesses) or another
Docker engine such as OrbStack or Colima.
