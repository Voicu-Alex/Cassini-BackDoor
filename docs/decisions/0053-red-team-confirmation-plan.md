# 0053: The plan is judged by a red team, and confirmation needs 2 nodes

- Date: 2026-11-28
- Who: omar + omar-claude
- Status: accepted (placeholder values)
- Supersedes: 0050 (only what layers 2 and 3 cover); 0046's 1-node coverage as the measure of success
- Affects: PROJECT_PLAN §9.6, §9.9; CONTRACTS `nodes_plan.geojson` (node count, `role`), open point 7; WEAKNESSES W1, W2; Modules A, B, D, E

## Context
Omar asked for the coverage to leave as few vulnerabilities as possible, using what the repo says about our sensors. Three facts from the repo changed the target:
- A single node sends 28.4 false drone frames per hour on real non-drone audio, and Module C's README concludes that only "Module E's rule of two confirming nodes" can bring that down (plan §13.1). **A point heard by one node never raises a confirmed alert.**
- Gate 3 needs about 4 frames (5 s) of an event's history (decision 0034).
- "% of the ring covered" is the planner grading its own model. What operators need is warning time against the attacker's best route.

## Decision
- **Focus sites:** the five critical sites of decision 0050, plus every Tier 1 site within 30 km of the Danube border (`BORDER_KM`). First run on main's 229-site file: 24 sites.
- **Layers** (decision 0050's structure, new contents):
  1. Greedy detection to the knee (`detect`).
  2. Set cover until every Tier 1 threat-side ring point, and every ring point **all the way round** each focus site, is heard by **2** nodes, wherever land can reach it (`CONFIRM_K`, `detect`). All round, because an attacker picks the gap.
  3. Triangulation (`locate`): 3 nodes spanning at least 60° on the focus sites' threat side.
- **Red team, the judge** (`redteam()` in `place_nodes.py`), run on every build:
  - Straight attacks on each focus site from every 10°, starting 15 km out at 47 m/s, at 50, 500 and 1,000 m, 5 random draws each.
  - Each second, each node sends a frame with the measured probability (decision 0052).
  - **Confirmed** = 2 nodes have each sent 4 frames. Warning = flight time left to the site.
  - **Pass** = at least 95 % of land-side attacks on every focus site are confirmed ≥ 60 s before impact (`WARN_S`), and at least 90 % with any single node near the site removed (N-1).
- **Sea-side attacks are reported apart:** those where the point 3 km out toward the attacker is at sea. Land nodes can only hear them from the shore, so they don't pass or fail a site.
- **Design sweep:** the planning level goes from sparse to dense, and the first level that passes is kept.

## Alternatives considered
- 1-node coverage (decision 0046): it can't raise a confirmed alert.
- 3-node coverage everywhere: N-1 robust everywhere, but about 1.5 times the nodes. Kept as layer 3 for the focus sites only.
- Choosing the plan by coverage %: the first sweep showed more nodes buying nothing, because the sites that failed were failing at sea.
- An outer tripwire 10–15 km out in each site's threat sector: more warning per node. Not built yet; it's the next step.

## Consequences
First run on main's 229-site `sites.geojson` (all synthetic):

| Plan | Attacks on the 24 focus sites confirmed ≥ 60 s before impact |
|---|---|
| Previous method, rebuilt (81 nodes: 2 km disc, 1 node counts) | 80.7 % |
| **This plan, 199 nodes**, Shahed-class | **97.5 %**; land side 100 % on 23 of 24 sites |
| This plan, Shahed-class, coast 10 dB louder | 88.7 % |
| This plan, Gerbera-class decoy | 86.4 % |
| This plan, Gerbera-class decoy, coast 10 dB louder | **23.2 %** |

- **23 of 24 focus sites pass.** No planning level passes all 24: denser plans (219, 246, 435 nodes) leave the worst site at 78.9-82.2 %, so the sparsest plan within 2 points of the best is kept (199 nodes).
- **Sulina port (S-110) fails:** 82.4 % of land-side attacks confirmed ≥ 60 s before impact, 0 s from its worst direction, N-1 77.8 %. It sits in the Danube Delta, where the DEM reads 0 m, so the sea filter of decision 0045 and the 1 km coast gap remove every candidate around it. Fixing it needs candidates placed by hand on Sulina's town and jetties.
- **Sea side:** coastal sites can only be heard from the shore. Closing that needs nodes off the shore (piers, the breakwater, the Petromidia offshore mooring), which decision 0045 ruled out. That has to be revisited.
- An earlier run on the 177-site file gave 200 nodes, 22 of 22 focus sites passing and 99.4 %; the new file adds Sulina, Midia and Mangalia (decision 0038).
- **Decoys on a loud coast are mostly missed**, and small multirotors are out of reach of perimeter nodes (decision 0052).
- The warning assumes the alert leaves at once over a terrestrial link. Over Kinéis alone, the next satellite pass is 5–15 minutes away (WEAKNESSES W1), which is longer than any of these warnings.
- **199 nodes need an 8-bit `node_id`; the frame has 4** (CONTRACTS open point 7, Ciobo).
- Terrain is not in the judge. At 500 m it blocks almost nothing; at 50 m the planner's line-of-sight check showed 7.6 % of pairs blocked.
