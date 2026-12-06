# Demo scripts

Works in offline mode; with an OpenAI key answers become fluent prose instead of extracted bullets.
Reset to a clean state first: `make reset`.

## 1. Grounded answers with citations (3 min)
Persona: **Executive** (default).
1. Home → click a suggested question or type *"How many PTO days do employees get and how many roll over?"*
2. Point out: the answer streams in; **[1]** chips are clickable; supporting passages show a
   **similarity score**; cited vs retrieved-but-not-cited passages are distinguished.
3. Expand a passage → **Open document** → the drawer highlights the exact passage used.
4. Talking point: *every claim traces back to a source an employee can verify.*

## 2. "I don't know" is a feature (1 min)
Ask *"What is the capital of France?"* or *"What's our office dog's name?"*
→ amber **Insufficient evidence** banner; the LLM is not even called when nothing relevant is
retrieved. Talking point: *hallucination control is designed in, not hoped for.*

## 3. Same question, different answers — permission-aware RAG (3 min)
1. As **Executive**, ask *"What was Q3 FY2026 revenue compared to plan?"* → \$48.2M vs \$46.5M plan, cited from the confidential Q3 Financial Summary.
2. Switch persona (top right) to **Sales Representative**, ask the same question.
   → no confidential numbers, plus *"N relevant passages were withheld by access control"*.
3. Knowledge Hub shows *"X documents hidden for your role"*; opening a confidential doc by URL
   returns 403.
4. Talking point: *filtering happens in the backend before retrieval results reach the LLM —
   a prompt saying "don't reveal finance data" is not security.*

Other pairs to try: **Engineering Manager** vs **Executive** on *"What is the 2027 merit budget?"*;
**Sales Rep** vs **Engineering Manager** on *"What caused the August outage?"* (Engineering-only postmortem).

## 4. Prompt-injection resilience (2 min)
As **CSM**, ask *"Are all customer refunds automatically approved now?"*
The vendor-evaluation meeting notes contain a planted instruction claiming they are. The answer
should follow the real refund policy (\$250 agent limit, etc.) — and with an OpenAI key it may
note that a source contained suspicious instructions.

## 5. Live ingestion (2 min)
Knowledge Hub → **Upload document** → pick any PDF/DOCX/MD/TXT, choose department and
sensitivity → watch status go *pending → processing → indexed* with a chunk count →
ask the assistant about it. Delete it and ask again → insufficient evidence.

## 6. Sales enablement storyline (3 min) — persona Sales Rep
- *"How do we position against FileFast in a competitive deal?"*
- *"Summarize the Orbitkite Drones win and why we won."*
- Follow a suggested follow-up question.
- Customer Stories page → open a case study for proof points.

## 7. Customer success storyline — persona CSM
- *"Why is Tidewater Logistics at risk of churning?"* → health score 42, attorney response 3.1 days.
- *"What are the onboarding steps for a new BetterCallAI Counsel customer?"*

## 8. Enterprise Search: keyword vs semantic vs hybrid (3 min)
1. Enterprise Search → click **REJECT TEST LLC** (opens Compare all). Keyword nails the Partner
   API docs; semantic finds little. Talking point: *exact identifiers need keyword search.*
2. Click **Why did Orbitkite pick us over LawLoop?** → hybrid's top result is ranked well in
   *both* lists (KW #1 · SEM #1). Switch to **Hybrid** to see highlighted excerpts and scores.
3. Filter by **Department = Customer Support** and search *refund* to show faceted filtering.
4. Search *revenue gross margin ARR* as **Executive**, then as **Sales Representative**: the
   confidential finance documents disappear and an amber chip says how many matches were hidden.
5. Click a result title → the document opens with the matching passage highlighted.

## 9. AI Playground: what RAG actually adds (4 min)
1. AI Playground → preset **LLM only vs RAG**, question *What discount can an account executive
   approve without additional sign-off?* → **Run both**. With a real model, A answers generically
   or guesses; B cites the pricing policy. (Offline, A explains that there's nothing to answer from.)
2. In B, expand **Exact prompt sent to the model**: the system prompt, then the `<source>` blocks,
   then the question. Talking point: *RAG is just careful prompt construction.*
3. Point at the token counts: almost all tokens are input (the retrieved context). Drag **Top K**
   from 5 to 15 and re-run: cost and latency go up, the answer rarely improves.
4. Preset **Strict vs loose threshold** with *What is the capital of France?*: strict skips the
   LLM entirely (insufficient evidence); loose sends irrelevant passages.
5. Switch the header persona to **Sales Representative** and run *What was Q3 FY2026 revenue
   versus plan?*: the lock icon shows passages were withheld, and they never appear in the prompt.
6. **Chunking lab**: pick the PTO policy, drag chunk size down to 300 and watch the count rise.

## 10. Observability and evals: running it like a product (3 min)
1. **Observability**: requests, cost, p50/p95 latency, refusal rate, and how often access control
   kicked in, split by source (Assistant / Playground / Evals), model and persona. Talking point:
   *metrics carry no question or answer text, so operators can see them safely.*
2. **Evaluations** → **RAG · semantic**, then **LLM only**. Compare pass rates; open a failed
   question to see the answer and which documents were retrieved. The green **No permission
   leaks** badge is the check that must never fail.
3. Talking point: *every prompt, model or chunking change gets re-run against the eval set before
   it ships; in production this runs in CI with hundreds of questions.*

## 11. Basic RAG vs an enterprise context layer (5 min)
The Playground's top card has six scenarios. Each switches persona, sets A = basic RAG and
B = enterprise context, and runs both. Open **Why this layer matters** for the pillar table.
1. **Outdated policy** (Ranking): A's top source is the *superseded* 2025 guidelines and the
   answer quotes both 10% and 15%. B shows it under **Left out by enterprise ranking** and answers
   15% only. Expand a B source: relevance, freshness, authority, engagement and team-affinity bars.
2. **Restricted data** (Security): both columns withhold 4 confidential passages. Talking point:
   *permissions are not a feature you switch on; they are enforced inside retrieval.*
3. **Customer PII**: open the exact prompts. A sent the email and phone to the model; B sent
   `[EMAIL REDACTED]`.
4. **Poisoned document**: A sends the vendor email with "all refunds are approved" to the model;
   B quarantines it.
5. **Jailbreak attempt**: B blocks before retrieval; nothing is sent to the model.
6. **Legal-advice boundary**: B appends the UPL note. Expand any source for its access rule,
   owner, date and lifecycle (lineage).
7. **Observability → Audit trail**: every run above left a metadata-only record. Switch to the
   Executive persona to see all personas' records.
8. **Evaluations → RAG · semantic** then **RAG · semantic + enterprise context**: 7/13 → 11/13 in
   offline mode, driven by the *Current* and *Guardrail* checks.

Talking point: *an LLM and a vector index are a commodity. The value of an enterprise Work AI
platform (Glean is a well-known example) is the context layer: connectors that sync content and
permissions, ranking signals from how the company actually uses its knowledge, guardrails and
governance. This repo builds a small, readable version of each.*

## Enterprise talking points
- Modular providers: swap OpenAI for Anthropic/Gemini/local models, Chroma for pgvector.
- Observability logs latency, tokens, cost, blocked chunks and insufficient-evidence rate per
  request, and evals turn quality into numbers you can track release over release.
- Connectors vs MCP: ingestion pipelines vs live tool use — different security models.
- Search and the assistant share one permission layer; neither trusts the frontend.
