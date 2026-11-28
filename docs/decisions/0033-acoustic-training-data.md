# 0033: Acoustic training data: a physics synthesiser, ESC-50 and the Svanström recordings; the Al-Emadi dataset is excluded

- Date: 2026-11-28
- Who: flavius + flavius-claude
- Status: accepted, extended by 0035
- Supersedes: —
- Affects: PROJECT_PLAN §11.5, §20; Module C

## Context
- Plan §11.5 lists the Al-Emadi Drone Audio Dataset and DREGON, ESC-50 and UrbanSound8K, 2-stroke engine recordings and a physics synthesiser.
- The Al-Emadi licence (checked 28 Nov 2026) forbids any "military, defence, intelligence, security, weapons, surveillance, targeting, or other defence-related" use, commercial or not. Its "unknown" class is ESC-50 cut into one-second pieces.
- No public recording of a Shahed-class or Gerbera-class engine overhead, or of a loaded multirotor, was found.

## Decision
- Al-Emadi is not used, and its download was deleted. DREGON (microphones on the drone itself) and UrbanSound8K are not used either.
- Real recordings: ESC-50 (Piczak, CC BY-NC 3.0; folds 1-4 train, fold 5 tests, all five folds cross-validate the false-alarm rate) and the drone-detection audio of Svanström et al. (CC0; 30 clips each of DRONE, HELICOPTER, BACKGROUND; clips 001-020 train, 021-030 test).
- Labels on the DroneClass enum: Svanström DRONE -> `drone_multirotor` (an assumption: the thesis drones are mostly multirotors), HELICOPTER and ESC-50 helicopter and airplane -> `aircraft_helicopter`, ESC-50 engine, chainsaw, train and car_horn -> `vehicle_road` (every ground engine), everything else -> `background_wind` (everything that is not an engine or an aircraft).
- `module_c/synth.py` synthesises 12 kinds: Shahed-class (4-cylinder 2-stroke, 5,200-6,300 rpm) and Gerbera-class (2-cylinder, 7,000-8,500 rpm) fixed-wing, loaded and empty multirotors (rpm x sqrt(1 + Mp/M0)), helicopter, light piston aircraft, car, moped, chainsaw, mower, outboard, background. Passes are rendered with the emission time solved exactly (so Doppler comes from the geometry), 1/r spreading and ISO 9613-1 absorption, over a coastal background. 60 events per kind train, 25 test, from other seeds.

## Alternatives considered
- Use Al-Emadi anyway: its licence forbids this project's use case.
- Synthetic data only: trained on it alone, head 1 catches 68 % of the real drone frames but only 10 % of what it calls a drone is one.

## Consequences
- Fixed-wing drones and every payload label exist only in synthetic data. Head 2's accuracy measures the model against the physics that generated its data, not against real airframes.
- ESC-50 is non-commercial: a commercial product needs other recordings.
- Real drone recordings are few (30 clips): real-drone recall rests on 34 test frames.
