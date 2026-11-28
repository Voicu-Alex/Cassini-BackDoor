# 0059: When a track starts, when it is published, when two tracks are one drone, and when a track ends

- Date: 2026-11-28
- Who: voicu + voicu-claude
- Status: accepted (the values are placeholders tuned on simulated flights)
- Supersedes: —
- Affects: PROJECT_PLAN §10.4 (gate 5), §12.3 (step 5), §12.7; CONTRACTS `track` (`confirmations`, `p_real`, `last_heard_utc`); Modules D, E

## Context
Plan §12.3 step 5 says "Global Nearest Neighbour or JPDA" and nothing about when a track begins, when it is good enough to show, or what happens to a track that falls silent. Detections carry no position (decision 0057), Module C's bearings are good to 7° to 15° and one frame in a hundred is a false alarm (decision 0061). All values below were tuned on simulated flights with seeds 0 to 191 only.

## Decision
- **Association.** Per node and per scan (detections within 0.25 s), one Hungarian assignment of detections to tracks, with the cost `d² + log det S` and the gate `d² ≤ 13.82` (chi-square, 2 degrees of freedom, 99.9 %).
  - A track cannot take a detection from a node that is out of hearing: further than 6,000 m (fixed-wing) or 1,000 m (multirotor) from where the track may be, allowing 2 sigma of its position and 65 m/s for the time since it was updated. The distances come from Module C's measured detection curve (decision 0061). With bearings good to 15°, the gate alone lets a track anywhere in a 110° sector take the detection.
  - A track silent for more than 30 s whose position is uncertain by more than 1,000 m is not matched to single detections. If the drone is heard again it starts a new track, and the two are joined by the identity rule below.
- **Start.** A track starts when one node reports two directions within 5 s that can be one source (each angle differs by no more than 3 sigma plus 0.35 rad/s in azimuth and 0.20 rad/s in elevation). One detection is not enough: 49 of Module C's 61 false events are a single frame.
- **Confirmation.** A track is published only when it is confirmed: at least 6 detections, at least 2 nodes with 3 detections each, and a probability of at least 0.90 that its speed is between 10 and 65 m/s. This is the plan's gate 5 ("speed between nodes"). A track whose probability of a flyable speed stays at or below 0.10 for 5 scans is dropped.
- **Identity.**
  - Two tracks that one node reports in the same frame, twice, are two drones and are never joined.
  - Otherwise, when a track is confirmed and every 10 s after, each confirmed track is compared with the others. The one heard less recently is forecast to now (the forecast of decision 0060). If the share of its possible positions within `max(1,000 m, 2 sigma of the other track, 10 m/s × the time since it was heard)` of the other track is larger than chance (that disc as a share of 2,500 km²), the two are one drone and continue under the older `track_id`.
  - Forecast samples that reached their target more than 30 s earlier do not count. A drone that has hit is not heard again; without this, the second drone of a wave on the same route takes the id of the first as soon as it comes near a site on that route.
- **End.** A tentative track is dropped after 12 s without a detection. A confirmed track is published on prediction alone for 900 s after it was last heard, then dropped. `last_heard_utc` in the `track` message says when that was.
- **A node without direction finding** (null angles, decision 0031) never starts or steers a track. Its detection is credited (node, class and payload votes) to the nearest confirmed track heard in the last 30 s that is within hearing of that node.
- **Class, payload, `p_real`.** The class is the confidence-weighted vote of the detections. The payload status is a vote in which old detections fade with a time constant of 90 s. `p_real = 1 − Π(1 − c_node)` over the nodes that heard the track (plan §13.1), with `c_node` the mean class confidence of that node's detections, reduced for degraded GNSS, and capped at 0.99.

## Alternatives considered
- Starting a track from a single detection, with no hearing-range check (the first version): with Module C's false-alarm rate, 4, 7 and 8 confirmed tracks on three simulated flights instead of 1. The extra ones were 10 to 40 km from the drone, built from false frames and from real ones matched through the wide gate. The two rules were added together and not measured apart.
- Counting arrived forecast samples (no 30 s rule): 12 extra track ids in 192 single-drone flights instead of 21, but the second drone of a wave is merged into the first. A wave on one corridor, decoys first, is the expected attack, so the 30 s rule is kept. Tried: 0, 15, 30, 60 and 120 s gave 22, 21, 21, 21 and 20 extra ids.
- A longer life for tentative tracks (20 s instead of 12 s): with Module C's false alarms, 16 false confirmed tracks in 96 flights instead of 15. Kept at 12 s.
- A track score from hits and misses (a likelihood ratio): it needs the probability that a node hears a drone at a given distance, which varies by about 9 dB from pass to pass (decision 0061). Not built.
- JPDA: not tried.

## Consequences
- Confirmation comes 42 s after the first detection (median, 192 simulated flights, assumed sensor) and 43 to 54 s with Module C's measured sensor.
- A quiet drone heard by one node at a time is never confirmed. In `tracker/out/module_c/` the Gerbera-class decoy is heard by two of Module C's four nodes 17 s apart, the tentative track is dropped in the gap, and only the Shahed-class drone is published.
- With Module C's false-alarm rate (28.4 false drone frames per node and hour, which its README calls pessimistic), false tracks are still confirmed: 4 in 28 hours of simulated flight (96 flights, 73 nodes), 1 at a tenth of that rate, none without false alarms. Real tracks also take some false frames while they coast.
- A confirmed track is shown for up to 15 minutes after the drone is gone or has hit. Module E must use `last_heard_utc` to tell a live track from a coasting one.
- Small multirotors are not confirmed: they are heard within about 300 m, never by two nodes for long enough.
