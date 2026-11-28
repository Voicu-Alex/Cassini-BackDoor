# 0054: One Module A map, drawn by build.py

- Date: 2026-11-28
- Who: omar + omar-claude
- Status: accepted
- Supersedes: [0051](0051-node-preview-map-display.md) in part: the separate `nodes_preview.html` file. Its display rules (merged zones, hidden Tier 2 rings, merged reach, numbered dots) are kept.
- Affects: `module_a/out/map.html`, `module_a/build.py`, `module_a/place_nodes.py`; Module A (and Module E if it reuses the map)

## Context
Module A had two maps: `map.html` (tiers, threat surface, spillover, zones of interest, from `build.py`) and `nodes_preview.html` (sensors and merged protection zones, from `place_nodes.py`). Omar asked for one map in the nodes preview's style. Most of the map's data (the threat surface, incidents, military context, the "why" lines) only exists while `build.py` runs.

## Decision
- **One file, `out/map.html`, written by `build.py` only.** `nodes_preview.html` is deleted.
- `build.py` draws the sensor layers from `out/nodes_plan.geojson` when that file exists. Without it, the map still builds and the legend says to run `place_nodes.py`.
- **Map-only refresh:** `build.refresh_map()` (also `python module_a/build.py --map-only`) redraws the map from the files in `out/` without the Monte Carlo. `place_nodes.py` ends by calling it, so the map is current after either script.
- **Two internal Module A files in `out/`, not interfaces:**
  - `why.json`: site_id → "why" line, written by `build.py`.
  - `nodes_map.json`: the ring points with heard / not heard, the number of numbered dots and the design altitude, written by `place_nodes.py`. These exist only during a placement run.
- **Colours, one meaning each:**
  - blue `#257de0`: sensors and their reach only
  - red `#b10026` and orange `#fd8d3c`: Tier 1 and Tier 2 (sites and zones)
  - Tier 3: mid-gray `#969696`, thin outline, light fill, so it recedes
  - purple `#CC79A7`: spillover
  - military: dark dashed outline, no fill, so it doesn't read as Tier 3
- **Per-site protection rings are dropped** in favour of 0051's merged red and orange zones.
- **On at start:** sites, zones, zones of interest, sensor reach, sensors, place names. **Off:** threat surface, spillover, military, red fill, ring points, satellite.
- The map opens fitted to the Tier 1/2 zones, with one legend in three blocks (sensors, sites and zones, risk context), a title bar and a sources footer.

## Alternatives considered
- `place_nodes.py` writes `map.html`: it would have to reload or duplicate the threat surface, incidents, military and "why" data.
- Keep both maps, or add a third `dashboard.html`: two files to keep in sync.
- Gray `#555` for both Tier 3 and military: one colour, two meanings.

## Consequences
- After rerunning `build.py`, the sensors on the map are those in the committed `nodes_plan.geojson`. They are stale if the new tiers would change the placement, until `place_nodes.py` is run again.
- `map.html` is about 2 MB without the ring points (the old maps were 1.7 MB and 3.5 MB).
- The first `nodes_map.json` was written by hand from the committed plan (`n_numbered` 21, from `nodes_report.md`; design altitude 500 m) with no ring points, so placement didn't have to be rerun just to redraw the map. The ring-points layer comes back the next time `place_nodes.py` runs.
