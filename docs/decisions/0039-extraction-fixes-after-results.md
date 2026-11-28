# 0039: Two site-extraction fixes, made after the checks had been run

- Date: 2026-11-28
- Who: omar + omar-claude
- Status: accepted
- Supersedes: — (corrects the implementation of 0021)
- Affects: `sites.geojson`, `report.md`; Module A

## Context
Decision 0036 forbids changing weights, thresholds, kernels or category values after the checks have been seen, unless a new decision explains why the change is not tuning. Both fixes below were made after seeing check results, so each is reported here with the results before and after.

## Decision
1. **Relations were silently dropped (a bug since the first build).**
   - The Overpass queries used `out tags geom`, and that output mode leaves out relation members. Every site mapped as an OSM relation got no geometry and was discarded. Lost that way: the Petromidia refinery relation, Portul Constanța Sud – Agigea, Portul Midia, and all wind-farm relations.
   - Fix: `out body geom`.
   - It was found because Portul Midia (decision 0038) was missing from the output, not because of a check result.
2. **District-heating substations.**
   - The refetch done for fix 1 used the build's own query, which includes `industrial=heating_station`. The first build's cache came from a hand-written query without it. So about 160 small "punct termic" boiler houses appeared as `thermal_plant` sites, 165 thermal plants in total.
   - Fix: thermal plants must be at least 1 ha, the same kind of size floor 0021 uses for gas facilities and wastewater plants. That keeps the CETs (the big combined heat-and-power plants) and returns the site list to what 0021 intended.

## Results before and after (same model, decision 0037)
| Run | Sites | Check 1 | Check 2 | Check 3 | Check 6 |
|---|---|---|---|---|---|
| Relations missing, no heating stations | 192 | FAIL (0.704 vs 0.717) | PASS 83% | FAIL (6) | PASS |
| Fix 1 only (relations + ~160 heating stations) | 391 | FAIL (0.698 vs 0.743) | FAIL | FAIL (14) | FAIL |
| Fix 1 + fix 2 (final) | 229 | PASS (0.740 vs 0.702) | PASS 85% | PASS (3) | PASS |

## Alternatives considered
- Keeping the heating stations: they aren't strategic sites, and 0021 never meant to include them.
- Not fixing the relation bug: it removed the region's largest refinery and two ports, so no.

## Consequences
- Check 1 now passes, but the paired 95% CI of the difference with distance to the border (−0.022 to +0.099) includes 0, so the edge is not significant.
- A reader can judge from the table whether fix 2 was tuning. It was decided on what the sites are, not on the check numbers, and it restores the site list 0021 intended. Check 6 also changed: the "why" line now always shows the top two drivers, even where both are below the regional median, so no Tier 1 site has an empty line.
