# 0052: Node reach comes from a detection curve measured with Module C's node DSP, not a 2 km disc

- Date: 2026-11-28
- Who: omar + omar-claude
- Status: accepted (synthetic measurement; to be replaced by a field test)
- Supersedes: 0041 (the 2 km horizon and the 500 m sensitivity case); 0042 (only the 50 m target height)
- Affects: PROJECT_PLAN §9.6; CONTRACTS `nodes_plan.geojson` (`acoustic_horizon_m`); Modules A, B, C

## Context
Decision 0041 guessed a 2 km horizon, and decision 0042 put the target 50 m above the ground. The repo already holds a better source:
- Module C's synthesiser (`module_c/synth.py`): source levels, coastal backgrounds of 35–55 dB with wind, waves and port hum, spherical spreading and ISO 9613-1 air absorption.
- The node's gate 1–2 DSP (`module_c/edge.py`, decision 0032).
- Module C's README already reported Shahed detection at 83 % around 1.7 km.

## Decision
- **Measurement:** `place_nodes.py` flies synthetic passes through Module C's synthesiser and `NodeDSP`, importing them without changing them:
  - 220 Shahed-class, 160 Gerbera-class and 120 loaded-multirotor passes, at random distances and heights.
  - It records whether the node sends a frame in each 1 s window.
  - A stress case repeats the measurement (160 Shahed, 120 Gerbera) with the background **10 dB louder**.
  - The result is cached in `module_a/raw/pd_curve.json`; the first run takes about 10 minutes.
- **Curve:**
  - P(frame) in 250 m bins of slant distance, forced never to rise with distance.
  - Held to the last measured bin and **0 beyond it**, so nothing is extrapolated.
  - Background alone sent 0 frames in 4,800 s, so no false-alarm correction is needed.
- **First measurement**, 80 % / 50 % of seconds up to:

  | Target | Normal coast | Coast 10 dB louder |
  |---|---|---|
  | Shahed-class | 1,125 m / 2,375 m | 625 m / 1,125 m |
  | Gerbera-class decoy | 125 m / 625 m | 0 m / 125 m |
  | Loaded multirotor | 0 m / 0 m (43 % within 250 m) | not measured |

- **Planning reach:** the horizontal distance, for a drone **500 m** above the ground (`H_DESIGN`), within which the node sends a frame in at least a set share of seconds. The share is the sparsest level of 50 / 60 / 70 / 80 % that passes the red team (decision 0053). First run: 50 %, which gives a **2,320 m** reach. `acoustic_horizon_m` in the node file is this value.
- Line of sight from the DEM still applies (decision 0042), from the 3 m mast to the target at 500 m.

## Alternatives considered
- A logistic fit: tried first. Its tail ran out to 15 km and more, where nothing was measured, and made every attack look confirmed at once. Dropped for the binned curve.
- Keeping the 2 km disc: it ignores that decoys and small drones are much quieter, and it can't say how often a node sends a frame.

## Consequences
- Everything rests on synthetic physics. One field test with a real engine at known distances, recorded by our microphone, would replace the curve. Ciobo's Module B is the place to run it.
- Small multirotors can't be covered by perimeter nodes at all. They need a node at the site or another sensor type.
- Decoys on a loud coast are mostly missed (decision 0053).
