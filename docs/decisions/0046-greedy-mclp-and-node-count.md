# 0046: Greedy MCLP for detection coverage; the node file stops at the knee of the curve

- Date: 2026-11-28
- Who: omar + omar-claude
- Status: accepted; the rule that the file stops at the knee is superseded by 0050
- Supersedes: —
- Affects: PROJECT_PLAN §9.6; CONTRACTS `nodes_plan.geojson` (`node_id`, `covered_sites`); Modules A, B, C, D

## Context
Plan §9.6 asks for a maximal coverage location problem, solved greedily (at least 63 % of the optimum for submodular coverage), and a coverage curve. It doesn't say how many nodes the file should hold, or whether "covered" means heard by one node or located. Locating a source needs a TDOA position, so 3 or more nodes hearing it (plan §10.6), or bearings from 2.

## Decision
- **Coverage means detection:** a ring point is covered when at least one node is within 2 km and has line of sight to it. `out/nodes_report.md` also reports the weight heard by at least 2 and by at least 3 nodes.
- **Greedy:** each step adds the candidate that covers the most uncovered weight, until no candidate adds anything. That sweep is the curve.
- **The file stops at the knee:** the smallest N such that node N + 1 would add less than 1 % of the total weight (`KNEE`). First run: **N = 18, 43.2 %** tier-weighted coverage.
- **`node_id` follows the greedy order:** `AC-01` is the most valuable node, so any prefix is the best greedy plan of that size (for example the first 16, or the first 3 for the demo).
- A site goes in a node's `covered_sites` when that node covers at least one of the site's ring points.

## Alternatives considered
- 3-coverage as the objective: localisation-grade, but about three times as many nodes. Kept as a reported number instead.
- 90 % of the best achievable coverage: the curve has a long tail, so that means about 100 nodes, and there's no budget saying that's affordable.
- A budget (N × €500): there's no budget figure yet.

## Consequences
- With 18 nodes, 9.0 % of the weight is heard by 2 or more nodes and 1.1 % by 3 or more. Module D gets detections and rarely positions (see CONTRACTS open point 2 and WEAKNESSES W2, W3).
- The knee is at 18, past the 16 nodes the frame's 4-bit `node_id` can address (CONTRACTS open point 7). The first 16 nodes reach 40.9 %. That contract is Ciobo's: flagged, not changed.
- At N = 18, one more node still adds close to 1 % of the weight. The full curve is in `out/coverage_curve.png` for the business model.
