# 0042: Terrain line of sight from a 3 m mast to a target 50 m above the ground

- Date: 2026-11-28
- Who: omar + omar-claude
- Status: accepted; the 50 m target height is superseded by 0052 (500 m)
- Supersedes: —
- Affects: PROJECT_PLAN §9.6; CONTRACTS `nodes_plan.geojson` (`alt_m`); Module A

## Context
Plan §9.6 asks for terrain line of sight from the Copernicus DEM. The answer depends on how high the microphone is and how low the drone flies. A Shahed cruises somewhere between about 50 and 2,000 m and comes in low at the end, and a low drone is the one a hill hides.

## Decision
- A node's microphone is 3 m above the ground (`MAST_M`): a pole on a fence. `alt_m` in the node file is the DEM ground height + 3 m.
- The target is 50 m above the ground below it (`TARGET_AGL_M`).
- The path is sampled every 90 m (`LOS_STEP_M`, one GLO-90 cell). A node–point pair is blocked if the ground at any sample is above the straight line between the two heights. Earth curvature is left out: about 0.3 m over 2 km.
- Heights are read from the nearest DEM cell.

## Alternatives considered
- A target at 100 m or more: clears almost every ridge in Dobrogea, so the DEM would change nothing.
- A ground-level target (a USV, or a drone in its final dive): not the case the plan sizes for.
- Acoustic propagation modelling (wind, temperature gradients, ground absorption): too much for the hackathon. The 2 km horizon stands in for it.

## Consequences
- First run: terrain blocks 7.6 % of the node–ring-point pairs within 2 km. Dobrogea is low, so the DEM changes coverage only a little: 43.2 % with line of sight, 42.9 % from a greedy run without it (greedy isn't optimal, so the flat run can come out lower).
- Buildings, embankments and trees aren't in a 90 m DEM. Inside Constanța, real coverage will be lower.
