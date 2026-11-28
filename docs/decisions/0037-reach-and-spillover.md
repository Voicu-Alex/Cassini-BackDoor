# 0037: The threat term is split into Reach and Spillover

- Date: 2026-11-28
- Who: omar + omar-claude
- Status: accepted (weights are placeholders)
- Supersedes: 0019 (the T term), 0023 (the composition of T and the back-test label)
- Affects: PROJECT_PLAN §9.4, §9.7; CONTRACTS `sites.geojson` `C5`, `spillover.geojson` `T`; Modules A, E

## Context
Decision 0023's T mixed two things: how easily a drone gets to a site, and where drones aimed at Ukraine have been coming down. The second dominated, so Tulcea-area assets ranked above Petromidia and Port Constanța (red-team check, `report.md`). Agreed with Omar on 2026-11-28 and pre-registered in 0036. Written before the model was rerun.

## Decision
- **Reach**, from 0 to 1 after dividing by the maximum:
  `0.4 · max(border, 0.6 · coast) + 0.2 · watchlist + 0.2 · hotspots + 0.2 · dark_vessels`
  - border and coast: `exp(−d / 30 km)` (as in 0023)
  - watchlist and hotspots: the C1 cells (as in 0023)
  - dark vessels: Sentinel-1 detections in `sar_vessel_scan.csv` with `ais_checked` true and `ais_matched` false, kernel ≥ 30 km. A ship with its AIS off is a possible launch platform at sea.
- **Spillover**, from 0 to 1 after dividing by the maximum: the incident KDE of 0023, unchanged (20 km kernel, confidence weights, generic geocodes dropped).
- **T** (still stored in `C5`) = `floor + (1 − floor) · c / max(c)`, with `c = 0.8 · Reach + 0.2 · Spillover` and floor 0.2. The score formula of 0019 is unchanged.
- `spillover.geojson` uses Spillover alone. Its field `T` now holds the Spillover term.
- **Back-test (check 1)** tests Spillover alone: built from incidents before 2026-08-01, scored against incidents after. The C1 cells are no longer part of what is tested, so the leakage of 0023 goes away.

## Alternatives considered
- Dropping incidents from the site score entirely: they are still the only evidence that drones physically reach an area, so they keep 20%.
- Equal weights for the Reach parts: the border and coast are the only parts with full coverage, while the C1 cells and dark-vessel scans cover a few areas. So they get the largest share.

## Consequences
- 0.8 / 0.2 and 0.4 / 0.2 / 0.2 / 0.2 are placeholders, fixed before results were seen (0036).
- Areas the C1 scan labels "(control)" are excluded from the dark-vessel term, because C1 scans them as a normal baseline. This was decided before the first run (0036). In the committed scan, the only dark detections near Romania are 3 at the Constanța anchorage, a control area. So today the dark-vessel term is about 0 for every Romanian site, and Reach comes from the border and coast term and the C1 cells. The term starts to count once C1 scans a non-control area near Romania.
