# 0049: Placement tooling: matplotlib for the curve, a separate script and report

- Date: 2026-11-28
- Who: omar + omar-claude
- Status: accepted
- Supersedes: —
- Affects: PROJECT_PLAN §9.6, §9.9; `module_a/requirements.txt`; Module A

## Context
Plan §9.6 asks for a chart of coverage against the number of nodes. Placement also produces numbers that belong next to the judge results (the localisation shares, the 500 m case, Tier 3), but `out/report.md` and `out/map.html` are written by `build.py`, which another session was editing at the same time.

## Decision
- `matplotlib` is added to `module_a/requirements.txt` to write `out/coverage_curve.png`. It doesn't need GDAL, so decision 0025 still holds.
- Placement lives in its own script, `module_a/place_nodes.py`. It imports helpers from `build.py` without changing them, and writes `out/nodes_plan.geojson`, `out/coverage_curve.png`, `out/nodes_report.md` and `out/nodes_preview.html`.
- The nodes layer goes into `map.html`, and the report into `report.md`, later, once that work is committed.

## Alternatives considered
- A hand-written SVG: no dependency, but more code, and the plan asks for a PNG.
- Writing into `report.md` and `map.html` now: would conflict with the concurrent map work.

## Consequences
- Two scripts to run, in order: `build.py`, then `place_nodes.py`.
