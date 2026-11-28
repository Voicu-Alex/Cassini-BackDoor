# 0016: Ground cameras (Mod C4) are removed; YOLO11 runs only on Sentinel-1 radar

- Date: 2026-11-28
- Who: ciobo
- Status: accepted
- Supersedes: —
- Affects: PROJECT_PLAN §2 (Q7), §6, §11, §13.1, §22; ARCHITECTURE_FLOW.md; CONTRACTS (`Sensor`); Modules C and E
- Source: commit 897be6d

## Context
The camera came and went three times:
- 27 November, first plan (f5765a3): Module C was a camera detector (YOLO with tiling and frame-to-frame tracking) that confirmed what the acoustic node heard. An alert needed two acoustic nodes, or one acoustic node and a camera.
- 28 November, 10:28 (0183c60): the nodes become acoustic-only.
- 28 November, 10:41 (046b576): optical confirmation of drone against bird returns as Mod C4.
- 28 November, 11:36 (897be6d): Mod C4 is removed.

## Decision
- There are no optical or thermal cameras on the ground. Nodes are passive acoustic and environmental sensors.
- YOLO11 is used on Sentinel-1 radar only (0008).
- `sensor` in `detection` has one value, `acoustic`. An alert needs at least two acoustic nodes.
- The open question "Thermal camera: in or out?" is closed as out. Camera confirmation is listed as a next step (§21, answer 9).

## Alternatives considered
- Camera confirmation at tier 1 sites (Mod C4): removed. Neither the commit nor the plan records the reason.

## Consequences
- Confirmation rests on one kind of sensor. A loud piston aircraft without public ADS-B that passes two nodes can confirm an alert (WEAKNESSES W6, open).
- The root README still describes cameras on ships.
