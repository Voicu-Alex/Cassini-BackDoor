# Module A: critical-site risk map (Omar)

Turns OSM, GHSL population and the C1 space-layer outputs into `out/sites.geojson`, the contract read by Modules D and E. It also produces a spillover-exposure layer, zones of interest, a web map and a report of the six pre-registered checks.

## Run
```
py -3.13 -m venv module_a/.venv
module_a/.venv/Scripts/python -m pip install -r module_a/requirements.txt
module_a/.venv/Scripts/python module_a/build.py      # from the repo root
module_a/.venv/Scripts/python module_a/place_nodes.py  # sensors; redraws map.html at the end
module_a/.venv/Scripts/python module_a/place_sea.py    # maritime buoys; redraws map.html at the end
module_a/.venv/Scripts/python module_a/build.py --map-only  # redraw map.html only (seconds)
```
The first run downloads into `raw/` (git-ignored) the OSM sites, harbours, settlements, the Ukrainian-bank assets for check 5, and the GHSL 2025 tile R4_C21 (37 MB). Overpass is often busy, and the script retries with backoff. To refetch, delete the matching `raw/*.json`.

## Outputs (`out/`, committed)
| File | What |
|---|---|
| `sites.geojson` | 229 sites, exactly to `docs/CONTRACTS.md` (hop 2) |
| `spillover.geojson` | Settlements within 20 km of the Danube border: population × Spillover (hop 8, proposed) |
| `zones_of_interest.geojson` | Sites with an incident within 15 km in the last 30 days. Doesn't change the tier (hop 9, proposed) |
| `map.html` | The one Module A map (decision 0054): tiers with a "why" line in each tooltip, merged protection zones, zones of interest, sensors and their reach; threat surface, spillover, military and ring points as layers that start off |
| `nodes_plan.geojson`, `coverage_curve.png`, `nodes_report.md` | Sensor placement, from `place_nodes.py` |
| `sea_nodes.geojson`, `sea_assets.geojson`, `sea_report.md` | Maritime nodes (buoys, platform decks, subsea), the offshore assets they protect, and their red team, from `place_sea.py` (hop 11, proposed; decisions 0069, 0070) |
| `why.json`, `nodes_map.json` | Internal: what `build.py --map-only` needs to redraw the map without rerunning everything |
| `report.md` | Checks 1–6 with 95% CIs, the ablation table and the top 20 |

## Method in one screen
```
S = 100 × [ 0.9 · T · Cons · Need + 0.1 · C7 ]
T = 0.2 + 0.8 · (0.8 · Reach + 0.2 · Spillover)          (normalised)
```
- **Reach:** distance to the Danube border and the coast, C1 watchlist and hotspot cells, and dark vessels outside C1's control areas.
- **Spillover:** incident density from `incidents_corpus.jsonl` (20 km kernel, confidence-weighted, 60-day half-life).
- **Cons:** AHP-weighted C1 population (GHSL, 3 km), C2 hazard, C3 value and C4 cascade. **Need** = 1 − 0.5 · C6. **C7:** symbolic value.
- **Tiers:** top 15 % / next 35 % / rest. Overrides: nuclear, and hazard ≥ 0.9 with population ≥ 0.7.
- **Uncertainty:** 10,000 draws over the weights, the bandwidth and the floor.
- **"Why" line:** the two terms whose change to the regional median would cut the site's score the most.

Every number is a placeholder recorded in decisions 0019–0027 and 0036–0040 (`docs/DECISIONS.md`).

## Team AHP: fill this in
In (decision 0072): `omar.csv` and `ciobo.csv`, with `voicu.csv` a copy of Omar's and `flavius.csv` of Ciobo's. A teammate who fills in their own replaces the copy, then rebuilds.
Copy `ahp/template.csv` to `ahp/<yourname>.csv` and fill in the upper triangle. Each cell says how much more important the row criterion is than the column criterion, on a 1–9 scale; use `1/3` when it is less important. Rerun the build: it combines all files and reports CR, which must be under 0.10.

## Check 5: strike targets (`ref/`)
- `ref/ukraine_danube_strikes.csv` would hold strikes on the Ukrainian Danube bank: two independent non-GDELT sources each, located to an OSM object. Only 2 strikes have qualified so far.
- `ref/rejected.csv` lists every candidate that was dropped, and why.
- The check stays **not run** until there are at least 10 qualifying strikes and OSM port polygons for Reni and Izmail.

## Known limits
- The ranking is still led by the Tulcea–Isaccea area, because Reach is mostly distance to the border.
- Check 1 passes, but its edge over distance-to-border is not statistically significant.
- All 14 zones of interest come from a single low-confidence report (Tulcea, 2026-11-15).
- The Tuzla site is only a stand-in for Neptun Deep onshore (decision 0038). The border line and the coastline are hand-traced, accurate to about 1 km.
- Data © OpenStreetMap contributors (ODbL) and GHSL (European Commission, JRC). Basemaps: Esri.
