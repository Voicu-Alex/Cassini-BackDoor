# 0043: What a node must cover: ring points every 10°, weighted by the threat direction

- Date: 2026-11-28
- Who: omar + omar-claude
- Status: accepted (placeholder values)
- Supersedes: —
- Affects: PROJECT_PLAN §9.6; Module A

## Context
Plan §9.6 asks for the protection ring and the approach corridors "from the threat direction (Danube border to the north-west/north, sea to the east, weighted by Mod C1 H3 jamming/incident hotspots)". It doesn't say what counts as covered.

## Decision
- **Demand points:** 36 points on each Tier 1/2 ring, one every 10° (`RING_STEP_DEG`), on a circle of radius `ring_m` around the site's centroid (as the map draws it). Hearing a drone as it crosses the ring is the earliest warning a node near the site can give.
- **Direction weight** of a point at angle θ: the largest of the terms below, with a floor of 0.2 (`DIR_FLOOR`).
  - `cos²(θ − φ_border)`, where φ_border is the bearing from the site to the nearest point of build.py's hand-traced border. 0 on the back half.
  - `0.6 · cos²(θ − φ_coast)`, toward the nearest point of the hand-traced coast. 0.6 is the weight build.py's threat surface gives the coast relative to the border.
  - For each C1 watchlist and hotspot cell (the two files `build.load_cells()` reads) between `ring_m` and 100 km from the site: `cell weight · exp(−d / 30 km) · cos²(θ − φ_cell)`. A cell closer than the ring has no meaningful direction from the site and is skipped.
- A point's weight is its direction weight × the tier weight (decision 0044).

## Alternatives considered
- A grid over the whole ring disc: spends nodes inside the ring, where a drone is already too late to act on.
- Corridor lines from the border or coast to each site: need a route model we don't have. The lobes say the same thing more simply.
- No floor: a drone that loops round to come in from behind would count for nothing.

## Consequences
- The border lobe isn't damped by distance, so a site far from the border still gets a full northern lobe. Distance is already in the tier.
- The C1 cells are the whole-year outputs, so they move with every C1 rerun.
