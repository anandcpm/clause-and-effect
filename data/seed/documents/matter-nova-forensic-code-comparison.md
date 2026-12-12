---
title: "Nova Software v. Quillon: forensic source-code comparison (expert summary)"
department: Legal
doc_type: Evidence
sensitivity: privileged
client: Nova Software
source: BetterCallAI Counsel matter workspace
author: Isabel Moreno
date: 2026-07-08
customers: [Nova Software]
---
# Forensic source-code comparison: Pathfinder SDK and Quillon "Atlas Insights"

> **Synthetic data.** All companies, people and figures are fictional. **Privileged and confidential: attorney work product prepared at the direction of counsel, matter BCA-NOVA-2026-021.**

Summary of the preliminary report by the consulting expert, Dr. Lena Abernathy of Corrigan Forensics, retained by counsel on 2026-06-02.

## What was compared
- **Nova:** Pathfinder SDK version 3.2 source code (212 modules) and the Reference Source modules shared with Quillon under the 2024 licence.
- **Quillon:** the **"Atlas Insights" route-optimization engine**, launched publicly on **2026-03-17**. The expert examined the JavaScript and WebAssembly shipped to customers' browsers and the Python package Quillon publishes for on-premises customers. Quillon's full source code was **not** available.

## Findings
1. **41 of 212 Pathfinder modules** have one or more counterparts in Atlas Insights with **structural similarity above 80%** (control flow, function decomposition and data structures, after normalising names).
2. **18 of those 41 modules** derive from the open-source **geokit-core** (Apache 2.0) library that both products use. Similarity there is expected and is **not evidence of copying**.
3. The remaining **23 modules** are Nova's proprietary code, including **all 9 modules of the Reference Source** shared with Quillon.
4. **Fingerprints:**
   - Atlas Insights contains a function named `calcualte_route_weight`, with the **same misspelling** as Nova's original function and the same unusual argument order.
   - Two Atlas files contain a leftover comment, `// TODO(nova-perf): revisit heap size after v3.1`, that matches a comment in Nova's code.
   - A routing table in Atlas uses Nova's **internal test constants** (for example a weight of 0.6180339), which have no technical reason to appear in an independent design.
5. **Timing:** metadata in the Atlas Python package shows build dates from **2026-02-09** onward, **after the licence ended** on 2025-12-31.

## Access evidence
- Nova's Reference Source portal logs show **Quillon engineer Devon Pryce** downloaded the full Reference Source archive **on 2025-12-19**, 12 days before the licence ended, the only bulk download during the term.
- Devon Pryce had previously been a **Nova engineer until 2023-08**, working on the routing-weights module.
- Quillon's certificate of deletion (Section 9.4) was **never delivered**; it was due 2026-01-30.

## Limits of the analysis
- Comparison is based on shipped code, not Quillon's repositories. A court-ordered inspection or a licence audit would allow a full comparison.
- Quillon may argue that the similarities come from common algorithms in route optimisation. The expert's view is that the fingerprints above are **very unlikely to arise independently**.
