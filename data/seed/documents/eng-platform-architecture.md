---
title: "Architecture Overview: BetterCallAI Platform"
department: Engineering
doc_type: Architecture Document
sensitivity: department
source: GitHub export
author: Kenji Watanabe
date: 2026-06-30
products: [BetterCallAI Formation, Compliance Autopilot, BetterCallAI Partner API, BetterCallAI Docs]
---
# Architecture Overview: BetterCallAI Platform

> **Synthetic data.** BetterCallAI, Clause & Effect and every person, customer and figure below are fictional, generated for demonstration only.

## High-level design
The platform is a set of domain services behind an API gateway, deployed on a managed Kubernetes cluster in two cloud regions (us-east primary, us-west standby).

## Core services
- **Web App** — React single-page app and server-side rendered marketing pages.
- **Order Service** — checkout, packages and payments.
- **Formation Service** — builds state-specific filing packets and tracks status.
- **State Filing Gateway** — adapters for each state's e-filing API or portal automation; queues submissions and handles retries.
- **Compliance Engine** — deadline calculation and auto-filing for Compliance Autopilot.
- **Document Service** — BetterCallAI Docs templates, rendering and e-signature.
- **Partner API Gateway** — OAuth2 client credentials, rate limiting (100 requests/second per partner) and webhooks.

## Data
- PostgreSQL per service (managed, multi-AZ).
- Kafka for domain events such as filing.submitted and filing.accepted.
- Object storage for generated PDFs and state receipts, encrypted with per-tenant keys.

## Reliability targets
- Customer-facing availability SLO: 99.9% monthly.
- State Filing Gateway: 99.5% (dependent on state systems).

## Observability
OpenTelemetry traces, centralised logs with PII redaction, and paging through the on-call tool.

## Known gaps
Certificate rotation for state connectors was manual until the August 2026 incident; automation shipped in September.
