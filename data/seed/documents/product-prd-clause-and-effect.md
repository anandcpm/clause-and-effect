---
title: "PRD: Clause & Effect Internal AI Assistant"
department: Product Management
doc_type: Product Requirements
sensitivity: company
source: Confluence export
author: Aisha Patel
date: 2026-07-01
products: [Clause & Effect]
---
# PRD: Clause & Effect Internal AI Assistant

> **Synthetic data.** BetterCallAI, Clause & Effect and every person, customer and figure below are fictional, generated for demonstration only.

**Owner:** Aisha Patel (VP Product) · **Tagline:** Every clause counts.

## Problem
Employees spend an estimated 5 hours a week searching across Confluence, Google Drive, Salesforce and Slack. New sales reps take 4 months to ramp, partly because battlecards and stories are hard to find.

## Goals
- Answer internal questions with grounded, cited responses.
- Respect existing document permissions: an employee must never see an answer built from documents they cannot open.
- Cut new-hire ramp time by 25%.

## Requirements
1. Conversational assistant with streaming answers and source citations.
2. Enterprise search across connected sources with department and type filters.
3. Retrieval-augmented generation (RAG); the assistant must say when it lacks evidence.
4. Permission-aware retrieval enforced on the server, before the LLM sees any content.
5. Treat document content as untrusted to mitigate prompt injection.
6. Observability: latency, token usage, cost and user feedback.

## Phases
Phase 1 MVP (assistant + citations), Phase 2 search and permissions, Phase 3 playground and evaluations, Phase 4 connectors, MCP tools and agents.

## Risks
Hallucinated answers, stale documents, permission leakage, and cost growth. Mitigations: grounding rules, evaluation suite, backend access control and cost dashboards.
