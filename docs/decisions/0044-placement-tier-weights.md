# 0044: Tier weights for placement: Tier 1 = 3, Tier 2 = 1, Tier 3 = 0

- Date: 2026-11-28
- Who: omar + omar-claude
- Status: accepted (placeholder values)
- Supersedes: —
- Affects: PROJECT_PLAN §9.6; Module A; related to CONTRACTS open point 11

## Context
The MCLP in plan §9.6 maximises "tier-weighted coverage" without giving the weights. Plan §9.4 says Tier 3 is "covered by regional nodes only".

## Decision
- A ring point of a Tier 1 site weighs 3 × its direction weight; a ring point of a Tier 2 site, 1 ×.
- Tier 3 sites carry no weight. `out/nodes_report.md` still counts how many of them the plan's nodes hear incidentally (first run: 24 of 87).
- This is not the answer to CONTRACTS open point 11 (`tier_weight` in Module E's risk score). Module E may reuse it.

## Alternatives considered
- The site's `score` (0–100): would also rank sites within a tier, but the plan would move whenever the score moves, and the score fails the back-test today (plan §9.7).
- `p_tier1`: rewards robustly important sites, but gives Tier 2 sites almost nothing.

## Consequences
- Tier 1 rings are 5 km, so there's more circumference to cover. With 18 nodes, 32.2 % of Tier 1 ring points are covered, against 47.5 % of Tier 2 ring points. A higher Tier 1 weight would shift nodes toward Tier 1.
