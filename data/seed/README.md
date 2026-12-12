# Synthetic seed dataset

**Everything in this folder is fictional and synthetic.** BetterCallAI, Clause & Effect, every
customer, employee, competitor, figure and event was invented for this demo. Any resemblance
to real companies or people is coincidental. Do not add real confidential data here.

- `documents/` — Markdown files with YAML front matter (`department`, `doc_type`,
  `sensitivity`, `source`, `customers`, `products`…). The seed script indexes each one.
- `entities.json` — customers, products, employees, competitors and their relationships.
  Not used by RAG yet; it exists for future GraphRAG experiments.

Sensitivity levels drive the simulated access control:
`company` (all employees) · `department` (roles covering that department) · `confidential`
(executives only) · `privileged` (one client's matter files, tagged with `client:`; only the
Legal Counsel assigned to that client, behind an ethical wall).

`matter-*.md` are three client matters handled through the BetterCallAI Attorney Network:
ACME (commercial contract dispute, BCA-ACME-2026-014), Nova Software (IP
infringement, BCA-NOVA-2026-021) and Horizon Capital (M&A due diligence, BCA-HZN-2026-007).

Re-seed at any time with `make seed` (or `make reset` to wipe everything first).
