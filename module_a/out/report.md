# Module A run report

Pass bars pre-registered in decision 0036. AUCs carry 95% bootstrap CIs (2,000 resamples of sites).

Sites: 229. Tier thresholds (85th / 50th percentile of the base score): 36.7 / 26.8. Tiers: T1=47, T2=69, T3=113.

**Checks:** 1: PASS · 2: PASS · 3: PASS · 4: PASS · 5: PENDING/UNDERPOWERED · 6: PASS

## Judge 1: Spillover back-test

Spillover built from 41 incidents before 2026-08-01; label = a filtered incident after the cutoff within 15 km (23 incidents, 43 of 229 sites positive).

| Ranking | AUC [95% CI] | Spillover minus this [95% CI] |
|---|---|---|
| Spillover (pre-cutoff incidents) | 0.764 [0.665, 0.854] |  |
| distance to border only | 0.702 [0.581, 0.811] | -0.005 to +0.129 |
| full site score (info; Reach uses whole-year C1 cells) | 0.712 [0.622, 0.796] | -0.048 to +0.150 |

**PASS** (bar: Spillover AUC above distance-to-border). The paired CI of the difference includes 0, so the edge is not significant.

## Judge 2: stability and consistency

Tier 1 sites with p_tier1 > 0.9: 85% (**PASS**, bar 80%).

AHP: no team matrix filled in yet (module_a/ahp/). **PENDING**; placeholder weights.
Weights C1-C4: 0.333, 0.267, 0.200, 0.200

## Judge 3: red team

Attacker ranking = payoff (0.4 hazard + 0.3 value + 0.3 symbolic) x exp(-distance to the border or coast / 40 km). Sites two tiers apart: 3 (**PASS**, bar 5).

| Site | Category | Our tier | Attacker tier | Why |
|---|---|---|---|---|
| S-045 fuel storage near Ștefan cel Mare | fuel_storage | 1 | 3 | override (nuclear or hazard+population) |
| S-076 Spitalul Judetean Tulcea | hospital | 1 | 3 | we rank it higher (population 0.86, symbolic 0.30); attacker payoff only 0.27 |
| S-191 wastewater plant near Tudor Vladimirescu | wastewater_plant | 1 | 3 | we rank it higher (population 0.85, spillover 0.99); attacker payoff only 0.28 |

## Judge 4: schema

sites.geojson passed the contract check in build.py `validate()` (**PASS**).

## Judge 5: strike targets

**NOT RUN**: module_a/ref/ukraine_danube_strikes.csv is missing.

## Judge 6: readability

Tier 1 sites without a 'why' line: 0 (**PASS** for the data half). The map half is checked on a screenshot of map.html.

## Ablation: what drives the ranking

Each row drops one term and re-tiers by the same quantile rule.

| Dropped | Sites changing tier | Red-team disagreements | Full-score AUC vs post-cutoff incidents |
|---|---|---|---|
| reach | 66 | 12 | 0.760 |
| spillover | 16 | 3 | 0.695 |
| population | 45 | 1 | 0.729 |
| hazard | 34 | 4 | 0.719 |
| value | 20 | 3 | 0.703 |
| cascade | 20 | 3 | 0.707 |
| protection | 0 | 3 | 0.711 |
| symbolic | 18 | 3 | 0.725 |

## Top 20

| Rank | Site | Category | Score | Tier | p_tier1 | Rank 5-95% | Why |
|---|---|---|---|---|---|---|---|
| 1 | S-111 port near Tudor Vladimirescu | port | 75.8 | 1 | 1.00 | 1-1 | cascade 0.80, value 0.90 |
| 2 | S-089 Port Tulcea Aval | port | 73.6 | 1 | 1.00 | 2-2 | cascade 0.80, value 0.89 |
| 3 | S-088 PA2 Navrom Delta | port | 71.0 | 1 | 1.00 | 3-3 | cascade 0.80, symbolic 0.50 |
| 4 | S-093 Portul Isaccea | port | 65.7 | 1 | 1.00 | 4-4 | cascade 0.80, value 0.82 |
| 5 | S-046 gas facility near Isaccea | gas_facility | 59.8 | 1 | 1.00 | 5-6 | symbolic 0.60, hazard 0.70 |
| 6 | S-122 Isaccea | substation | 57.8 | 1 | 1.00 | 5-6 | cascade 0.80, symbolic 0.60 |
| 7 | S-161 Tulcea Vest | substation | 55.1 | 1 | 1.00 | 6-7 | cascade 0.80, value 0.57 |
| 8 | S-178 substation near Tulcea | substation | 50.5 | 1 | 1.00 | 8-13 | population 0.85, spillover 0.97 |
| 9 | S-090 Portul Constanța | port | 50.4 | 1 | 1.00 | 8-15 | symbolic 0.90, cascade 1.00 |
| 10 | S-177 substation near Tudor Vladimirescu | substation | 50.2 | 1 | 1.00 | 8-15 | population 0.84, spillover 0.99 |
| 11 | S-160 Tulcea Est | substation | 49.4 | 1 | 1.00 | 10-16 | population 0.83, spillover 0.98 |
| 12 | S-176 substation near Tudor Vladimirescu | substation | 49.1 | 1 | 1.00 | 10-19 | population 0.82, hazard 0.50 |
| 13 | S-123 Isaccea-Oraș | substation | 47.8 | 1 | 1.00 | 11-19 | symbolic 0.60, reach 0.94 |
| 14 | S-076 Spitalul Judetean Tulcea | hospital | 47.4 | 1 | 1.00 | 10-22 | population 0.86, symbolic 0.30 |
| 15 | S-091 Portul Constanța Sud - Agigea | port | 46.5 | 1 | 1.00 | 9-18 | symbolic 0.90, cascade 1.00 |
| 16 | S-029 Depozit Nord 1 Oil Terminal | fuel_storage | 45.6 | 1 | 1.00 | 11-19 | hazard 0.90, symbolic 0.50 |
| 17 | S-031 Secția Platforma Port 3 Oil Terminal | fuel_storage | 45.4 | 1 | 1.00 | 11-19 | hazard 0.90, symbolic 0.50 |
| 18 | S-110 port near Sulina | port | 44.9 | 1 | 1.00 | 11-21 | cascade 0.80, value 0.88 |
| 19 | S-191 wastewater plant near Tudor Vladimirescu | wastewater_plant | 44.6 | 1 | 0.99 | 13-29 | population 0.85, spillover 0.99 |
| 20 | S-114 Rompetrol Rafinare | refinery | 43.9 | 1 | 1.00 | 14-23 | hazard 0.90, symbolic 0.50 |
