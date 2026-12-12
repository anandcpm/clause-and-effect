---
title: "ACME v. Kestrel: legal memorandum on claims, risks and next steps"
department: Legal
doc_type: Legal Memorandum
sensitivity: privileged
client: ACME
source: BetterCallAI Counsel matter workspace
author: Sal Goodman
date: 2026-09-03
customers: [ACME]
---
# Memorandum: ACME v. Kestrel Integration Services

> **Synthetic data.** All companies, people and figures are fictional. **Privileged and confidential: attorney-client communication and work product, matter BCA-ACME-2026-014.**

**To:** Dana Whitcombe, General Counsel, ACME
**From:** Sal Goodman, BetterCallAI Attorney Network
**Re:** Breach of the Master Services Agreement by Kestrel: claims, exposure and recommended next steps

## Summary
ACME has a **strong claim for material breach** by Kestrel: four months of availability below 99.0% (the Section 6.5 trigger is three) and a missed Phase 2 go-live, neither cured within the 30-day period that ended 2026-08-14. ACME's main weaknesses are its **over-broad withholding of invoice KIS-2207** and its own documented delays. Recommended course: pay the undisputed part of the invoice now, use the executive negotiation to seek a negotiated exit or a price reduction, and prepare to terminate for cause and arbitrate if that fails.

## ACME's claims
1. **Material breach of the service levels** (Section 6.5): established by Kestrel's own reports.
2. **Failure to deliver Milestone 2** by 2026-06-30. CR-11 moved only the data-mapping sign-off, not the go-live date.
3. **Service credits** of $28,600 for April to July.
4. **Damages**, estimated at **$1.1 million to $1.6 million**:
   - cover costs: Pellucid completion fee of $640,000 less the unpaid Milestone 2 and 3 fees, plus the monthly premium;
   - manual clean-up after outages: about $41,000;
   - fees paid for Phase 2 work that must be redone: about $260,000.
   The Section 14 cap is about **$1.38 million**; cover costs count as direct damages under Section 14.4. Damages above the cap are recoverable only if ACME proves gross negligence, which the evidence does not yet support.

## Kestrel's likely defences and our view
- **ACME caused the delay.** ACME's pricing tables were 21 days late (CR-11) and it missed two UAT sessions. This may reduce damages for the Phase 2 delay but does not explain 107 days of delay or the outages, which Kestrel's own reports attribute to its message-queue capacity.
- **Waiver.** ACME accepted Phase 1 late without reserving its rights. Risk: low to moderate; the MSA has a standard no-waiver clause (Section 19.3).
- **ACME breached first by withholding payment.** This is ACME's most significant risk. The dispute notice for KIS-2207 was sent after the 15-day window and covered the undisputed $52,000 managed-service fee.

## Key risks
1. **Suspension on 2026-09-04.** If Kestrel suspends, ACME's order-to-cash flow stops. Paying the undisputed $52,000 removes Kestrel's right to suspend under Section 4.6.
2. **Late invoice dispute.** An arbitrator could find ACME in breach of Section 4.4 for the Milestone 2 portion. Exposure: interest at 1% per month on $260,000.
3. **Termination timing.** Terminating during the executive negotiation (until 2026-09-26) could be argued to breach Section 17. Terminate after it ends, or by agreement.
4. **Data and transition.** ACME depends on Kestrel's 90 days of transition assistance. Termination must be planned with Pellucid ready to take over.
5. **Evidence.** Kestrel's 90-day log retention may already have deleted April data. Send a preservation demand now.

## Recommended next steps
1. **By 2026-09-04:** pay the undisputed $52,000 July managed-service fee under protest, keep disputing the $260,000 Milestone 2 payment, and set off the $28,600 in credits.
2. **Now:** send Kestrel a formal evidence-preservation demand covering monitoring data, incident tickets and queue-capacity records.
3. **2026-09-10 meeting:** propose a negotiated exit (mutual termination, credits applied, 90 days of transition, release of the Milestone 2 payment) or, as a fallback, a firm Phase 2 date with liquidated damages.
4. **In parallel:** sign a contingent statement of work with Pellucid Systems so the transition can start within 2 weeks of termination.
5. **If no agreement by 2026-09-26:** give notice of termination for cause under Section 12 and file for AAA arbitration in Austin, claiming damages up to the cap plus the credits.
