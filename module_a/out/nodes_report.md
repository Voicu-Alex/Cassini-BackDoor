# Module A: acoustic node placement (plan §9.6)

Written by `module_a/place_nodes.py`. Decisions 0041-0053. All numbers are from this run, not rounded up. **The sensor model and the attacks are synthetic** (Module C's physics and node DSP); no field measurement exists yet.

## Our sensor, measured (decision 0052)
P(the node sends a frame in a 1-s window) against slant distance, from synthetic passes through Module C's synthesiser and node DSP (gates 1-2) over its coastal backgrounds (35-55 dB, wind, waves, port hum).

Bins of 250 m, forced never to rise with distance, 0 beyond the last measured bin (no extrapolation). Background alone: 0 frames in 4,800 s. Stress case: the same background 10 dB louder.

| Target, condition | Windows | ≥ 80 % up to | ≥ 50 % up to | Last bin with data |
|---|---|---|---|---|
| shahed, normal | 5280 | 1125 m | 2375 m | 4750 m |
| gerbera, normal | 3840 | 125 m | 625 m | 5250 m |
| multirotor_loaded, normal | 2880 | 0 m | 0 m | 1500 m |
| shahed, loud | 3840 | 625 m | 1125 m | 5250 m |
| gerbera, loud | 2880 | 0 m | 125 m | 5000 m |

Shahed-class, normal, by bin: 0-250 m 1.00; 250-500 m 0.98; 500-750 m 0.90; 750-1000 m 0.88; 1000-1250 m 0.87; 1250-1500 m 0.75; 1500-1750 m 0.71; 1750-2000 m 0.71; 2000-2250 m 0.62; 2250-2500 m 0.60; 2500-2750 m 0.46; 3000-3250 m 1.00; 3250-3500 m 0.70; 3500-3750 m 0.54; 3750-4000 m 0.32; 4000-4250 m 0.18; 4250-4500 m 0.42; 4500-4750 m 0.26

## Red team: can an attack reach a focus site without a confirmed alert? (decision 0053)
24 focus sites (the critical sites and every Tier 1 site within 30 km of the Danube border). Straight attacks from every 10° direction, starting 15 km out at 47 m/s (319 s of flight), at 50, 500, 1000 m, 5 random draws each. Each second each node sends a frame with the measured probability. **Confirmed** = 2 nodes have each sent 4 frames (Module E rule, gate 3 history). Warning = flight time left to the site. Terrain is not in the judge; nor is the alert transport delay (WEAKNESSES W1).

Design sweep (sparse to dense; the first level that passes is kept):

| Planning level | Reach at 500 m altitude | Nodes | Worst site ≥ 60 s | Mean site | N-1 worst | Pass |
|---|---|---|---|---|---|---|
| frame in ≥ 50% of seconds | 2320 m | 199 | 82.4% | 99.3% | - | no |
| frame in ≥ 60% of seconds | 2070 m | 218 | 79.8% | 98.9% | - | no |
| frame in ≥ 70% of seconds | 1810 m | 246 | 81.7% | 98.9% | - | no |
| frame in ≥ 80% of seconds | 1010 m | 435 | 80.9% | 98.8% | - | no |

| Plan | Attacks confirmed ≥ 60 s before impact (all focus sites) |
|---|---|
| Previous method (81 nodes: 2 km disc, 1 node counts), Shahed | **80.7 %** |
| This plan (199 nodes), Shahed-class | **97.5 %** |
| This plan, Shahed-class, coast 10 dB louder | **88.6 %** |
| This plan, Gerbera-class decoy | **86.3 %** |
| This plan, Gerbera-class decoy, coast 10 dB louder | **23.3 %** |

Target: ≥ 95 % per site, and ≥ 90 % with any one node lost (N-1, at 500 m).

Sea-side attacks (the point 3 km out toward the attacker is at sea) can only be heard from the shore; they are reported apart and are not used to pass or fail a site.

| Site | Name | Land-side confirmed ≥ 60 s | Sea-side confirmed ≥ 60 s | Worst land direction, median warning (50 / 500 / 1000 m) | N-1 worst (land) | Pass |
|---|---|---|---|---|---|---|
| S-006 | border crossing near Isaccea | 100.0% | 100.0% (140°) | 147 s / 139 s / 145 s | 100.0% | yes |
| S-029 | Depozit Nord 1 Oil Terminal | 100.0% | 100.0% (20°) | 127 s / 123 s / 122 s | 100.0% | yes |
| S-031 | Secția Platforma Port 3 Oil Terminal | 100.0% | 72.2% (180°) | 203 s / 201 s / 198 s | 100.0% | yes |
| S-046 | gas facility near Isaccea | 100.0% | 100.0% (120°) | 165 s / 163 s / 159 s | 100.0% | yes |
| S-076 | Spitalul Judetean Tulcea | 100.0% | - | 163 s / 162 s / 160 s | 100.0% | yes |
| S-083 | Centrala Nucleară de la Cernavodă | 100.0% | - | 152 s / 150 s / 145 s | 100.0% | yes |
| S-087 | Mila 23 | 100.0% | - | 156 s / 151 s / 153 s | 100.0% | yes |
| S-088 | PA2 Navrom Delta | 100.0% | - | 171 s / 169 s / 167 s | 100.0% | yes |
| S-089 | Port Tulcea Aval | 100.0% | - | 146 s / 146 s / 146 s | 100.0% | yes |
| S-090 | Portul Constanța | 100.0% | 100.0% (160°) | 183 s / 182 s / 180 s | 100.0% | yes |
| S-091 | Portul Constanța Sud - Agigea | 100.0% | 47.0% (200°) | 180 s / 176 s / 177 s | 100.0% | yes |
| S-093 | Portul Isaccea | 100.0% | 100.0% (140°) | 142 s / 140 s / 136 s | 100.0% | yes |
| S-110 | port near Sulina | 82.4% | - | 0 s / 0 s / 0 s | 77.8% | **no** |
| S-111 | port near Tudor Vladimirescu | 100.0% | - | 151 s / 147 s / 147 s | 100.0% | yes |
| S-114 | Rompetrol Rafinare | 100.0% | - | 81 s / 79 s / 75 s | 97.2% | yes |
| S-115 | Centrala Fotovoltaica Isaccea | 100.0% | - | 154 s / 152 s / 151 s | 100.0% | yes |
| S-122 | Isaccea | 100.0% | - | 147 s / 150 s / 147 s | 100.0% | yes |
| S-123 | Isaccea-Oraș | 100.0% | 100.0% (50°) | 155 s / 151 s / 148 s | 100.0% | yes |
| S-160 | Tulcea Est | 100.0% | - | 143 s / 144 s / 144 s | 100.0% | yes |
| S-161 | Tulcea Vest | 100.0% | - | 152 s / 155 s / 152 s | 100.0% | yes |
| S-176 | substation near Tudor Vladimirescu | 100.0% | - | 162 s / 156 s / 154 s | 100.0% | yes |
| S-177 | substation near Tudor Vladimirescu | 100.0% | - | 159 s / 160 s / 161 s | 100.0% | yes |
| S-178 | substation near Tulcea | 100.0% | - | 177 s / 175 s / 172 s | 100.0% | yes |
| S-191 | wastewater plant near Tudor Vladimirescu | 100.0% | - | 168 s / 169 s / 164 s | 100.0% | yes |

**23 of 24 focus sites pass.**

## The plan: 199 nodes in three layers (decisions 0050, 0053)

| Layer | Nodes | Total | Tier-weighted ring weight heard |
|---|---|---|---|
| 1. Detection, greedy to the knee (`detect`) | AC-01 to AC-21 | 21 | 50.8 % |
| 2. Confirmation fill: 2 nodes on every Tier 1 threat-side point and all round the focus sites (`detect`) | AC-22 to AC-165 | 165 | 71.3 % |
| 3. Triangulation of the focus sites, threat side (`locate`) | AC-166 to AC-199 | 199 | 71.6 % |

- Tier 1 threat-side ring points: 636. Heard by ≥ 2: 481 (75.6 %); by ≥ 1: 486. 150 can't be heard from any land candidate (at sea).
- Focus sites, threat side: 329 points, 275 reachable by 3 candidates. Located (≥ 3 nodes spanning ≥ 60°): **82.1 %**; 5 reachable point(s) can't get the spread.
- Whole plan, weight heard by ≥ 1 / ≥ 2 / ≥ 3 nodes: 71.6 % / 67.6 % / 56.2 %.
- **Frame:** 199 nodes need a `node_id` of at least 8 bits; the frame has 4 (CONTRACTS open point 7, Ciobo).

## Greedy curve (detection only)
- Reach 2320 m. Best achievable: 83.0 % with 186 nodes (the rest is at sea or behind terrain).
- First 16 nodes: 45.2 %. Terrain blocks 0.1 % of in-range pairs; flat terrain, 21 nodes: 50.8 %.
- Gerbera-class decoy (reach 380 m), 21 nodes: 7.3 %; best 67.4 % with 1535 nodes.

## Tier 3 (weight 0)
- 34 of 112 Tier 3 sites have at least one ring point heard by the plan's nodes.

## Per site (share of the ring weight heard, whole plan)

| Site | Name | Tier | Heard |
|---|---|---|---|
| S-034 | fuel storage near Constanța | 1 | 100.0% |
| S-045 | fuel storage near Ștefan cel Mare | 1 | 100.0% |
| S-076 | Spitalul Judetean Tulcea | 1 | 100.0% |
| S-083 | Centrala Nucleară de la Cernavodă | 1 | 100.0% |
| S-087 | Mila 23 | 1 | 100.0% |
| S-088 | PA2 Navrom Delta | 1 | 100.0% |
| S-089 | Port Tulcea Aval | 1 | 100.0% |
| S-111 | port near Tudor Vladimirescu | 1 | 100.0% |
| S-115 | Centrala Fotovoltaica Isaccea | 1 | 100.0% |
| S-122 | Isaccea | 1 | 100.0% |
| S-160 | Tulcea Est | 1 | 100.0% |
| S-161 | Tulcea Vest | 1 | 100.0% |
| S-176 | substation near Tudor Vladimirescu | 1 | 100.0% |
| S-177 | substation near Tudor Vladimirescu | 1 | 100.0% |
| S-178 | substation near Tulcea | 1 | 100.0% |
| S-191 | wastewater plant near Tudor Vladimirescu | 1 | 100.0% |
| S-033 | fuel storage near Constanța | 1 | 97.5% |
| S-123 | Isaccea-Oraș | 1 | 87.6% |
| S-114 | Rompetrol Rafinare | 1 | 80.5% |
| S-029 | Depozit Nord 1 Oil Terminal | 1 | 79.1% |
| S-035 | fuel storage near Constanța | 1 | 79.1% |
| S-106 | port near Mahmudia | 1 | 73.9% |
| S-041 | fuel storage near Lazu | 1 | 69.3% |
| S-040 | fuel storage near Lazu | 1 | 69.3% |
| S-031 | Secția Platforma Port 3 Oil Terminal | 1 | 67.0% |
| S-110 | port near Sulina | 1 | 66.2% |
| S-095 | Portul Midia | 1 | 65.7% |
| S-030 | Grup Servicii Petroliere | 1 | 64.2% |
| S-036 | fuel storage near Constanța | 1 | 63.0% |
| S-043 | fuel storage near Sanatoriul Agigea | 1 | 62.9% |
| S-107 | port near Mamaia | 1 | 60.9% |
| S-097 | Portul Tomis | 1 | 60.8% |
| S-032 | fuel storage near 2 Mai | 1 | 60.1% |
| S-108 | port near Mamaia | 1 | 59.6% |
| S-091 | Portul Constanța Sud - Agigea | 1 | 59.6% |
| S-039 | fuel storage near Constanța | 1 | 59.4% |
| S-042 | fuel storage near Luminița | 1 | 59.1% |
| S-090 | Portul Constanța | 1 | 58.1% |
| S-038 | fuel storage near Constanța | 1 | 58.1% |
| S-037 | fuel storage near Constanța | 1 | 58.1% |
| S-084 | Damen Shipyards Mangalia | 1 | 57.7% |
| S-006 | border crossing near Isaccea | 1 | 54.4% |
| S-093 | Portul Isaccea | 1 | 54.4% |
| S-046 | gas facility near Isaccea | 1 | 54.0% |
| S-098 | Portul Tomis | 1 | 51.2% |
| S-101 | Quay C | 1 | 48.7% |
| S-086 | Marina Eforie | 1 | 43.6% |
| S-007 | 800 | 2 | 100.0% |
| S-016 | Bulevardul Aurel Vlaicu | 2 | 100.0% |
| S-051 | Centru De Excelență Clinică Fundația Baylor | 2 | 100.0% |
| S-057 | Euromaterna | 2 | 100.0% |
| S-059 | Heka Hospital | 2 | 100.0% |
| S-062 | Policlinica CFR | 2 | 100.0% |
| S-067 | Servicii Imagistică Armonia | 2 | 100.0% |
| S-081 | hospital near Constanța | 2 | 100.0% |
| S-139 | Stația de transformare 110/20/10 kV Abator | 2 | 100.0% |
| S-140 | Stația de transformare 110/20/10kV Centru 1 | 2 | 100.0% |
| S-141 | Stația de transformare 110/20/6kV Petrol Sud | 2 | 100.0% |
| S-143 | Stația de transformare 110/20kV Baba Novac | 2 | 100.0% |
| S-154 | Stație electrică de transformare 110kV | 2 | 100.0% |
| S-182 | CET Palas | 2 | 100.0% |
| S-194 | Stația de tratare apă potabilă Palas | 2 | 100.0% |
| S-197 | Sursa Apă Cișmea IB | 2 | 100.0% |
| S-028 | Șoseaua Mangaliei | 2 | 98.7% |
| S-146 | Stația de transformare 110/6 kV Palas Sud | 2 | 98.7% |
| S-193 | Stația de tratare a nămolurilor Poiana | 2 | 97.5% |
| S-072 | Spitalul Clinic de Boli Infecțioase | 2 | 96.5% |
| S-070 | Spitalul Clinic Căi Ferate Constanța | 2 | 96.2% |
| S-196 | Sursa Apă Cișmea IA | 2 | 95.6% |
| S-149 | Stația de transformare 400/110kV Constanța Nord | 2 | 94.9% |
| S-198 | Sursa Apă Cișmea IC | 2 | 92.2% |
| S-119 | Cernavodă | 2 | 88.3% |
| S-192 | Captare și complex pompare Constanța Nord | 2 | 87.4% |
| S-184 | thermal plant near Luminița | 2 | 86.1% |
| S-079 | Spitalul de Psihiatrie Palazu Mare | 2 | 85.9% |
| S-148 | Stația de transformare 110/6kV SNC - Port I | 2 | 85.8% |
| S-199 | Sursa Apă Cișmea II | 2 | 83.5% |
| S-071 | Spitalul Clinic Județean de Urgență „Sf. Apostol Andrei” Constanța | 2 | 82.6% |
| S-025 | bridge near Stațiunea Zoologică Marină Agigea | 2 | 79.2% |
| S-147 | Stația de transformare 110/6kV Port II | 2 | 76.6% |
| S-053 | Clinica Medstar 2000 | 2 | 76.6% |
| S-195 | Sursa Apă Caragea Dermen | 2 | 75.0% |
| S-021 | bridge near Mangalia | 2 | 74.4% |
| S-044 | fuel storage near Sanatoriul Agigea | 2 | 72.7% |
| S-103 | port near Cernavodă | 2 | 71.5% |
| S-069 | Spitalul Clinic C.F. Constanța | 2 | 69.4% |
| S-048 | Armonia Hospital | 2 | 69.4% |
| S-183 | Punct Termic 5 | 2 | 69.4% |
| S-023 | bridge near Sanatoriul Agigea | 2 | 66.8% |
| S-138 | Stația de transformare 110/20 kV Tăbăcărie | 2 | 66.6% |
| S-013 | 806 | 2 | 64.9% |
| S-049 | Cabinet Medico-Sanitar de Frontiera Port Constanța | 2 | 64.1% |
| S-174 | substation near Sulina | 2 | 63.6% |
| S-066 | Secția Pneumologie TBC a SJU Constanța | 2 | 63.0% |
| S-052 | Centrul Medical Județean Constanța al Ministerului de Afaceri Interne | 2 | 60.4% |
| S-024 | bridge near Stațiunea Zoologică Marină Agigea | 2 | 58.1% |
| S-060 | Leprozeria Tichilești | 2 | 42.5% |
| S-100 | Portului | 2 | 26.4% |
| S-205 | Cernavodă Wind Farm | 2 | 23.7% |
| S-027 | bridge near Venus | 2 | 16.3% |
| S-047 | industrial site near Tuzla (unconfirmed Neptun Deep onshore) | 2 | 0.0% |
| S-078 | Spitalul Măcin | 2 | 0.0% |
| S-085 | Green Village Marina | 2 | 0.0% |
| S-096 | Portul Sfântu Gheorghe | 2 | 0.0% |
| S-099 | Portul Turcoaia | 2 | 0.0% |
| S-102 | port near Castelu | 2 | 0.0% |
| S-109 | port near Murfatlar | 2 | 0.0% |
| S-112 | port near Turcoaia | 2 | 0.0% |
| S-113 | port near Vișina | 2 | 0.0% |
| S-126 | Măcin | 2 | 0.0% |
| S-159 | Trestenic | 2 | 0.0% |
| S-179 | substation near Valea Nucarilor | 2 | 0.0% |
| S-200 | Agighiol Wind Farm | 2 | 0.0% |
| S-213 | Nalbant | 2 | 0.0% |
| S-223 | Parcul Eolian Trestenic | 2 | 0.0% |
| S-226 | Sarichioi Wind Farm | 2 | 0.0% |
| S-227 | Sălbatica Wind Farm | 2 | 0.0% |

17 Tier 1-2 sites have no ring point heard.

Data: sites © OpenStreetMap contributors (ODbL). DEM: Copernicus GLO-90, © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018, provided under COPERNICUS by the European Union and ESA.
