# 0019: The site score is threat × consequence, not a weighted sum

- Date: 2026-11-28
- Who: omar + omar-claude
- Status: accepted
- Supersedes: —
- Affects: PROJECT_PLAN §9.4; CONTRACTS `sites.geojson` (meaning of `score` and `C5`); Modules A, D, E

## Context
Plan §9.4 scored a site as `100 × Σ wᵢ·Cᵢ`. In a sum, a populous place with no assets still scores high on C1 alone. Omar's point: nobody spends a drone on a village with no resources, except to cause panic. Threat and consequence have to be present together.

## Decision
`S = 100 × [ (1 − w7) · T · Cons · Need + w7 · C7 ]`, with w7 = 0.1.
- T (stored in `C5`) is the threat surface (decision 0023).
- Cons is the AHP-weighted mean of C1 population, C2 hazard, C3 economic value and C4 cascade (decision 0020).
- Need = 1 − 0.5 · C6 (existing protection).
- C7, the symbolic value, is added on its own so that a target chosen for panic never scores 0.
- Override: nuclear stays Tier 1, and so does any site with C2 ≥ 0.9 and C1 ≥ 0.7 (plan §9.4).

## Alternatives considered
- Additive score (plan §9.4): rejected for the reason above. It is still computed in the back-test as a baseline.
- A fully multiplicative score with no C7 term: rejected, because a symbolic target would then score 0.

## Consequences
- Weak evidence in T now moves the ranking much more than before. The first run is dominated by the Tulcea–Isaccea area, where most geocoded incidents sit (module_a/out/report.md, judge 3).
- The back-test (judge 1) fails on the first run: AUC 0.655 for the new score, against 0.726 for distance to the border alone. It beats the additive score (0.528). See decision 0023 for why, and plan §9.7.
