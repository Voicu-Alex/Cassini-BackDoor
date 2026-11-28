# 0071: A node joins a track with two detections in a row; a track is published after 25 s or 12 detections

- Date: 2026-11-28
- Who: voicu + voicu-claude
- Status: accepted by Module D
- Supersedes: part of 0059 (which detections a track takes; when a track is published)
- Affects: `tracker/dtrack/tracker.py`; CONTRACTS (`track`, rules table); plan §12.7; Modules C, D, E

## Context
- With Module C's false-alarm rate (28.4 false drone frames per node and hour, in bursts of 1 to 5 frames; decision 0061) the tracker of decision 0059 published false tracks. With no drone at all: 36 in 96 hours on the 73-node test network, and 186 in 96 hours on Module A's 199-node plan. That is 46 a day, with a false track on screen 38 % of the time.
- How they form, as measured: two bursts of 3 or more frames from two nodes, within about 12 s, make the 6 detections and the "two nodes, three each" that decision 0059 asks for.
- Single false frames (49 of 61 false events) do a second kind of harm. Any track in a wide sector takes them, so a track that is coasting drifts and looks heard.
- A service that runs for days starts thousands of tracks from false alarms. The tracker kept every dropped track, with its 4,000 particles.

## Decision
- **Joining.** A detection updates a track at once only if its node fed that track in the last 5 s (`join_pair_after_s`). Otherwise it waits. It is used when the same node's next detection, within 5 s and from a direction that can be the same source, also fits the track; then both update the track. A detection that gets no second one is dropped. This is the two-detection rule for starting a track (decision 0059), applied to every track.
- **Publishing.** As in decision 0059, and in addition the track has been heard over at least 25 s (`confirm_span_s`), or 12 times (`confirm_hits_fast`).
- **Memory.** A track that ends leaves the tracker. One that was published stays on record in `Tracker.ended` (the last 200).
- The values were set on the tuning flights (seeds 0 to 191) and on no-drone runs with other seeds.

## Alternatives considered
- Six detections within the last 20 s: 33 false tracks in 96 hours against 36. Two bursts already come within 20 s.
- A longer life for a tentative track with many detections, so that a quiet drone survives a gap between two nodes: no gain on 96 flights. In the recorded Module C scenario it made the decoy's track swallow the Shahed that followed three minutes later.
- More detections per node (two nodes, four each, as in Module A's rule): 5 false tracks in 96 hours, and confirmation 9 s later (52 s against 43 s).
- Other thresholds, false tracks in 192 hours on the plan: 25 s or 16 detections 7, 25 s or 12 detections 19, 20 s or 12 detections 37, 25 s or 10 detections 54. What each costs in warning time was not measured to the end, so the first values that worked were kept.
- A detection that a confirmed track took speaks for no other track: fewer duplicate ids with false alarms (11 against 22 in 96 flights), but with several drones a drone was left without a track more often (97 runs of 264 against 61).
- Asking that the bearings show a moving source before publishing (the fit of a still source against one in straight flight): with 15° bearings it needs about 40 s of data. Not adopted. See the last consequence.

## Consequences
- No drone, Module C's full false-alarm rate: 3 false tracks in 480 hours on the 73-node network (0.15 a day, was 9), and 19 in 192 hours on the 199-node plan (2.4 a day, was 46; on screen 2.5 % of the time, was 38 %).
- One drone with the same false alarms, 96 tuning flights: position error 853 m RMSE (was 1,565 m), 22 extra track ids (was 30), 2 confirmed tracks that never were on the drone (was 4), confirmation 58 s after the first detection (was 54 s), 81 of 90 heard drones confirmed (was 82).
- No false alarms, assumed sensor, 192 flights: position 193 m (was 234 m), confirmation 44 s (was 42 s), forecast error 887 / 4,490 / 8,580 m (was 955 / 4,565 / 8,925 m), true target first 69 % (was 70 %). Module C's sensor, 96 flights: 665 m (was 657 m), 45 s (was 43 s).
- Several drones at once (11 situations): the right number of tracks at the end in 213 of 220 runs with the assumed sensor (was 213). With Module C's sensor 94 of 132 (was 83), and 90 of 132 with its false alarms (was 79). With 15° bearings two drones abreast within a few kilometres are still often one track.
- Module A's red team, 72 attacks on S-090 and S-083: 94.4 % tracked at least 60 s before impact (was 95.8 %), median warning 141 s (was 142 s), 10th percentile 73 s (was 81 s).
- The run over all 24 focus sites (2,592 attacks) was done with the tracker of decision 0059 only: 95.8 % in time, median warning 166 s. Module A's rule on the same detections: 96.7 %, 175 s. 60 s before impact the attacked site was named first in 58 % of the attacks, and a site within 3 km of it in 82 %. Weakest sites: S-091 67.6 %, S-110 75.9 %, S-031 81.5 %, S-090 88.9 %.
- `replay.json`, `replay_sea.json` and the Module C example were regenerated. In the sea replay the first `track` message comes 35 s before the end of the recording (was 37 s).
- Not solved: a sound source that stands still and that Module C calls a drone (a chainsaw or a generator heard by several nodes) gets a track within seconds. The speed gate rests on the assumed speed of a drone until the data say otherwise. With Module C's sensor such a source was published 2 to 8 times in five minutes (three runs).
- For Flavius: the tracker could tell a short false burst from a drone by `class_conf` if false frames score lower than real ones. That is not measured: `metrics.json` has no confidence for the false drone frames.
