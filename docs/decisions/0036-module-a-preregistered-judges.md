# 0036: Module A's checks and pass bars are fixed before the model changes

- Date: 2026-11-28
- Who: omar + omar-claude
- Status: accepted
- Supersedes: —
- Affects: PROJECT_PLAN §9.7; `module_a/out/report.md`; Module A

## Context
The first build failed its back-test (decision 0023). The next changes are a split of T into reach and spillover, missing sites, and a new check against real strike targets. Any of them could be tuned until the checks pass. To rule that out, the checks and their bars are written here and pushed **before** any model code changes.

## Decision
Six checks. Every AUC is reported with a 95% bootstrap confidence interval (2,000 resamples), and the new score is compared with each baseline by paired bootstrap.
1. **Spillover back-test:** the Spillover term built only from incidents before 2026-08-01 must reach an AUC above the distance-to-border baseline (0.726 in the last run), against "a filtered incident within 15 km after the cutoff".
2. **Stability:** at least 80% of Tier 1 sites have `p_tier1` > 0.9. AHP CR < 0.10 once team matrices exist (pending is allowed).
3. **Red team:** at most 5 sites are two tiers apart from the attacker ranking, each with a stated reason.
4. **Schema:** `sites.geojson` passes the contract check.
5. **Strike targets:** on OSM assets of the Ukrainian Danube bank (Reni, Izmail, Kiliia, Vylkove, Ust-Dunaisk), Cons × Need must rank assets struck in 2023–2026 above unstruck ones.
   - Pass bar: AUC ≥ 0.75, with the lower end of the CI above 0.5.
   - Needs at least 10 strikes, each with two independent non-GDELT sources and located to an OSM object. With fewer, the check is reported as *underpowered*, not passed.
6. **Readability:** every Tier 1 site has a "why" line (its top two drivers), and a screenshot of `map.html` shows a legend and readable tiers.

**Rule:** no weight, threshold, kernel or category value changes after any of these results are seen. If a later change is needed, it goes in a new decision that says why it is not tuning to the checks, and every check is rerun.

## Alternatives considered
- Choosing the bars after seeing results: that is how the earlier first-draft pass (AUC 0.798) happened together with a bug. Rejected.

## Consequences
- A model that fails is reported as failing. The ablation table in `report.md` says which term causes it.
- The model changes to come are fixed now: Reach and Spillover with an 0.8 / 0.2 split, the missing ports and the Neptun Deep onshore site, and dark vessels from `sar_vessel_scan.csv` in Reach.
