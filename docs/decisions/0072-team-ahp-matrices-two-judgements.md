# 0072: The team AHP has four files but two judgements

- Date: 2026-11-28
- Who: omar + omar-claude
- Status: accepted
- Supersedes: the placeholder weights of plan §9.4 (decision [0020](0020-team-ahp-no-mentor.md)'s method is kept)
- Affects: `module_a/ahp/`, `module_a/out/sites.geojson`, `module_a/out/report.md`, `module_a/out/map.html`, plan §9.4 and §9.7; Modules A, D, E

## Context
Decision 0020 has each of the four team members fill in a 4×4 AHP matrix for C1–C4 on their own, combined by the element-wise geometric mean. On 2026-11-28:
- Omar answered the six comparisons himself (`omar.csv`, CR 0.044).
- `ciobo.csv` was filled in by Ciobo's agent, not by Ciobo answering the questions. It doesn't reproduce the placeholder weights either: it gives 0.424 / 0.227 / 0.122 / 0.227, against 0.333 / 0.267 / 0.200 / 0.200.
- Voicu and Flavius agreed that Omar completes theirs: Voicu's with Omar's answers, Flavius's with Ciobo's.

## Decision
- `voicu.csv` is a copy of `omar.csv`, and `flavius.csv` is a copy of `ciobo.csv`, made with their approval.
- The build combines the four files as before. Because the geometric mean of two copies of A and two copies of B equals that of A and B, the weights are exactly those of Omar's and Ciobo's matrices combined: **C1 0.344 · C2 0.240 · C3 0.255 · C4 0.161**, CR 0.013.
- These weights replace the placeholder weights.

## Alternatives considered
- Wait for four independent matrices: it would have left the placeholder in the pitch build. The team chose to close the step now.
- Use `omar.csv` alone (C3 economic value 0.452): about 35 sites would change tier and Sulina would rise from #18 to #9. The team mix pulls this back toward the middle.

## Consequences
- **The report says "4 team matrices", but there are two judgements, and one of them was written by an agent.** The CR of 0.013 is low partly because of the copies, so it is not evidence that four people agree. Anyone presenting the weights should say "two judgements" rather than "four".
- Against the placeholder, Tier 1 is unchanged (the same 47 sites). 7 sites move between Tier 2 and Tier 3:
  - up to Tier 2: a bridge near Venus, two Constanța hospitals (Pneumologie TBC, Psihiatrie Palazu Mare), Sarichioi wind farm;
  - down to Tier 3: the port near Lunca, the Port III 110 kV substation, the substation near Valea Nucarilor.
- Judge 2 now runs in full: 83 % of Tier 1 sites have `p_tier1` > 0.9 (bar 80 %, was 85 % with the placeholder), and the team CR passes.
- The land node plan (`nodes_plan.geojson`) was rerun on the new tiers: still 199 nodes and 23 of 24 focus sites pass (Sulina still fails). Some nodes' `covered_sites` lists change with the tier moves. The loud-coast and Gerbera figures move by 0.1 point (88.6 %, 86.3 %, 23.3 %). The sea plan uses Tier 1 and the critical sites only, so it is not rerun.
- If any teammate later fills in their own matrix, replacing the copy changes the weights; rebuild and rerun the placements.
