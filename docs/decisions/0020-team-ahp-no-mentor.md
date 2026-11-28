# 0020: AHP weights come from the four team members; no mentor input

- Date: 2026-11-28
- Who: omar + omar-claude
- Status: accepted
- Supersedes: —
- Affects: PROJECT_PLAN §9.4, §9.7, §22 (question 5); Module A

## Context
Plan §9.4 wanted the mentor to fill in the AHP matrix, and §9.7 wanted the mentor's blind ranking of 10 sites as an outside judge. Omar confirmed on 2026-11-28 that no mentor input is coming. This closes open decision §22.5.

## Decision
- AHP is used only for C1–C4 (the consequence term, decision 0019), so the matrix is 4 × 4.
- Each team member copies `module_a/ahp/template.csv` to `module_a/ahp/<name>.csv` and fills in the upper triangle on Saaty's 1–9 scale (`1/3` is allowed).
- `build.py` combines every filled matrix with the element-wise geometric mean (aggregation of individual judgments), takes the principal eigenvector, and reports CR. CR must be below 0.10.
- **Placeholder** until at least one matrix is filled in: the §9.4 starting weights for C1–C4 (0.25, 0.20, 0.15, 0.15), renormalised to 0.333, 0.267, 0.200, 0.200.
- The mentor's blind ranking (Spearman ρ ≥ 0.7) is dropped as a judge. The time-split back-test and the red-team check replace it (plan §9.7).

## Alternatives considered
- Data-driven weights (entropy or CRITIC): no human judgment needed, but harder to defend on stage. Not chosen.
- Averaging the final weights instead of the matrices: the geometric mean of the matrices is the standard way to combine AHP judgments from a group.

## Consequences
- Judge 2's CR check stays PENDING until a matrix is filled in.
- The Monte Carlo (10,000 Dirichlet draws, concentration 50) already tests how much the tiers depend on these weights.
