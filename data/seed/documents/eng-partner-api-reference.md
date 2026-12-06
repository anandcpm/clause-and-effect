---
title: "Partner API Reference (v1)"
department: Engineering
doc_type: Product Documentation
sensitivity: company
source: GitHub export
author: Rosa Delgado
date: 2026-07-22
customers: [Fernway Bank, Quillstone Accounting]
products: [BetterCallAI Partner API]
---
# Partner API Reference (v1)

> **Synthetic data.** BetterCallAI, Clause & Effect and every person, customer and figure below are fictional, generated for demonstration only.

## Authentication
OAuth2 client-credentials flow. Tokens expire after 60 minutes. Sandbox and production use separate credentials.

## Rate limits
100 requests per second per partner; bursts up to 200. Responses include X-RateLimit-Remaining headers. Exceeding limits returns HTTP 429.

## Core endpoints
- POST /v1/formations — create a formation order (entity type, state, members, package).
- GET /v1/formations/{id} — order and filing status.
- POST /v1/name-checks — check business name availability in a state.
- GET /v1/entities/{id}/deadlines — upcoming compliance deadlines (Autopilot customers).
- POST /v1/webhooks — register a webhook URL.

## Filing statuses
received → in_review → submitted_to_state → accepted | rejected. Rejections include a machine-readable reason (for example name_conflict or missing_information).

## Webhooks
Events: formation.status_changed, entity.deadline_upcoming. v1 webhooks retry 3 times over 1 hour; v2 (Q1 2027) adds signatures and exponential retries over 24 hours.

## Errors
Standard JSON error body with code, message and request_id. Include the request_id when contacting partner support.

## Sandbox
Sandbox filings complete in under a minute with simulated state responses. Use the name "REJECT TEST LLC" to simulate a name-conflict rejection.
