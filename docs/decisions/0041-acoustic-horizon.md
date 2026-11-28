# 0041: Acoustic horizon of a node: 2 km for Shahed-class drones, 500 m as a sensitivity case

- Date: 2026-11-28
- Who: omar + omar-claude
- Status: superseded by 0052
- Supersedes: —
- Affects: PROJECT_PLAN §9.6; CONTRACTS `nodes_plan.geojson` (`acoustic_horizon_m`); Modules A, B

## Context
Plan §9.6 asks for an acoustic propagation horizon but gives no number. The horizon depends on the threat. A Geran/Shahed-class fixed wing has a loud piston engine, and the incidents in Dobrogea so far (spillover from the attacks on Izmail and Reni) involve that class. A small multirotor (FPV or DJI-class) is much quieter. No field measurement with our microphone exists yet.

## Decision
- `module_a/place_nodes.py` uses a **2,000 m** horizon (`HORIZON_M`) on flat terrain, for the Shahed class. Line of sight from the DEM is applied on top (decision 0042).
- A **500 m** horizon (`HORIZON_SENS_M`) for small multirotors is run as a sensitivity case only: a second curve in `out/coverage_curve.png` and a section in `out/nodes_report.md`.
- `acoustic_horizon_m` in `nodes_plan.geojson` is the nominal 2,000 m on every node. Terrain is reflected in `covered_sites`, not in this number (decision 0048).

## Alternatives considered
- 500 m as the plan value: it needs many more nodes for a threat that hasn't been seen here yet. First run: 10.2 % coverage with 18 nodes, against 43.2 % at 2 km.
- One plan per drone class: two node files for Module B, with no basis yet for choosing between them.
- An effective horizon per node computed from the DEM: it would fold terrain and direction into one number and lose both.

## Consequences
- Both values are guesses until Module B measures detection range with the real microphone and the gate 1–2 thresholds. When it does, change `HORIZON_M` and rerun.
- Against small multirotors, the 18-node plan covers about a quarter of what it covers against the Shahed class.
