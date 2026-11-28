# 0023: The threat term T is a smooth surface from incidents, C1 cells and distance to the border

- Date: 2026-11-28
- Who: omar + omar-claude
- Status: accepted (weights and bandwidths are placeholders)
- Supersedes: —
- Affects: PROJECT_PLAN §9.4 (C5), §9.5, §9.7; CONTRACTS `sites.geojson` `C5`, `spillover.geojson` `T`; Modules A, E

## Context
`Machine Learning/data/processed/incidents_corpus.jsonl` holds 77 drone, vessel-attack and sabotage records in the box 43.5–45.8 N, 27.0–30.3 E for 2025-11-29 to 2026-11-15. All of them come from GDELT events, with low or medium confidence. They are geocoded to a town ("Tulcea, Tulcea, Romania"), never to a site, and some carry news codings that are not drone events ("small-arms fighting @ Tulcea"). The data can say "this area is under threat", not "this refinery was hit".

## Decision
`T = floor + (1 − floor) × raw / max(raw)`, with floor = 0.2, where
`raw = 0.5 · KDE_incidents + 0.15 · watchlist + 0.15 · hotspots + 0.2 · max(border, 0.6 · coast)`.
- **KDE:**
  - A Gaussian kernel, bandwidth 20 km. GDELT puts county-level news at the town centre, which is why it's this wide.
  - Weights: confidence high 1.0, medium 0.6, low 0.3.
  - Records geocoded to a generic placeholder are dropped: "Danube River, Romania (general)", "Danube, Romania (general)", "Danube Delta, Romania (general)", "(unresolved)". 64 records remain: 41 before the back-test cutoff and 23 after.
- **Watchlist and hotspots:** the highest `expected_hit_rate` (incident and drone targets) and `hotspot_score / 100` of nearby C1 cells, with a kernel of at least 30 km because an H3 res-4 cell is about 22 km across.
- **Border and coast:** `exp(−d / 30 km)`, measured to a hand-traced Danube/Chilia border line and coastline (shortcut, accurate to about 1 km). Sea approach counts at 0.6 of the border.
- **Monte Carlo:** bandwidth ~ U(12, 30) km and floor ~ U(0.1, 0.3) are drawn together with the weights.
- **Back-test:** T is built only from incidents before 2026-08-01. The C1 cells are left out because they were computed from the whole year.

## Alternatives considered
- "Was this site hit?" as a binary label: impossible with town-level geocoding.
- Kernel 15 km and a 15 km kernel on the C1 cells (first draft): changed before the final run for the reasons above. The first draft gave a back-test AUC of 0.798. It is not reported as a result: two other choices changed at the same time (C6, decision 0022), and a filter bug kept the generic placeholder records in.

## Consequences
- **Back-test result, reported as it came out:** new score 0.655, distance to the border alone 0.726, T alone 0.690, additive score 0.528. The new score **fails** judge 1. The label is "an incident near the site", so it rewards location only. The consequence term pulls toward big assets far from the border (Constanța), which the label doesn't count.
- **Judge 3 (red team) shows the deeper problem:** T measures where drones *come down*, which is mostly spillover from attacks on Izmail and Reni. It does not measure where an attacker *aims*. Tulcea and Isaccea substations and a wastewater plant end up Tier 1 mainly because of T. This is the next decision for Module A: split T into spillover exposure and targeting intent.
