# Module A: critical-site risk map (Omar)

Turns OSM, GHSL population and the C1 space-layer outputs into `out/sites.geojson`, the contract read by Modules D and E. It also produces a spillover-exposure layer, a web map and a report of the outside-judge checks.

## Run
```
py -3.13 -m venv module_a/.venv
module_a/.venv/Scripts/python -m pip install -r module_a/requirements.txt
module_a/.venv/Scripts/python module_a/build.py      # from the repo root
```
The first run downloads the OSM sites, the OSM settlements and the GHSL 2025 tile R4_C21 (37 MB) into `raw/` (git-ignored). To refetch, delete `raw/osm.json` or `raw/places.json`. A run takes about a minute.

## Outputs (`out/`, committed)
| File | What |
|---|---|
| `sites.geojson` | 177 sites, exactly to `docs/CONTRACTS.md` (hop 2) |
| `spillover.geojson` | Settlements within 20 km of the Danube border: population × threat (hop 8, proposed) |
| `map.html` | Tiers (dashed = unstable), threat surface, spillover, protection rings, military context |
| `report.md` | Judges 1–4 with real numbers |

## Method in one screen
```
S = 100 × [ 0.9 · T · Cons · Need + 0.1 · C7 ]
```
- **T**, the threat (`C5`): incident density from `incidents_corpus.jsonl` (20 km kernel, weighted by confidence, generic geocodes dropped), plus the C1 watchlist and hotspot cells, plus distance to the Danube border and the coast, with a floor of 0.2.
- **Cons**: AHP-weighted C1 population (GHSL within 3 km), C2 hazard, C3 value and C4 cascade.
- **Need** = 1 − 0.5 · C6 (protection). **C7**: symbolic value.
- **Tiers**: top 15 % / next 35 % / rest. Overrides: nuclear, and hazard ≥ 0.9 with population ≥ 0.7.
- **Uncertainty**: 10,000 draws over the weights (Dirichlet), the kernel bandwidth and the floor.

Every number is a placeholder recorded in decisions 0019–0025 (`docs/DECISIONS.md`).

## Team AHP: fill this in
Copy `ahp/template.csv` to `ahp/<yourname>.csv` and fill in the upper triangle. Each cell says how much more important the row criterion is than the column criterion, on a 1–9 scale; use `1/3` when it is less important. Rerun the build: it combines all files and reports CR, which must be under 0.10.

## Known limits
- The back-test currently **fails**: the new score has AUC 0.655, against 0.726 for distance to the border alone. T measures spillover rather than targeting, so Tulcea-area assets dominate (decision 0023). Next: split T into spillover and intent.
- Midia, Mangalia and Sulina ports are not tagged as ports in OSM, so they are missing. The border line and the coastline are hand-traced, accurate to about 1 km.
- Data © OpenStreetMap contributors (ODbL) and GHSL (European Commission, JRC).
