# Module D: the tracker (`dtrack`)

Turns Module C's `detection` messages (a direction per node, no position) into `track` messages: where each drone is, where it will be in 1, 5 and 10 minutes, which sites it threatens and when, and whether it is armed. It also writes the velocity feedback Module C uses.

The messages are defined in [`docs/CONTRACTS.md`](../docs/CONTRACTS.md) (hops 4, 5, 6). The reasons are in decisions 0056 to 0062 and 0071 and in plan §12.7. Everything here was tested on simulated data and on detections that Module C's service produced from synthetic audio. Nothing was tested on a real recording.

## Setup
Python 3.11 or newer (written on 3.13).
```
cd tracker
python3 -m venv .venv
./.venv/bin/pip install -r requirements.txt        # Windows: .venv\Scripts\pip install -r requirements.txt
./.venv/bin/python -m pytest                        # 74 tests, about 20 seconds
```
All commands below run from `tracker/`.

## Run it
From a file of detections, one JSON object per line, as `module_c/service.py --out` writes them:
```
./.venv/bin/python -m dtrack.run --detections out/module_c/detections.jsonl \
    --tracks out/module_c/tracks.jsonl --feedback out/module_c/feedback.jsonl
```
It prints, on stderr: `460 detections (19 not a drone, 99 without direction), 3 tracks started, 1 confirmed, 0 merged; 62 track messages for 1 track ids, 62 feedback messages; 229 sites`.

- `--tracks`: one `track` message per line, for every confirmed track, every `--period` seconds (default 2). Without it they go to stdout.
- `--feedback`: the velocity feedback (hop 5). It is the file `module_c/service.py --feedback` reads.
- `--sites`: Module A's `sites.geojson` (default `../module_a/out/sites.geojson`); `none` tracks without sites, so `threatened_sites` is empty.
- `--stdin` instead of `--detections`: follow a live stream of detection lines. The clock then runs on from the newest detection, so a silent track keeps being published. A recorded file piped in arrives all at once and gives one set of messages; use `--detections` for recordings.
- `--coast 120`: with a file, keep publishing for 120 s after the last detection.
- A line that is not a valid `detection` is skipped with a note on stderr.

### What comes out
- A track is published only once it is **confirmed**: at least 2 nodes with 3 detections each, a flyable speed (10 to 65 m/s), and heard over 25 s or 12 times. That takes about 45 s from the first detection.
- One detection from a node that was not hearing a track changes nothing. The node's next detection, within 5 s, brings both in (decision 0071).
- `threatened_sites` is ordered by `p_target`, the share of possible futures that fly to that site. `p_reach_10min` is the chance of entering the ring in 10 minutes; around Constanța many rings overlap, so many sites have a high `p_reach_10min`.
- A confirmed track is published for up to 15 minutes after it was last heard, moving on prediction. Compare `last_heard_utc` with `t_utc` to tell a live track from a coasting one.
- `cov_m` is in m², east then north. Angles are clockwise from true north (CONTRACTS open point 3, settled by decision 0067).

## The Module C example
`out/module_c/` holds a full pass through Module C and the tracker: a Gerbera-class decoy, then a Shahed-class drone, past the four nodes of `module_c/nodes.json` (AC-04 has no direction finding).

| File | What |
|---|---|
| `frames.jsonl` | 460 frames from Module C's synthesiser and node DSP (`tools/module_c_scenario.py`) |
| `detections.jsonl` | what `module_c/service.py --replay frames.jsonl` made of them |
| `tracks.jsonl`, `feedback.jsonl` | what `dtrack.run` made of those |
| `truth.json` | where the two drones really were |

To rebuild it, from the repo root (Module C's venv for the first two commands):
```
module_c/.venv/bin/python -I tracker/tools/module_c_scenario.py
rm -f tracker/out/module_c/detections.jsonl
module_c/.venv/bin/python -I module_c/service.py --replay tracker/out/module_c/frames.jsonl --out tracker/out/module_c/detections.jsonl --quiet > /dev/null
(cd tracker && ./.venv/bin/python -m dtrack.run --detections out/module_c/detections.jsonl --tracks out/module_c/tracks.jsonl --feedback out/module_c/feedback.jsonl)
```
Only the Shahed-class drone gets a track. The decoy is heard by two nodes 17 s apart and its track is dropped in the gap (decision 0059).

## Measure it
```
./.venv/bin/python -m dtrack.evaluate --seeds 0:192                        # five made-up sites, assumed sensor, about 15 s
./.venv/bin/python -m dtrack.evaluate --seeds 0:96 --sensor module_c --false-alarms 0
./.venv/bin/python -m dtrack.evaluate --seeds 0:96 --world dobrogea         # Module A's sites around Constanța, made-up nodes
./.venv/bin/python -m dtrack.redteam --sites S-090,S-083 --step 30          # Module A's node plan, about 3 minutes
```
- `evaluate` flies one simulated drone per seed and prints the metrics of plan §12.5 next to a straight-line baseline. `--sensor module_c` uses Module C as measured (`data/module_c_sensor.json`, rebuilt by `tools/module_c_curves.py`); `--false-alarms` is a multiple of Module C's own false-alarm rate.
- `redteam` flies Module A's red-team attacks at `nodes_plan.geojson` and reports how early the tracker has a track on the drone. Without `--sites` it attacks all 24 focus sites from every 10°, which takes about 45 minutes on 9 cores.
- Seeds 0 to 191 were used to tune the tracker. Use other seeds for a number you want to quote.

## Layout
| Path | What |
|---|---|
| `dtrack/contracts.py` | Reads `detection`, writes `track` and the feedback; the enums of CONTRACTS |
| `dtrack/tracker.py` | Association, track start, confirmation, identity, the `track` message |
| `dtrack/pf.py`, `ekf.py`, `measure.py`, `motion.py` | The particle filter, the Kalman baseline, the direction model with the travel time of sound |
| `dtrack/predict.py` | The forecast: possible futures, ring entries, destinations |
| `dtrack/run.py`, `evaluate.py`, `redteam.py`, `replay.py`, `figure.py` | The commands |
| `dtrack/sim/` | Simulated worlds, drones and sensors |
| `dtrack/geo.py`, `sites.py` | UTM 35N and `sites.geojson` |
| `data/` | Module C's measured numbers; water shapes around Constanța (© OpenStreetMap contributors, ODbL) |
| `tools/` | Scripts that need Module C's venv, and the one that built the water shapes |
| `out/` | The Module C example and the replay file for the dashboard |

## Known limits
- Small multirotors are not tracked: Module C hears them within about 300 m.
- With Module C's false-alarm rate (28 false drone frames per node and hour, which its README calls pessimistic) the tracker still publishes a false track now and then: with no drone, 2.4 a day on Module A's 199-node plan and 0.15 a day on the 73-node test network (decision 0071).
- A sound source that stands still and that Module C calls a drone, such as a chainsaw heard by several nodes, gets a track.
- Two drones abreast within a few kilometres are often one track with Module C's 15° bearings.
- A quiet drone that only one node hears at a time is not confirmed.
- Wind and terrain are not modelled. Every simulated node stands on flat ground.
