# 0057: The tracker works from directions only, models the travel time of sound, and uses a particle filter

- Date: 2026-11-28
- Who: voicu + voicu-claude
- Status: accepted for Module D; the part about positions answers open point 2 only from D's side
- Supersedes: —
- Affects: PROJECT_PLAN §12.3 (steps 1 to 4), §12.7; CONTRACTS `detection`, hop 6 fallback, open point 2; Module D

## Context
- A `detection` carries a direction (`bearing_deg`, `elevation_deg`) and no position (open point 2). Plan §12.3 step 2 expects a "position from TDOA" when three or more nodes hear the sound. Nothing produces one: W2 and W3 in `WEAKNESSES.md` are open.
- One node gives a line, not a point. The drone can be near and slow or far and fast.
- Sound is slow. At 50 m/s and 2 km from the node, the drone has moved 300 m by the time it is heard. The direction of arrival is wrong by up to asin(v/c), which is 8.6° at 185 km/h, and always to the same side.
- Plan §12.3 offers an EKF with IMM (steps 2 and 3) "or a particle filter" (step 4).

## Decision
- The tracker uses the bearing and the elevation of each detection, and nothing else about position. If C later sends a solved position, it becomes a second kind of measurement; nothing else changes.
- The measurement model includes the travel time of sound. For a state now, it solves `|p − v·τ − node| = c·τ` for the delay `τ` and compares the measured direction with the direction to `p − v·τ`. `c` is `extra.c_sound_mps` when the detection has it, and 340 m/s otherwise. The air is assumed still.
- The main filter is a particle filter, 4000 particles per track. A particle is `[east, north, up, v_east, v_north, v_up, turn rate, weaving]`.
  - Two motion modes, straight and turning at a constant rate, with random switches between them. This is the IMM idea of step 3, inside the filter of step 4.
  - Each particle believes the drone either cruises (straight stretches of 1500 s on average) or weaves (20 s), and can change its mind (every 600 s on average). 30 % start as weaving.
  - A new track's particles lie along the line of sight of its first detection, between 100 m and 3500 m, with the speed of the class the acoustic ML reported (fixed-wing 45 ± 10 m/s, multirotor 17 ± 6 m/s) and any heading. When a track starts is in decision 0059.
- An extended Kalman filter with a constant-velocity model is kept as the baseline (`TrackerConfig(filter="ekf")`, `--filter ekf`). It starts from two bearings that cross. It is the "constant-velocity Kalman baseline" named as the fallback of hop 6.
- Measurement noise: `sigma = max(bearing_sigma_deg, 1°) × gnss_factor / sqrt(max(class_conf, 0.25))`, with `gnss_factor` 1.0 for `ok`, 1.5 for `degraded`, 2.0 for `suspected_jamming` and 3.0 for `suspected_spoofing`. The azimuth sigma is divided by cos(elevation), because near the zenith an azimuth means little. These four factors are placeholders: the plan says only "degraded GNSS → bigger R".

## Alternatives considered
Measured on 400 simulated flights (seeds 2000 to 2399, the made-up five-site world, the assumed sensor of `dtrack/sim/sensing.py`), with the tracker as it was on 2026-11-28 at 16:00. They were not measured again after the later changes (decisions 0059 and 0061).
- The Kalman filter alone: position error while heard 430 m RMSE against 267 m, speed error 7.5 m/s against 3.1 m/s, 47 extra track ids against 21, and its 90 % regions hold the truth 85 % to 90 % of the time against 91 % to 96 %. One ellipse cannot describe "somewhere along this line".
- Ignoring the travel time of sound: the median position error is 194 m instead of 100 m (RMSE 317 m instead of 267 m).
- An unscented Kalman filter: the same single ellipse. Not measured.
- A solved TDOA position per sound: more accurate when it exists, but it needs three nodes to hear the same sound and to agree which sound it was (W2, W3). The tracker would still need the direction-only path for one or two nodes.
- Doppler shift as a measurement of radial speed (`extra.f0_obs_hz`): needs the true engine frequency, which is what C estimates from the tracker's velocity feedback. Left out to avoid a loop between the two.

## Consequences
- About 1 ms of processor time per detection and track on one laptop core (4000 particles). A `track` message costs 15 to 50 ms more, most of it the forecast over the 229 sites (decision 0060).
- Wind is not modelled (W5): sound drifts with the air, and the tracker reads that as a small bearing error.
- A multirotor is never confirmed in the simulated layouts: it is not heard by two nodes for long enough (decision 0059 gives the confirmation rule, decision 0061 Module C's measured hearing range).
- Open point 2 stays open for C and B. D's answer: directions are enough to track; a position would help and can be added.
