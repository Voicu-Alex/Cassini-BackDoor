# 0063: A second replay: one drone in from the sea at Portul Constanța

- Date: 2026-11-28
- Who: voicu + voicu-claude
- Status: accepted by Module D; part of the proposed `replay.json` interface (CONTRACTS open point 16)
- Supersedes: —
- Affects: CONTRACTS hop 10 (`meta.scenario`, `replay_sea.json`); `tracker/dtrack/replay.py`; Modules D, E

## Context
The pitch opens with Neptun Deep and the drone that exploded in the port of Constanța, so the jury will ask what happens when a drone comes from the sea. The only recording (decision 0055) is over land at Tulcea. The simulator's attacker enters from the north only. Module A's red team reports sea-side attacks apart and does not count them (`module_a/out/nodes_report.md`), because nodes stand on land only.

## Decision
- `python -m dtrack.replay --scenario sea` writes `tracker/out/replay/replay_sea.json`: one armed Shahed-class drone, 150 m above the sea, from 20 km east of the site named "Portul Constanța" (looked up by name, since `site_id`s change), with the same zig-zag and dive as the border scenario.
- Same nodes (`nodes_plan.geojson`), same sensor model, same tracker. No decoy and no jammed nodes, so that nothing scripted shortens or lengthens the warning.
- The file has the format of `replay.json`; `meta.scenario` tells the two apart. The dashboard offers both.

## Alternatives considered
- A sea drone (USV): out of scope (decision 0003); nothing in the system can hear one.
- Portul Constanța Sud – Agigea, the weakest sea side in Module A's report (47.0 %): Portul Constanța is the site the pitch names. `--site` selects any other.

## Consequences
- In this file (seed 7) the first `track` message comes 27 s before the drone reaches the site; seeds 1 to 4 give 24, 20, 17 and 17 s. That is far below the 60 s Module A asks for on the land side. It is what the plan gives today for an approach over water, and it is the number to say on stage.
- The file was written with the tracker as it was in the working tree on 2026-11-28 at about 20:00, which had uncommitted changes from the tracker session. Regenerate it after those are pushed.
- The drone flies at the centroid of the port polygon; a different aim point inside the port changes the warning by a few seconds.
