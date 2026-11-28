# 0013: Noise is rejected in five gates: two on the node, two in the cloud, one in the tracker

- Date: 2026-11-28
- Who: ciobo
- Status: accepted
- Supersedes: —
- Affects: PROJECT_PLAN §10.4; Modules B, C, D and E; CONTRACTS (23-byte frame: a node sends one only past gates 1 and 2)
- Source: PROJECT_PLAN.md at 0183c60

## Context
Microphones at a port, on the coast or on the Danube bank hear wind, waves, stationary machinery and two-stroke engines that sound like a drone: mopeds, chainsaws, lawnmowers, outboard motors. The target is fewer than one false alarm per node per day.

## Decision
| Gate | Where | Removes | How |
|---|---|---|---|
| 1 | node, before the FFT (Ciobo) | wind buffeting; mast shake and truck rumble | 70 Hz high-pass filter; accelerometer veto |
| 2 | node, after the FFT (Ciobo) | steady industrial hum; broadband gusts, rain and waves; clanks with no harmonics | subtraction of a slow background spectrum; spectral flatness; harmonic product spectrum |
| 3 | cloud (Flavius) | mopeds and chainsaws; stationary mowers | engine-speed stability; a monotonic Doppler curve together with a bearing sweep |
| 4 | cloud (Flavius, with Omar's map) | harmonics distorted by distance; road and river traffic | ISO 9613-1 absorption compensation; elevation above 5° and a mask of OSM roads and waterways |
| 5 | tracker and fusion (Voicu, Module E) | unrelated local noises; civil aircraft | airspeed of 10–65 m/s across at least two nodes; OpenSky ADS-B veto |

A node sends a frame to the satellite only if the sound passes gates 1 and 2.

## Alternatives considered
None recorded.

## Consequences
- Gate 5 is part of Module D.
- Two cases are not covered yet: a manned piston aircraft without public ADS-B that passes two nodes (WEAKNESSES W6), and a drone masked by a louder source in the same second (W8).
- §10.4 gives two spectral-flatness thresholds for gate 2: 0.35 in the diagram and 0.40 in the table.
