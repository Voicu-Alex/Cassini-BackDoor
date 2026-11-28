# 0045: Candidate node locations: a 500 m grid within ring + 2 km, on land

- Date: 2026-11-28
- Who: omar + omar-claude
- Status: accepted (shortcut)
- Supersedes: —
- Affects: PROJECT_PLAN §9.6; Module A

## Context
The MCLP needs a finite set of places where a node could go. Module A has no land polygon: build.py's border and coast are hand-traced lines, accurate to about 1 km.

## Decision
- Candidates lie on a 500 m grid (`GRID_M`) within `ring_m` + 2,000 m of a Tier 1/2 site. That lets a node sit outside the ring on the threat side and hear the drone before it crosses.
- Land is the polygon bounded by build.py's `BORDER` (north), `COAST` (east), and lines at 27.0° E and 43.6° N. Shortcut: the Bulgarian border isn't traced.
- Candidates within 1 km of the hand-traced coast are dropped (`COAST_GAP_M`), to absorb the error of the line.
- Candidates whose DEM height is exactly 0 m are dropped: the Copernicus DEM sets the sea to 0, while lakes keep their own level. First run: 328 of 8,271 candidates, let through by the hand-traced coast. Before this rule, one of them had been picked as a node.
- No offshore candidates: no buoys, piers or Neptun Deep platforms.

## Alternatives considered
- An OSM or Sentinel-2 land polygon: more fetching and more code. Worth it if the shortcut causes trouble.
- A 250 m grid: four times the candidates for little gain, since 250 m is small against a 2 km horizon.

## Consequences
- 7,943 candidates in the first run. Delta marsh and lakes count as land. A grid point is a target for a site survey, not a surveyed location.
- Coastal rings over the sea can only be covered from the shore, so the best achievable coverage is 83.5 %, not 100 %.
