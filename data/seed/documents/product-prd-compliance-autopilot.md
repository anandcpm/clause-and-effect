---
title: "PRD: Compliance Autopilot"
department: Product Management
doc_type: Product Requirements
sensitivity: department
source: Confluence export
author: Tom Lindqvist
date: 2026-05-05
products: [Compliance Autopilot]
---
# PRD: Compliance Autopilot

> **Synthetic data.** BetterCallAI, Clause & Effect and every person, customer and figure below are fictional, generated for demonstration only.

**Owner:** Tom Lindqvist (Senior PM) · **Status:** Beta, General Availability planned for Q1 2027

## Problem
Small and mid-sized companies with entities in several states miss annual reports and franchise tax filings, leading to penalties and administrative dissolution. Support data shows 18% of formation customers miss at least one filing within three years.

## Goals
1. Zero missed filings for enrolled entities.
2. Reduce compliance-related support tickets by 30%.
3. Reach $12M ARR from Autopilot within 24 months of GA.

## Requirements
- **R1 Deadline engine:** calculate annual report, franchise tax and registered agent renewal dates for all 50 states plus DC.
- **R2 Reminders:** notify at 60, 30 and 7 days via email, in-app and SMS.
- **R3 Auto-file:** with one-time customer consent, file reports automatically through the State Filing Gateway.
- **R4 Multi-entity dashboard:** status of every entity with red/amber/green indicators.
- **R5 Partner API:** expose deadlines and filing status to partners.
- **R6 Audit trail:** every filing stores submitted data, state receipt and timestamps.

## Pricing
$199 per entity per year; included in the Premium formation package for year one.

## Non-goals
Tax advice, payroll registrations and local business licences (considered for 2028).

## Success metrics
On-time filing rate, ticket deflection, attach rate on new formations (target 25%).

## Dependencies
State Filing Gateway reliability improvements following the August 2026 outage.
