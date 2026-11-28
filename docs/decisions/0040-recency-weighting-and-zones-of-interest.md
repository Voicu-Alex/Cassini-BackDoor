# 0040: Recent incidents count more, and sites near a recent incident are flagged as zones of interest

- Date: 2026-11-28
- Who: omar + omar-claude
- Status: accepted (half-life, window and radius are placeholders)
- Supersedes: — (extends 0037)
- Affects: PROJECT_PLAN §9.4; CONTRACTS hop 9 and `zones_of_interest.geojson` (proposed, open point 15); Modules A, E

## Context
In 0037's Spillover term, an incident from a year ago weighs as much as one from last week. Omar proposed that a recent attack should raise risk more, and that sites near a recent attack should be flagged. Agreed on 2026-11-28. This changes the model after checks 1–4 and 6 had been seen, so under 0036 every check is rerun and reported whichever way it falls.

## Decision
1. **Recency weighting:**
   - Each incident's weight in Spillover is its confidence weight × `0.5 ^ (age_days / 60)`, a 60-day half-life.
   - Age is measured from the data end date, 2026-11-27, the end of the C1 run.
   - In the back-test (check 1) it is measured from the cutoff, 2026-08-01, so no information from after the cutoff leaks in.
2. **Zone of interest flag:**
   - A site is flagged when a filtered incident lies within 15 km of its centroid in the 30 days up to the data end date.
   - The flag **does not change the score or the tier.** The tier is the long-term "how bad would a hit be". The flag is the short-term "something is happening nearby".
   - Flagged sites go to `module_a/out/zones_of_interest.geojson` and are shown as a map layer. Module E could use the flag to raise alert sensitivity at those sites; that is its owner's decision (CONTRACTS open point 15).

## Alternatives considered
- Feeding the flag into the tier: every new report would reshuffle the ranking, and the map would echo the news. Rejected.
- A shorter half-life (30 days): with about 64 usable incidents a year, the Spillover surface would rest on a handful of points.

## Consequences
- Incidents are geocoded to towns (0023), so the flag means "near a town where something was reported", not "near this site".
- 60 days, 30 days and 15 km are placeholders.
