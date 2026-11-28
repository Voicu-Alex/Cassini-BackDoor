# 0047: Copernicus DEM GLO-90 from the public AWS bucket

- Date: 2026-11-28
- Who: omar + omar-claude
- Status: accepted
- Supersedes: —
- Affects: PROJECT_PLAN §9.6; Module A

## Context
Line of sight needs a terrain model. Plan §9.3 names Copernicus DEM GLO-30. The DEM is published as public 1° × 1° Cloud-Optimised GeoTIFF tiles on AWS (`copernicus-dem-30m`, `copernicus-dem-90m`), with no login needed.

## Decision
- `module_a/place_nodes.py` downloads the GLO-90 tiles it needs into `module_a/raw/dem/` (git-ignored) on the first run, and reads them with `tifffile`. First run: 8 tiles, 32 MB, because the Tier 3 rings are included for the count in decision 0044.
- A tile the bucket doesn't have (403 or 404: open sea) reads as 0 m.
- Heights are metres above the EGM2008 geoid.

## Alternatives considered
- GLO-30: about 35 MB per tile, roughly 8 times larger. Over a 2 km path, 90 m cells catch every hill that matters in Dobrogea, but would miss a single embankment. It's the upgrade if line of sight turns out to matter.
- A download from Copernicus Data Space: needs the CDSE credentials, which only C1 holds.
- Flat terrain with no DEM: kept only as a comparison line in the report.

## Consequences
- Every output carries the attribution: "© DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018, provided under COPERNICUS by the European Union and ESA".
