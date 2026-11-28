# 0073: The replays use the sea nodes, and the sea replay becomes a seven-minute wave

- Date: 2026-11-28
- Who: voicu + voicu-claude
- Status: accepted by Module D; part of the proposed `replay.json` interface (CONTRACTS open point 16); reads the proposed `sea_nodes.geojson` (open point 19)
- Supersedes: the flight of [0063](0063-sea-approach-replay.md) (one drone, no decoy). 0063's file format and `--scenario` flag stay
- Affects: CONTRACTS hop 10 (`meta.scenario`, `meta.node_source`, `meta.sea_range_factor`, `nodes[].mount`); `tracker/dtrack/replay.py`, `tracker/dtrack/sim/world.py`, `tracker/dtrack/sim/sensing.py`; `tracker/out/replay/`; Modules A, D, E

## Context
Omar placed 216 sea nodes (decisions 0069, 0070). Voicu asked for them on the dashboard and in the sea test, and for a sea test that does not end within seconds: 0063's recording had about 45 s of anything to see.

## Decision
- **Nodes:** both replays now hold the 199 land nodes followed by the 215 sea nodes that have a microphone in the air (the subsea hydrophone is left out). Sea nodes come last, so the land nodes keep their order.
- **How far a sea node hears:** `Node.range_factor` (new, default 1.0) scales the sensor's nominal range in the "assumed" profile. A sea node gets its own `acoustic_horizon_m` over the land plan's: 1,010 / 2,320 = 0.435. The "module_c" profile ignores the factor.
- **The sea flights:** a wave, each drone from 30 km out, 150 m above the water:
  - an armed Shahed-class drone at Portul Constanța on bearing 80°,
  - a second armed one at Portul Midia on bearing 65°, two minutes later,
  - a decoy on bearing 135° that heads for Portul Constanța Sud - Agigea and turns south 4 km off it.
  - Sites are looked up by name. The routes stay kilometres apart, so this recording does not ask the tracker to tell crossing drones apart (a first draft with a decoy crossing the armed drone's path made one track of the two).
- The recording ends 10 s after the last armed drone reaches its site.

## Results (seed 7, synthetic)
| Drone | First `track` before impact | Heard without a 30 s gap before impact |
|---|---|---|
| Constanța (bearing 80°) | 279 s (anchorage buoys SN-59, SN-83, SN-87) | 65 s |
| Midia (bearing 65°) | 89 s | 89 s |
| Decoy off Agigea | never tracked | — |

The same single drone at Portul Constanța from five bearings, with and without the sea nodes (seconds of track heard without a 30 s gap before impact):

| Bearing | 60° | 80° | 100° | 120° | 140° |
|---|---|---|---|---|---|
| Land and sea nodes | 30 | 78 | 16 | 23 | 76 |
| Land nodes only | 30 | 23 | 19 | 23 | 44 |

- The sea nodes lift two of the five bearings above 60 s and leave three under 30 s. Bearing 80° was chosen for the recording because it is one where they help. Say so when the number is shown.
- **Why three bearings gain nothing:** with a 1,010 m reach on a 1 km grid, a drone at 150 m is often heard by one buoy at a time. Module A's plan counts a buoy that hears four frames as able to confirm (0069). The tracker publishes a track only when two nodes have each heard the drone three times and their directions cross (0071). One buoy after another gives a string of one-node tracks that never confirm. The decoy is heard by three nodes in turn and is never tracked, for the same reason.
- The border recording changed too (new land plan after 0072, sea nodes present): the armed drone's first `track` message is now 99 s before impact.

## Alternatives considered
- Sea nodes in the sea replay only: the dashboard draws the nodes of the recording, so the buoys would vanish when the border scenario is chosen.
- One range for all nodes: the buoys would hear 2.3 times too far and the recording would promise a warning the plan does not give.
- Letting the tracker confirm on one node: it would bring back the false alarms 0071 removed.

## Consequences
- Open, for Omar and Voicu: either the sea plan asks for two buoys hearing at the same time (denser belt, or a rule in `place_sea.py` that matches the tracker's), or the tracker learns to join one-node tracks that follow each other along a course. Until then the sea side is weaker than `sea_report.md` says.
- `sea_nodes.geojson` is still a proposal (open point 19). If Ciobo or Flavius turn the buoy down, regenerate both files with `--sea-nodes none`.
- The dashboard treats a track that no node has heard for 30 s as stale and raises no alert on it; the Constanța track coasts for about 150 s between the anchorage buoys and the shore.
