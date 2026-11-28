# 0025: Module A tooling: one script, its own venv, no GDAL stack

- Date: 2026-11-28
- Who: omar + omar-claude
- Status: accepted, basemap line superseded by 0026
- Supersedes: —
- Affects: PROJECT_PLAN §9.8, §9.9; CONTRACTS entry points; Module A

## Context
Plan §9.8 lists geopandas, rasterio and osmnx. On Windows these pull in GDAL, and the analysis needs only a few vector operations and one raster read.

## Decision
- Everything is one script, `module_a/build.py`, with dependencies in `module_a/requirements.txt`: numpy, scipy, shapely, pyproj, h3, folium, requests, tifffile and imagecodecs.
- A venv in `module_a/.venv` (git-ignored) keeps it apart from the C1 environment.
- Overpass is queried directly with `requests`, and GHSL is read with `tifffile`.
- Raw downloads are cached in `module_a/raw/` (git-ignored). Outputs in `module_a/out/` are committed: `sites.geojson`, `spillover.geojson`, `report.md` and `map.html`.
- Uncertainty runs use a fixed seed (42), so the outputs are reproducible for the same raw data.
- The map uses OpenStreetMap tiles. CartoDB tiles now need an API key. (Superseded by 0026.)
- Unstable sites (0.1 ≤ p_tier1 ≤ 0.9) get a dashed outline and a light fill. Folium has no hatch fill, so this replaces the hatching that plan §9.5 asks for.
- The incident corpus is read from `incidents_corpus.jsonl`, the same records as the parquet file, so pyarrow isn't needed.

## Alternatives considered
- geopandas, rasterio and osmnx (plan §9.8): fine on Linux, but heavier to install on teammates' Windows laptops for the same result.

## Consequences
- A rebuild needs network access the first time: Overpass, which can be busy and is retried with backoff, and the 37 MB GHSL tile.
- The OSM-derived outputs carry the ODbL attribution requirement.
