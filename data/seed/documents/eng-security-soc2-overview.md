---
title: "Security and SOC 2 Overview"
department: Engineering
doc_type: Product Documentation
sensitivity: company
source: Confluence export
author: Kenji Watanabe
date: 2026-05-12
---
# Security and SOC 2 Overview

> **Synthetic data.** BetterCallAI, Clause & Effect and every person, customer and figure below are fictional, generated for demonstration only.

Use this overview when customers or partners ask about security. Share the full SOC 2 report only under NDA.

## Certifications
- **SOC 2 Type II** — covering security, availability and confidentiality; latest report period ended March 31, 2026 with no exceptions.
- Annual third-party penetration test (most recent: April 2026; all high findings remediated within 30 days).

## Data protection
- Encryption in transit with TLS 1.2 or higher; at rest with AES-256.
- Customer documents encrypted with per-tenant keys managed in a cloud KMS.
- Production access requires SSO, hardware-key MFA and just-in-time approval; all access is logged.

## Application security
- Static and dependency scanning on every pull request.
- Secrets stored in a managed secrets vault; never in source control.
- Bug bounty program with a private researcher pool.

## AI security
- Internal AI tools (Clause & Effect) enforce document permissions on the server and treat retrieved content as untrusted to reduce prompt-injection risk.
- No customer data is used to train third-party models.

## Business continuity
Recovery point objective 15 minutes, recovery time objective 4 hours; disaster-recovery exercise performed twice a year.
