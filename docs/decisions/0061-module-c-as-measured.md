# 0061: The simulator's second sensor is Module C as measured, and the tracker is adapted to it

- Date: 2026-11-28
- Who: voicu + voicu-claude
- Status: accepted (every number is from Module C's synthesiser, not from a field recording)
- Supersedes: —
- Affects: PROJECT_PLAN §12.4, §12.7; CONTRACTS `detection`, velocity feedback, open points 9 and 18; Modules C, D

## Context
The tracker was tuned on an assumed sensor: a frame every 2 s, bearings good to 3° to 6°, every drone heard within 2 km (600 m for a multirotor), one false frame per node and day. Module C then landed (`module_c/`, decisions 0030 to 0035) with a synthesiser, a reference node DSP and a service. Nobody had measured what a tracker receives from it.

## Decision
- **Measurement** (`tracker/tools/module_c_curves.py`, Module C imported and not changed): straight passes at random distances are rendered by `module_c/synth.py`, run through `NodeDSP` and `Service.handle` as `module_c/demo.py` does. 22,174 one-second windows at Module C commit `0c6331f`. The result is `tracker/data/module_c_sensor.json`.

  | Distance | Shahed-class: drone detection per window, reported sigma | Gerbera-class | Multirotor |
  |---|---|---|---|
  | 220–330 m | — | 0.97, 11° | 0.25, 14° |
  | 500–750 m | 0.96, 9° | 0.66, 12° | 0.02, 15° |
  | 750–1,100 m | 0.84, 11° | 0.45, 13° | 0.00 |
  | 1.1–1.7 km | 0.68, 12° | 0.25, 13° | |
  | 1.7–2.5 km | 0.53, 13° | 0.14, 14° | |
  | 2.5–3.7 km | 0.34, 13° | 0.09, 15° | |
  | 3.7–5.5 km | 0.14, 15° | 0.02, 15° | |
  | 5.5–8 km | 0.00 | 0.01 | |

  - The signal-to-noise ratio differs by 9 to 10 dB (one standard deviation) from pass to pass, mostly the node's background, and an approaching drone is detected more often than a receding one at the same ratio.
  - The elevation error is about half the bearing sigma. The payload call is right in at least 94 % of Shahed-class detections out to 2.5 km.
  - A message's `t_utc` is the start of the one-second window; its direction is that of the sound that arrived half a second later (open point 18).
- **Simulator** (`dtrack/sim/sensing.py`, `SensorModel.module_c()`, `--sensor module_c`): one frame per second; detection by a logistic curve of a signal-to-noise ratio that falls with distance and changes from pass to pass and with gusts; sigma by Module C's own rule `clip(15 − 0.5·SNR, 2, 15)`; class and payload errors by distance; nothing heard beyond 5.5 km (750 m for a multirotor). False alarms follow Module C's count on ESC-50 clips (`module_c/out/eval/metrics.json`): 21.9 bursts per node and hour, 49 in 61 of one frame, one random direction per burst. `--false-alarms` scales that rate. The assumed sensor stays the default.
- **Tracker.**
  - Null `bearing_deg`, `bearing_sigma_deg` and `elevation_deg` are accepted. Such a detection is credited to a track but does not steer it (decision 0059).
  - The hearing-range check and the two-detection start of decision 0059 exist because of these numbers.
  - The velocity feedback carries `t_utc`, the time its position and velocity are valid for, as Flavius proposed for open point 9 (decision 0035). `module_c/service.py` already reads it.
- **End to end** (`tracker/tools/module_c_scenario.py`): a Gerbera-class decoy and then a Shahed-class drone fly past the four nodes of `module_c/nodes.json`; Module C's service turns the 460 frames into detections; `python -m dtrack.run` tracks them. Inputs and outputs are in `tracker/out/module_c/`.

## Alternatives considered
- Keeping only the assumed sensor: its bearings are 2 to 3 times better and its false alarms about 700 times rarer than what Module C sends.
- Running Module C's synthesiser inside the tracker's simulator for every flight: about 1.3 s of processor time per simulated minute and node, so half an hour for one 20-minute flight past 70 nodes. The fitted curves cost nothing.
- Module A's detection curve (decision 0052, `module_a/raw/pd_curve.json`): it counts frames sent by the node, per 250 m of distance, without the classifier, the pass-to-pass spread or the reported sigma. The two agree where they overlap (Shahed-class, half the seconds: 2,375 m there, 1.7–2.5 km here).

## Consequences
On 96 simulated flights (seeds 0 to 95, tuning flights, the five-site world with 73 nodes):
- No false alarms: 85 of 87 heard drones confirmed, 43 s after the first detection; position error 657 m RMSE (median 259 m) against 234 m (median 102 m) with the assumed sensor (192 flights); target first 63 % (straight line 57 %); the 90 % region holds the truth 82 % to 87 % of the time, so it is too narrow with this sensor.
- A tenth of Module C's false-alarm rate: 1 false confirmed track; position error 681 m RMSE.
- The full rate: 4 false confirmed tracks; position error 1,565 m RMSE (median 273 m); 30 extra track ids against 10.
- In the end-to-end scenario only the Shahed-class drone is published (decision 0059).
- For Flavius, found while measuring: the node under the Shahed's path sent 60 of 192 windows while a node 960 m away sent 165 (the node's background estimate adapts to a long approach); 15 of those 60 frames were called `drone_multirotor`; `service.py --feedback` has not been run on the tracker's feedback file.
- All of this stands on the synthesiser's source levels and backgrounds, which are assumptions (decision 0033).
