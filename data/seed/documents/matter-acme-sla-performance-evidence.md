---
title: "ACME v. Kestrel: SLA performance and delivery evidence"
department: Legal
doc_type: Evidence
sensitivity: privileged
client: ACME
source: BetterCallAI Counsel matter workspace
author: Sal Goodman
date: 2026-08-25
customers: [ACME]
---
# ACME v. Kestrel: SLA performance and delivery evidence

> **Synthetic data.** All companies, people and figures are fictional. **Privileged and confidential: attorney work product, matter BCA-ACME-2026-014.**

Compiled from Kestrel's own monthly service reports, ACME's monitoring tool (UptimeGrid) and the project tracker. Where the two uptime sources differ, both are shown.

## Monthly availability of the integration platform

| Month (2026) | Kestrel report | ACME monitoring | Credit owed under Schedule C |
|---|---|---|---|
| March | 99.6% | 99.5% | none |
| April | 98.9% | 98.7% | 10% |
| May | 97.6% | 97.4% | 15% |
| June | 96.8% | 96.5% | 15% |
| July | 98.1% | 97.9% | 15% (ACME figure) / 10% (Kestrel figure) |

- **April, May, June and July were all below 99.0%** on both sources. That is four months in a six-month period, so the Section 6.5 material-breach trigger (three months) was met at the end of June.
- Service credits claimed by ACME: **$28,600** (April to July, on the $52,000 monthly fee). Kestrel has applied **none** of them to its invoices.

## Priority 1 incidents
- **14 Priority 1 incidents** from April to July. Kestrel restored service within the 4-hour target in only **5** of them.
- Longest outage: **2026-06-12, 19 hours.** Orders could not flow to billing; ACME's finance team re-keyed about 3,100 orders by hand. ACME estimates **$41,000** in overtime and temporary staff for the clean-up.
- Kestrel's own root-cause reports for 9 of the 14 incidents name "insufficient capacity on the message queue cluster", a Vendor-side cause.

## Missed deliverables
- Phase 2 (order-to-cash go-live, due 2026-06-30) is **not live**. User acceptance testing in August failed **38 of 112 test cases**, including all 6 tax-calculation cases.
- Kestrel's July status report forecasts Phase 2 go-live on **2026-10-15**, 107 days late, and asks for a fee increase of **$185,000** for "additional complexity".
- ACME was late too: pricing tables were delivered 21 days late (see Change Request CR-11), and ACME's product team missed two UAT sessions in July. These delays are documented and Kestrel will rely on them.

## Cost of cover
- ACME obtained a quote from a replacement integrator, Pellucid Systems, to finish Phase 2 and run the platform: **$640,000** for completion plus **$58,000 per month**, a premium of $6,000 per month over Kestrel's fee.

## Evidence preservation
- A litigation hold was issued inside ACME on **2026-07-16** covering project email, the tracker, monitoring data and Slack channels #erp-migration and #kestrel-vendor.
- Kestrel has not confirmed that it has preserved its own logs. Its monitoring retention is 90 days, so **April data may be lost after mid-July** unless preserved.
