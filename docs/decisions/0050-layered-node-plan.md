# 0050: A layered node plan: detection, detection fill on Tier 1, triangulation of the critical sites

- Date: 2026-11-28
- Who: omar + omar-claude
- Status: accepted; what layers 2 and 3 cover is superseded by 0053
- Supersedes: 0046 (only the rule that the file stops at the knee)
- Affects: PROJECT_PLAN §9.6, §9.9; CONTRACTS `nodes_plan.geojson` (new `role`, node count), open point 7; Modules A, B, C, D

## Context
The 18-node plan of decision 0046 hears 43.2 % of the tier-weighted ring weight, but only 1.1 % is heard by 3 nodes. Module D needs positions, and a position from TDOA needs 3 nodes (plan §10.6). Omar asked for the risky zones to be covered completely and the important ones triangulated.

What that costs was measured first (2 km horizon, line of sight, starting from the 18):

| Covered | Heard by 1 node | Heard by 3 nodes |
|---|---|---|
| Tier 1 rings, threat side | 61 nodes | 166 |
| Tier 1 rings, all round | 120 | 329 |
| Tier 1 + 2, threat side | 93 | 275 |
| Tier 1 + 2, all round | 182 | 498 |

Some ring points can't be heard from land at all: 245 of 1,368 Tier 1 points and 151 of 1,872 Tier 2 points are more than 2 km from any candidate.

## Decision
The file holds three layers, in this order, so any prefix is still a plan:
1. **Detection** (`role: detect`), AC-01 to AC-18: the greedy MCLP of decision 0046, stopped at its knee.
2. **Detection fill** (`role: detect`), AC-19 to AC-61: greedy set cover until every Tier 1 ring point on the threat side that any land candidate hears is heard at least once. A point is on the threat side when its direction weight (decision 0043) is at least 0.5 (`THREAT_SIDE`). The greedy counts points instead of weighing them, because the aim here is the fewest nodes.
3. **Triangulation** (`role: locate`), AC-62 to AC-79, around five critical sites, on their threat side:
   - The sites are the Tier 1 sites with the named overrides of decision 0022: Cernavodă (S-082), the refinery, Portul Constanța (S-085) and the two Oil Terminal depots (S-029, S-031).
   - The refinery is chosen by category, as Rompetrol Rafinare (S-089). build.py's "Petromidia" override matches no OSM name, so the C4 and C7 overrides of decision 0022 don't reach it (to fix in build.py).
   - A point counts as located when at least 3 nodes hear it (`LOCATE_K`) and, seen from the point, they span at least 60° of bearing (`LOCATE_SPAN_DEG`). Three nodes almost in a line give a poor TDOA fix.
   - The greedy adds the node that most reduces the shortfall, until no candidate helps.

"Completely" means every point that can be heard from land. Points out at sea stay uncovered and the report counts them.

## Alternatives considered
- Triangulating all Tier 1 rings on their threat side: 166 nodes, unreadable on a map and not affordable at this stage.
- 2-coverage with bearings crossing: cheaper, but it needs a microphone array (DOA) on every node, which Module B hasn't committed to.
- Weighting layer 2 by tier and direction: it took 46 nodes instead of 43 for the same goal.

## Consequences
First run:
- **79 nodes.** Tier-weighted coverage 43.2 % → 62.5 % (61 nodes) → 63.2 % (79 nodes).
- 404 of the 514 Tier 1 threat-side points are heard; the other 110 are at sea.
- Critical sites: 47 of the 48 points that 3 candidates reach are located, which is 70.1 % of their 67 threat-side points. Portul Constanța is the weakest, with 7 of its 13 threat-side points reachable.
- Weight heard by at least 1 / 2 / 3 nodes: 63.2 % / 37.6 % / 22.6 %.
- Layers 2 and 3 aren't greedy on the tier weight, so their points sit below the greedy curve in `coverage_curve.png`.
- **79 nodes need a `node_id` of at least 7 bits. The frame has 4** (CONTRACTS open point 7). That contract is Ciobo's: flagged, not changed. Until it changes, only AC-01 to AC-16 can be addressed.
