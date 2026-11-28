# 0027: The light basemap is Esri World Light Gray, because CARTO needs an API key

- Date: 2026-11-28
- Who: omar + omar-claude
- Status: accepted
- Supersedes: 0026 (the CARTO line only)
- Affects: `module_a/out/map.html`; Module A

## Context
Decision 0026 used CARTO "light_all". Without an API key, CARTO now serves every tile as an "API KEY REQUIRED" watermark. A curl check returned HTTP 200 with an image, so the watermark went unnoticed until Omar opened the map. Tiles are now checked by looking at the image, not at the status code.

## Decision
- The light basemap is Esri World Light Gray Base, with Esri World Light Gray Reference as a "Place names" overlay.
- Esri World Imagery stays as the satellite option.
- None of them needs a key, and all work from `file://`.

## Alternatives considered
- CARTO's free API key, sent by email: it works, but adds a key every teammate has to set up, and it would sit inside `map.html`.
- OpenStreetMap tiles: refused from `file://` (0026).

## Consequences
- Esri basemaps are free for light, non-commercial use, and the attribution is on the map. A commercial product needs its own tile plan.
