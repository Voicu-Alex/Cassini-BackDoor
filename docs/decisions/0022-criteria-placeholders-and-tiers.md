# 0022: Placeholder values for C1–C7, the tier cut-offs and the ring radii

- Date: 2026-11-28
- Who: omar + omar-claude
- Status: accepted (all values are placeholders)
- Supersedes: —
- Affects: PROJECT_PLAN §9.4; CONTRACTS `sites.geojson` (`C`, `tier`, `ring_m`); Modules A, D, E

## Context
Plan §9.4 names the criteria but gives values only for part of C2. Everything below is a placeholder, chosen so the pipeline runs end to end. Each one is a single table in `module_a/build.py`.

## Decision
- **C1 population:** GHSL 2025 (100 m) within 3 km of the site polygon, scaled as `log(1 + pop) / log(1 + max)`.
- **C2 hazard:** the plan §9.4 values (nuclear 1.0, refinery and fuel 0.9, gas 0.7, substation 0.5), plus port 0.6, thermal plant 0.7, water treatment 0.4, bridge and wastewater 0.3, hospital, wind and border 0.2, solar 0.1.
- **C3 economic value:** 0.5 × a value per category + 0.5 × the site's area percentile among all sites.
- **C4 cascade:** a value per category. Substations at 400 kV or more get 0.8, at 220 kV 0.6. Named overrides: Cernavodă 1.0, Petromidia 1.0, Port Constanța 1.0, Oil Terminal 0.8, Fântânele-Cogealac 0.6. The reason is regional dependence: the only nuclear plant, the only large refinery, the main port.
- **C6 protection:** 0.5 for the nuclear plant (public armed guard), 0 for everything else. A first version also gave 0.5 to anything within 1 km of a military area. That was dropped before the results were read, because a nearby barracks does not stop a drone, and the rule halved the score of Port Constanța and Petromidia.
- **C7 symbolic value:**
  - nuclear 1.0
  - port and refinery 0.5
  - bridge, hospital and border 0.3
  - anything else 0.1
  - named overrides: Cernavodă 1.0, Port Constanța 0.9 (EU grain corridor), Petromidia 0.6, Isaccea 0.6 (border crossing opposite Izmail)
- **Tiers:** the 70 / 40 cut-offs of the additive score don't fit the new score's range. Tier 1 is the top 15 % of the base-run score and Tier 2 the next 35 % (first run: S ≥ 26.3, S ≥ 20.5). The cut-offs are then held fixed in the Monte Carlo. The overrides of decision 0019 apply on top.
- **ring_m:** Tier 1 5000 m, Tier 2 3000 m, Tier 3 1000 m (plan §9.6 says 3–5 km for Tiers 1–2).

## Alternatives considered
- Fixed absolute cut-offs for the new score: they would have to be guessed. Quantiles keep the tier sizes stable while the formula changes.

## Consequences
- Tier sizes are set by policy (15 % / 35 % / 50 %), not by the data.
- The named overrides are judgement calls, recorded here so a teammate can challenge them.
