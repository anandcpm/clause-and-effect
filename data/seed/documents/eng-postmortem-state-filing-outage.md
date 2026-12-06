---
title: "Incident Postmortem: State Filing Gateway Outage (Aug 14, 2026)"
department: Engineering
doc_type: Report
sensitivity: department
source: GitHub export
author: Rosa Delgado
date: 2026-08-21
products: [State Filing Gateway, BetterCallAI Formation, Compliance Autopilot]
---
# Incident Postmortem: State Filing Gateway Outage (Aug 14, 2026)

> **Synthetic data.** BetterCallAI, Clause & Effect and every person, customer and figure below are fictional, generated for demonstration only.

**Severity:** Sev-1 · **Duration:** 3 hours 47 minutes · **Incident commander:** Rosa Delgado · Blameless format

## Summary
On August 14, 2026 the State Filing Gateway stopped submitting filings to all states for 3h47m. **1,240 filings were delayed**; none were lost. 37 customers with same-day expedited orders missed their promised date and received refunds of the expedite fee.

## Root cause
1. The TLS client certificate used by the **Delaware connector expired** at 09:12 ET. Rotation was a manual task and the reminder went to a former employee's inbox.
2. Delaware submissions failed and were retried immediately without backoff. The resulting **retry storm** exhausted the shared worker pool, blocking submissions for every other state.

## Timeline (ET)
- 09:12 certificate expires; error rate climbs.
- 09:31 on-call paged by queue-depth alert.
- 10:05 Sev-1 declared; status page updated.
- 11:40 root cause identified.
- 12:44 new certificate installed; queue fully drained by 12:59.

## What went well
No data loss; the queue preserved every submission. Support had macros ready within an hour.

## Action items
- Automate certificate rotation with 30-day expiry alerts (done, September 2026).
- Per-state circuit breakers and bulkheads so one state cannot starve others (done).
- Exponential backoff with jitter on retries (done).
- Add a synthetic filing test per state every 15 minutes (due Q4 2026).
