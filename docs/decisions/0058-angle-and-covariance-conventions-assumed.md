# 0058: The tracker assumes compass angles and a covariance in m², until open points 3 and 10 are settled

- Date: 2026-11-28
- Who: voicu + voicu-claude
- Status: proposed by Module D; open point 3 waits for Ciobo, open point 10 for Voicu
- Supersedes: —
- Affects: CONTRACTS `detection`, `track`, velocity feedback, open points 3 and 10; Modules B, C, D, E

## Context
`docs/CONTRACTS.md` does not say where the angles start, which way they turn, or whether a bearing points from the node to the drone (open point 3). It does not give the units and axes of `track.cov_m` either (open point 10). A tracker cannot be written without choosing. A wrong sign or zero direction puts the drone on the other side of the node.

## Decision
Until the owners answer, Module D reads and writes angles like this:
- `detection.bearing_deg`: degrees clockwise from **true** north, 0 to 360, pointing **from the node to the source** of the sound.
- `detection.elevation_deg`: degrees above the horizontal, 0 to 90.
- `detection.bearing_sigma_deg`: one standard deviation of the bearing. The elevation is given the same standard deviation, because the message carries only one value.
- `track.state.heading_deg` and the `heading_deg` of the velocity feedback: the course over the ground, degrees clockwise from true north. It is the direction the drone moves in, not the direction its nose points in.
- `track.cov_m`: the covariance of the horizontal position in m², rows and columns in the order east, north.
- `detection.t_utc` is the time the sound reached the node (the contract says so). The tracker works out where the drone was when the sound left it (decision 0057).

The tracker computes in UTM 35N (EPSG:32635). Grid north there differs from true north by 0.7° at Cernavodă, 1.1° at Constanța and 1.9° at Sulina, so bearings are corrected by the grid convergence at the node, and headings are corrected back on output.

## Alternatives considered
- Mathematical angles (counter-clockwise from east): the examples in the contract (`bearing_deg: 312.5`, `heading_deg: 150`) read as compass angles, and the frame field `doa_az_el` is an azimuth.
- Magnetic north: the declination in Dobrogea is about 6° to 7° east. If a node takes its orientation from a magnetometer, the correction must be applied before the tracker, or stated here.
- Bearing from the source to the node: a matter of adding 180°. Nothing in the plan suggests it.
- Half the bearing sigma for the elevation: Module C's simulated elevation error is about half its bearing sigma (decision 0061). Tried on 96 simulated flights; the track was no better, so the elevation keeps the full sigma.

## Consequences
- These are assumptions. Module C's synthesiser and demo use the same angles (azimuth clockwise from north, from the node to the source), so C and D agree with each other; nothing confirms them for Ciobo's array. If it reports anything else (another zero direction, magnetic north, an angle relative to the node's own housing), the conversion goes into C or into `dtrack/tracker.py`, in one place (`Tracker.measurement`), and this file is superseded.
- A node that is mounted a few degrees off north gives a bearing error that does not average out. The tracker has no estimate of such an offset per node, so each node's orientation must be surveyed when it is installed. `WEAKNESSES.md` has no entry for this.
- The open points stay open in `docs/CONTRACTS.md`, with a note that points here.
