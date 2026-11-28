# 0026: The Module A map uses CARTO light and Esri imagery tiles, not OSM's tile servers

- Date: 2026-11-28
- Who: omar + omar-claude
- Status: accepted, CARTO line superseded by 0027
- Supersedes: 0025 (the basemap line only)
- Affects: `module_a/out/map.html`; Module A (and Module E if it reuses the map)

## Context
Decision 0025 switched the map to OpenStreetMap's own tile servers. Opened from disk (`file://`), the page sends no Referer header, and tile.openstreetmap.org answers every tile with "403 Access blocked" under its usage policy. Omar saw a map of error tiles.

## Decision
The basemap is CARTO "light_all", with Esri World Imagery as a second basemap in the layer control, which is useful for checking site polygons by eye. Both work from `file://`. The attributions are on the map.

## Alternatives considered
- Serving the map over a local HTTP server so a Referer is sent: it still leans on the OSM volunteer servers, and it is one more step for every teammate.
- Mapbox, or CARTO with an API key: needs a key, which nobody has.

## Consequences
- CARTO and Esri basemaps are free for light, non-commercial use. A commercial product would need its own tile plan.
- The site data is still OSM-derived and keeps the ODbL credit.
