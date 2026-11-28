# 0048: `nodes_plan.geojson` as built: Point geometry, site names, nominal horizon

- Date: 2026-11-28
- Who: omar + omar-claude
- Status: accepted
- Supersedes: —
- Affects: CONTRACTS `nodes_plan.geojson` (hop 1), open point 12, Entry points, Modules table; Modules A, B

## Context
CONTRACTS listed the node file's fields but left the geometry open (open point 12, Omar's to settle). The `site_id`s in `sites.geojson` can change when OSM changes, while `nodes_plan.geojson` is a file handed to Module B and kept.

## Decision
- **Geometry `Point`** at `[lon, lat]`. The `lat` and `lon` properties stay equal to the coordinates. This closes open point 12.
- A new property, **`covered_site_names[]`**, in the same order as `covered_sites[]`, so the file can still be read after the ids shift. The ids are valid only against the `sites.geojson` from the same commit.
- `acoustic_horizon_m` is the nominal flat-terrain radius (decision 0041). Terrain is already applied in `covered_sites`.
- `alt_m` is the DEM ground height + the 3 m mast, in metres above the EGM2008 geoid (decision 0042).
- `node_id` is `AC-01`… in greedy order (decision 0046).
- A new entry point, `python module_a/place_nodes.py`, run after `build.py`.

## Alternatives considered
- Polygon geometry (the horizon circle): Module B needs a place to put a node, and the radius is already the horizon field.
- `covered_sites` only: unreadable once OSM renumbers the sites.

## Consequences
- Module C's placeholder registry, `module_c/nodes.json`, also uses AC-01 to AC-03, at demo positions around the Port of Constanța that aren't these nodes. Its owners (Flavius, Ciobo) decide whether it should read `nodes_plan.geojson`.
- 18 nodes exceed the 16 that the frame's 4-bit `node_id` can address (open point 7). The layered plan of decision 0050 has 79 nodes and adds the property `role`.
