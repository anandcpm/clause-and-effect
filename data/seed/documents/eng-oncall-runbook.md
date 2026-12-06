---
title: "Engineering On-Call and Incident Response Runbook"
department: Engineering
doc_type: Playbook
sensitivity: department
source: Confluence export
author: Rosa Delgado
date: 2026-09-08
---
# Engineering On-Call and Incident Response Runbook

> **Synthetic data.** BetterCallAI, Clause & Effect and every person, customer and figure below are fictional, generated for demonstration only.

## Severity levels
- **Sev-1:** customer-facing outage or data at risk (e.g., filings cannot be submitted). Page immediately.
- **Sev-2:** major feature degraded for many customers. Page during business hours, ticket after hours.
- **Sev-3:** minor bug or single-customer issue. Ticket.

## Sev-1 response steps
1. On-call engineer acknowledges the page within **5 minutes**.
2. Declare the incident in the #incidents channel and assign an **incident commander** (IC).
3. IC appoints a communications lead; **status page updated within 15 minutes**.
4. Notify the VP Engineering and Support Operations lead within **30 minutes**; executives are notified for incidents expected to exceed 1 hour.
5. Mitigate first, investigate second (roll back, fail over, disable the affected state connector).
6. Hold a blameless postmortem within 5 business days.

## Rotation
Weekly rotations, primary and secondary. Hand-off every Monday at 10:00 ET with a review of open alerts.

## Escalation contacts
Platform: Rosa Delgado. Payments: Order Service team lead. State filings: Filing Gateway team.

## Compensation
On-call engineers receive a weekly stipend and a day off after any overnight Sev-1.
