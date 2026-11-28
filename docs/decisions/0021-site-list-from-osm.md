# 0021: The site list is extracted from OSM, with 14 categories

- Date: 2026-11-28
- Who: omar + omar-claude
- Status: accepted
- Supersedes: —
- Affects: PROJECT_PLAN §9.2, §9.3; CONTRACTS `sites.geojson`, `SiteCategory`, open point 12; Modules A, D, E

## Context
Plan §9.2 gave a candidate list to verify. Building from raw data means one Overpass query over Constanța and Tulcea counties (query in `module_a/build.py`), fetched on 2026-11-28.

## Decision
- **Categories (closes open point 12 for `sites.geojson`):** nuclear_plant, refinery, fuel_storage, gas_facility, thermal_plant, wind_farm, solar_farm, substation, port, bridge, water_treatment, wastewater_plant, hospital, border_crossing.
- **Mapping, from OSM tags to a category:** in `category()` in `build.py`. One deliberate correction: "Parc Eolian Babadag II" is tagged `plant:source=gas` in OSM, and the name decides instead.
- **Tank farms:** a cluster of 5 or more non-water storage tanks within 150 m becomes one fuel_storage site. A tank farm inside the refinery is part of the refinery.
- **Merging:** geometries of one category that touch are merged into one site, which takes the name of its largest part.
- **Dropped as too small (shortcut):**
  - solar under 10 ha
  - wastewater under 1 ha
  - water treatment under 0.5 ha
  - gas facilities under 1 ha
  - bridges under 300 m
  - substations under 110 kV
  - water pumping stations (only treatment plants and sources are kept)
- **Military:** `landuse=military`, military airfields and anything with "militar" in its name are a context layer only, never in `sites.geojson`. This includes the Mihail Kogălniceanu base (plan §9.2). Sites whose centre lies inside a military area are dropped.
- **Geometry:** the contract requires a `Polygon`.
  - Points (hospital nodes, border posts) are buffered by 50 m.
  - Bridge lines are buffered by 30 m.
  - Multipart sites are replaced by their convex hull (shortcut).
- **Names:** OSM `name`, or `<category> near <nearest OSM village>`.

## Alternatives considered
- Keeping the hand list of §9.2: rejected, because the plan says to verify against OSM rather than rely on memory.
- Every individual storage tank as a site: hundreds of near-duplicate sites, so rejected.

## Consequences
- The first run gives 177 sites. Small assets below the thresholds are not ranked at all.
- Known gaps to check by hand: Midia, Mangalia and Sulina ports are not tagged as ports in OSM, so they are missing. Some Port Constanța zones (for example "Zona A (Project Cargo)") stay separate from the main port polygon.
- `site_id` is not stable across OSM updates (CONTRACTS note).
- The convex hull overstates the area of sparse wind farms.
