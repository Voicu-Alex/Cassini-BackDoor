# 0062: Module A's node plan is also judged with the tracker (`dtrack.redteam`)

- Date: 2026-11-28
- Who: voicu + voicu-claude
- Status: accepted (method); only a first, small run exists
- Supersedes: —
- Affects: PROJECT_PLAN §12.5, §12.7; CONTRACTS entry points; Modules A, D

## Context
Module A judges `nodes_plan.geojson` with a red team (decision 0053): an attack is "confirmed" when two nodes have each sent four frames. That is a stand-in for the tracker. The tracker now exists, with its own confirmation rule (decision 0059) and a sensor model measured on Module C (decision 0061), and the simulator's node layouts were made up.

## Decision
- `dtrack.sim.world.plan_world()` loads Module A's sites and its node plan. The ground is flat, as in Module A's red team: every node at the same height.
- `python -m dtrack.redteam` flies Module A's attacks (straight at a site from every 10°, starting 15 km out at 47 m/s, 50, 500 and 1,000 m above the ground) at the focus sites listed in `module_a/out/nodes_report.md`, past the simulated nodes of the plan and through the tracker. It reports:
  - whether a `track` message within 2 km of the drone was published at least 60 s before the impact, and the warning time;
  - Module A's rule (2 nodes, 4 frames each) counted on the same detections;
  - 60 s before the impact: whether the message names the attacked site, and the position error.
- A detection reaches the tracker 1.25 s after the start of its window, as in `module_c/demo.py`.
- The made-up worlds stay for the statistics of the tracker: they have a line of nodes across the approach, so there is something to forecast. Module A's plan has nodes around the sites only.

## Alternatives considered
- Replacing the made-up layouts everywhere: on the plan a drone is first heard a few kilometres from a site, about two minutes before it hits. The 300 s and 600 s forecasts of plan §12.5 cannot be scored there.
- Importing `module_a/place_nodes.py` and its detection curve: it needs the DEM tiles and shapely; and the point is to judge the plan with what the tracker really receives.

## Consequences
- First run, 72 attacks only (S-090 Portul Constanța and S-083 Cernavodă, every 30°, no false alarms, seeds 0 to 71):
  - tracker: 95.8 % of attacks with a track on the drone at least 60 s before impact; median warning 142 s, 10th percentile 81 s;
  - Module A's rule on the same detections: 97.2 %; median 157 s, 10th percentile 94 s. Module A's own run gives 97.5 % over 24 sites;
  - 60 s before impact: attacked site first in the list 62 %, a site within 3 km first 84 %; position error median 118 m, 90th percentile 734 m.
- The run over all 24 focus sites, with decoys and with false alarms, has not been done: one attack takes several seconds of processor time.
- The tracker confirms about 15 s later than the two-nodes rule, so Module A's warning times are that much too long for an alert that waits for a track.
