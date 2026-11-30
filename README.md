# Project Icarus

**We hear the drone before it reaches you.** An early-warning system for civilian critical infrastructure on Romania's Black Sea coast and Danube border: low-cost acoustic sensors hear a drone's engine, software works out what it is and where it is going, and the threatened site gets an alert with the time left.

Built in three days by a team of four at the CASSINI Hackathon Romania, 27–29 November 2026 (UPB, Centrul PRECIS). Theme: *EU Space for Peace and Resilience*.

- **Live site and operator console:** https://icarusalert.com (simulated data)
- **Presentation video (2:38):** plays below; the full-quality file is [`demo_video/Project_Icarus.mp4`](demo_video/Project_Icarus.mp4)

https://github.com/user-attachments/assets/f7ed0e77-0975-499a-88f8-427a0d34c284

> This is a hackathon prototype. Everything was tested on simulated data and on public or synthetic audio. Nothing was tested on a real attack drone, and no hardware node was deployed.

## The problem

Low, slow drones cross the Danube border and the Black Sea coast, mostly at night. Radar sees them late, and a cheap decoy looks the same as an armed drone. Ports, refineries and offshore platforms have no warning network of their own.

## How it works

```
1. Listen     acoustic node on a land mast or a sea buoy; position and time from Galileo
2. Send       a 23-byte summary per second over the Kinéis satellite link
3. Identify   machine learning on the engine's sound: drone or not, which kind, armed or decoy
4. Locate     each node gives a direction; directions from several nodes give the position
5. Predict    particle filter + Monte Carlo forecast: where it will be in 1, 5 and 10 minutes
6. Warn       the threatened site, the chance of reaching it and the time left, on the console
```

## What is in this repo

| Folder | What | Owner |
|---|---|---|
| [`Machine Learning/`](Machine%20Learning/) | Space layer: ship detection on Sentinel-1 radar images (YOLO11s), GNSS-jamming and incident forecast for the Black Sea | Flavius |
| [`module_a/`](module_a/) | Map of 229 critical sites with risk tiers; where to place the sensors | Omar |
| [`module_b/`](module_b/) | The sensor node: firmware, the 23-byte frame, the Kinéis uplink | Ciobo |
| [`module_c/`](module_c/) | Acoustic machine learning: drone type and armed-or-decoy from the engine's sound | Flavius |
| [`tracker/`](tracker/) | The tracker: position, speed, forecast, threatened sites and time to arrival | Voicu |
| [`dashboard/`](dashboard/) | Code of the landing page and the operator console at icarusalert.com | Voicu |
| [`prototype_3d/`](prototype_3d/) | Blender concept render of the node as a land mast and as a sea buoy | Flavius |
| [`demo_video/`](demo_video/) | The presentation video | |

Each folder has its own README with setup and commands. Fusion and alerting on a server (Module E in the plan) were not built; the console replays tracks that the tracker computed beforehand.

## EU space data

- **Galileo / EGNOS:** position and time synchronisation of the nodes; OSNMA against spoofing.
- **Copernicus:** Sentinel-1 radar for the ship picture and for radar-jamming maps; Sentinel-2 for the water mask.
- **Kinéis:** the satellite link that carries each node's 23-byte frame.

## Measured results

All figures are from the modules' own READMEs, where the method and the limits are written out.

| What | Result | Tested on |
|---|---|---|
| Position error of the tracker while the drone is heard | 267 m RMSE (430 m for a Kalman-filter baseline) | 400 simulated flights |
| Forecast position error at 1 / 5 / 10 minutes | 955 m / 4.6 km / 8.9 km RMSE (straight line: 1,025 m / 5.4 km / 10.2 km) | 192 simulated flights, the same ones it was tuned on |
| Drone recall of the acoustic model | 0.94 on synthetic passes; 0.59 on real recordings never seen in training (target 0.90: missed) | synthetic audio; 34 real frames |
| Armed or loaded against decoy or empty | 0.96 | synthetic audio only |
| False drone frames on non-drone audio | 28 per node and hour on single frames; 1.1 when three frames must agree | ESC-50, 2.8 hours |
| Ship detection on radar images | 93 % of ships, 0 false alarms on empty sea | months not seen in training |

Known limits: wind and terrain are not modelled; small multirotors are heard only within about 300 m and are not tracked; two drones flying side by side often become one track. More in [`WEAKNESSES.md`](WEAKNESSES.md) and in each module's README.

## Run it

The tracker is the quickest part to try (Python 3.11 or newer):

```
cd tracker
python3 -m venv .venv
./.venv/bin/pip install -r requirements.txt
./.venv/bin/python -m pytest
./.venv/bin/python -m dtrack.evaluate --seeds 0:192
```

The site: see [`dashboard/README.md`](dashboard/README.md). `dashboard/` is a copy made for reading (decision 0075); the site is developed in a separate private repository from which it is published.

## About the video

- The console scenes are recorded from the site's code and show simulated attacks.
- The night and dawn shots are AI-generated illustrations (Higgsfield, Seedance 2.5), not real footage.
- The node shown is the Blender concept render from `prototype_3d/`, not a physical unit.
- The business figures are the team's estimates.

## Project documents

- [`PROJECT_PLAN.md`](PROJECT_PLAN.md): what was planned and why, one section per module.
- [`ARCHITECTURE_FLOW.md`](ARCHITECTURE_FLOW.md): how data flows between the modules.
- [`docs/CONTRACTS.md`](docs/CONTRACTS.md): the interfaces between the modules.
- [`docs/DECISIONS.md`](docs/DECISIONS.md): every decision, with its reasons.

## Team

Ciobo (hardware node), Flavius (space layer and acoustic machine learning), Omar (site map and tiers), Voicu (tracker and site).
