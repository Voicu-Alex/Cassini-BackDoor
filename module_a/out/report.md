# Module A run report

Sites: 177. Tier thresholds (85th / 50th percentile of the base score): 26.2 / 20.5. Tiers: T1=38, T2=52, T3=87.
## Judge 1: time-split back-test

T built from 41 incidents before 2026-08-01; label = a filtered incident after the cutoff within 15 km (23 incidents, 35 of 177 sites positive). C1 watchlist and hotspot cells are left out of T here, because they were built from the whole year.

| Ranking | AUC |
|---|---|
| new score (T x Cons) | 0.655 |
| additive §9.4 score | 0.528 |
| distance to border only | 0.726 |
| T alone (pre-cutoff) | 0.690 |

**FAIL**: the new score does not beat both baselines. The label measures where incidents happen, not what they would damage; the consequence term is not meant to predict location, so a gap between 'T alone' and the new score is expected.
## Judge 2: stability and consistency

Tier 1 sites with p_tier1 > 0.9: 87% (PASS, target 80%).

AHP: no team matrix filled in yet (module_a/ahp/). PENDING; placeholder weights from plan §9.4 are used.
Weights C1-C4: 0.333, 0.267, 0.200, 0.200
## Judge 3: red team

Attacker ranking = payoff (0.4 hazard + 0.3 value + 0.3 symbolic) x exp(-distance to the border or coast / 40 km). Sites two tiers apart: 9.

| Site | Category | Our tier | Attacker tier | Why |
|---|---|---|---|---|
| S-046 fuel storage near Ștefan cel Mare | fuel_storage | 1 | 3 | override (nuclear or hazard+population) |
| S-060 Leprozeria Tichilești | hospital | 1 | 3 | we rank it higher: T=0.66, population C1=0.46, cascade C4=0.50; attacker payoff only 0.31 at 7 km from launch areas |
| S-134 Trestenic | substation | 1 | 3 | we rank it higher: T=0.68, population C1=0.48, cascade C4=0.40; attacker payoff only 0.31 at 17 km from launch areas |
| S-135 Tulcea Est | substation | 1 | 3 | we rank it higher: T=0.99, population C1=0.83, cascade C4=0.40; attacker payoff only 0.34 at 8 km from launch areas |
| S-151 substation near Tudor Vladimirescu | substation | 1 | 3 | we rank it higher: T=0.99, population C1=0.82, cascade C4=0.40; attacker payoff only 0.32 at 6 km from launch areas |
| S-152 substation near Tudor Vladimirescu | substation | 1 | 3 | we rank it higher: T=1.00, population C1=0.84, cascade C4=0.40; attacker payoff only 0.32 at 6 km from launch areas |
| S-154 substation near Valea Nucarilor | substation | 1 | 3 | we rank it higher: T=0.73, population C1=0.40, cascade C4=0.40; attacker payoff only 0.34 at 21 km from launch areas |
| S-155 substation near Valea Nucarilor | substation | 1 | 3 | we rank it higher: T=0.71, population C1=0.40, cascade C4=0.40; attacker payoff only 0.34 at 23 km from launch areas |
| S-170 wastewater plant near Tudor Vladimirescu | wastewater_plant | 1 | 3 | we rank it higher: T=1.00, population C1=0.85, cascade C4=0.20; attacker payoff only 0.30 at 6 km from launch areas |

## Judge 4: schema

sites.geojson passed the contract check in build.py `validate()`.

## Top 15

| Rank | Site | Category | Score | Tier | p_tier1 | Rank 5-95% |
|---|---|---|---|---|---|---|
| 1 | S-084 Port Tulcea Aval | port | 71.4 | 1 | 1.00 | 1-1 |
| 2 | S-086 Portul Isaccea | port | 57.2 | 1 | 1.00 | 2-8 |
| 3 | S-136 Tulcea Vest | substation | 56.4 | 1 | 1.00 | 2-5 |
| 4 | S-047 gas facility near Isaccea | gas_facility | 54.0 | 1 | 1.00 | 3-9 |
| 5 | S-097 Isaccea | substation | 51.6 | 1 | 1.00 | 4-10 |
| 6 | S-153 substation near Tulcea | substation | 51.4 | 1 | 1.00 | 4-7 |
| 7 | S-135 Tulcea Est | substation | 51.3 | 1 | 1.00 | 3-8 |
| 8 | S-152 substation near Tudor Vladimirescu | substation | 50.9 | 1 | 1.00 | 4-8 |
| 9 | S-151 substation near Tudor Vladimirescu | substation | 49.5 | 1 | 1.00 | 6-9 |
| 10 | S-170 wastewater plant near Tudor Vladimirescu | wastewater_plant | 46.0 | 1 | 1.00 | 7-11 |
| 11 | S-098 Isaccea-Oraș | substation | 42.5 | 1 | 1.00 | 10-12 |
| 12 | S-085 Portul Constanța | port | 37.9 | 1 | 1.00 | 11-14 |
| 13 | S-006 border crossing near Isaccea | border_crossing | 34.7 | 1 | 0.99 | 12-17 |
| 14 | S-029 Depozit Nord 1 Oil Terminal | fuel_storage | 34.1 | 1 | 1.00 | 13-16 |
| 15 | S-090 Centrala Fotovoltaica Isaccea | solar_farm | 33.8 | 1 | 0.96 | 12-23 |
