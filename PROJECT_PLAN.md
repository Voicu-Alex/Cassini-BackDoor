# Dobrogea Shield — Project Plan

> **Working name:** *Dobrogea Shield* (rename freely).
> **Hackathon:** CASSINI — Countering transnational crime and terrorism with EU space data.
> **Team:** Flavius (CV/ML detection) · Ciobo (acoustic sensor hardware) · Omar (critical-site mapping & tiering) · Voicu (trajectory prediction).
> **Status:** decisions from the grilling session, round 1 — all six accepted (see §2).
> **Date:** 27 November 2026.

---

## Table of contents

1. [One-paragraph pitch](#1-one-paragraph-pitch)
2. [Decisions locked so far](#2-decisions-locked-so-far)
3. [The problem, with evidence](#3-the-problem-with-evidence)
4. [Who we solve for](#4-who-we-solve-for)
5. [Who causes the problem](#5-who-causes-the-problem)
6. [Scope: in and out](#6-scope-in-and-out)
7. [System architecture](#7-system-architecture)
8. [Where EU space technology sits (the judges' checklist)](#8-where-eu-space-technology-sits-the-judges-checklist)
9. [Module A — Critical-site map & importance tiers (Omar)](#9-module-a--critical-site-map--importance-tiers-omar)
10. [Module B — Acoustic sensor network (Ciobo)](#10-module-b--acoustic-sensor-network-ciobo)
11. [Module C — Visual detection with ML (Flavius)](#11-module-c--visual-detection-with-ml-flavius)
12. [Module D — Trajectory prediction (Voicu)](#12-module-d--trajectory-prediction-voicu)
13. [Module E — Fusion, alerting and dashboard](#13-module-e--fusion-alerting-and-dashboard)
14. [Interfaces between modules (data contracts)](#14-interfaces-between-modules-data-contracts)
15. [Outside judges: how we prove each part works](#15-outside-judges-how-we-prove-each-part-works)
16. [Hackathon timeline](#16-hackathon-timeline)
17. [Demo script](#17-demo-script)
18. [Business model: who pays](#18-business-model-who-pays)
19. [Legal and ethical position](#19-legal-and-ethical-position)
20. [Risks and mitigations](#20-risks-and-mitigations)
21. [Questions judges will ask, with answers](#21-questions-judges-will-ask-with-answers)
22. [Open decisions (next grilling round)](#22-open-decisions-next-grilling-round)
23. [Glossary](#23-glossary)
24. [Sources and tools](#24-sources-and-tools)

---

## 1. One-paragraph pitch

Russian drones attacking Ukrainian Danube ports keep crossing into Romania, sea drones have come within metres of the Neptun Deep gas platform, and Romania's coastal surveillance (SCOMAR) cannot see drones. Military air defence cannot cover every refinery, port and pipeline in Dobrogea. **Dobrogea Shield** is a low-cost, civilian early-warning layer: a Copernicus-built map ranks every critical site by importance; a network of cheap acoustic and camera sensors, **synchronised and positioned with Galileo and EGNOS**, detects drones near those sites; a tracker predicts where each drone is heading; and the site operator and the military get an alert with a confidence score and the threatened asset — seconds to minutes earlier than today. After an incident, Copernicus imagery documents the damage for insurers and prosecutors.

**One sentence for the stage:** *"We don't shoot drones down. We make sure nobody in Dobrogea is surprised by one."*

---

## 2. Decisions locked so far

| # | Decision | Choice |
|---|---|---|
| Q1 | Primary user | **Critical-infrastructure operators** (port, refinery, energy, gas). Alerts go to MApN and police. |
| Q2 | Detect vs. neutralise | **Detect, predict, warn, recommend** — hand off to the military. Neutralisation is explicitly out of scope. |
| Q3 | Threats in scope | **Air drones only** (Shahed/Geran-type one-way attack drones, decoys, small FPV/quadcopters). Sea drones = next step. |
| Q4 | Area | **Dobrogea**: Constanța–Tulcea coast and the Romanian Danube bank. |
| Q5 | Role of EU space tech | **Backbone**: every module uses Copernicus, Galileo or EGNOS. |
| Q6 | Grover's algorithm | **Replaced** by a Kalman / particle filter. |

---

## 3. The problem, with evidence

> Figures come from web research done on 27 Nov 2026. Several sources disagree. **Verify every number against official releases (MApN, Border Police, ISU) before the pitch.**

### 3.1 What is happening

- **Drone incursions into Tulcea County.** Russian drones attacking Ukrainian ports on the Danube (Izmail, Reni, across the river from Romania) repeatedly cross into Romanian territory. In **late April 2026** one damaged a house in Tulcea County and Romania summoned the Russian ambassador.
- **Drones near offshore energy.** On **11 August 2026**, two Gerbera-type decoy drones were found drifting near the Neptun Deep perimeter. On **20 August 2026**, Romanian F-16s destroyed an explosive-laden marine drone a few hundred metres from the platform.
- **A blind spot in national surveillance.** In **June 2026** a sea drone exploded in the port of Constanța. The Interior Ministry said SCOMAR "is not a military anti-drone system" and cannot detect drones.
- **Ships attacked in Romanian waters.** On **13–15 November 2026**, four merchant ships were hit by drones off Sulina.
- **GNSS jamming.** The Bucharest flight information region ranked **2nd in Europe** for GNSS interference (EASA data, 30 days to 23 Sep 2026). Romania's Army Chief of Staff said Russia jams ship GPS in Romanian waters.
- **Scale in the region.** A NATO spokesperson cited **400–500 Black Sea incidents in 2026**, versus fewer than 50 in 2025.

### 3.2 Why it is hard

1. **Decoys.** Real attack drones fly alongside cheap decoys built to look and sound the same. Defenders waste interceptors on decoys.
2. **Non-linear routes.** Drones zig-zag and loiter to dodge air defences and hide their target. *(Mentor's field experience, Iraq.)* You cannot read the target off the flight path.
3. **Low, slow, small.** They fly low enough to slip under radar coverage and are small on radar.
4. **Too many sites, too few defenders.** Military systems protect military assets. A refinery, a grain terminal or a gas compressor station has nothing.
5. **Civilian operators are blind.** They learn about a drone when it hits, or from the news.

### 3.3 The gap in one line

> **Nobody gives Dobrogea's civilian critical-infrastructure operators an early, trustworthy warning that a drone is heading their way.**

---

## 4. Who we solve for

### 4.1 Primary user — the site security duty officer

**Persona:** *Andrei, 41, security shift lead at a refinery or port terminal in Constanța county.* Has CCTV, fences, a guard team, an emergency plan and a phone line to the ISU (emergency services) and police. No air picture at all.

**What he needs at 03:00:**
1. *Is something in the air near my site right now?*
2. *Is it coming towards me, and how soon?*
3. *How sure are you?*
4. *What should I do — evacuate the loading bay, stop a transfer, call MApN?*

**What he must never get:** a stream of false alarms. After three false alarms in a week he mutes the system.

### 4.2 Users of the output

| Body | What they get from us | Why they care |
|---|---|---|
| **Site operators** — e.g. port of Constanța (CN APM), Petromidia refinery, Neptun Deep onshore facilities, gas transmission (Transgaz), Cernavodă nuclear plant (Nuclearelectrica) | Live alerts on their site; risk tier of their site | Duty of care, insurance, business continuity |
| **MApN (Ministry of National Defence)** | Early cue: track + confidence + threatened asset | Extra sensors where they have none; decides on interception |
| **STS (Special Telecommunications Service)** | Map of GNSS interference measured by our sensors; Galileo PRS path | Technical administrator of Galileo PRS in Romania (HG 412/2023) |
| **ISU / IGSU (emergency services)** | Warning to prepare; damage map after impact | Faster response |
| **Romanian Police / Border Police** | Incident record | Investigation of drone use by criminals (smuggling, surveillance) |
| **DIICOT** | Time-stamped, authenticated evidence | Prosecution of terrorism / organised-crime drone use |
| **Insurers** | Damage assessment from Copernicus imagery | Claims; premium pricing per tier |

### 4.3 Who pays (preview — §18)

Operators (subscription per site), the state (MApN / STS pilot), EU funds (Black Sea Maritime Security Hub, EDF, Horizon Europe).

---

## 5. Who causes the problem

| Actor | What they do | Relevance to us |
|---|---|---|
| **Russian armed forces** | One-way attack drones (Shahed/Geran family) and decoys (Gerbera) against Ukrainian Danube ports; some cross into Romania | Main source of the air threat |
| **Hybrid / deniable actors** | Surveillance drones over infrastructure, GNSS jamming | Hard to attribute — we record, we don't attribute |
| **War spillover from either side** | Stray or mis-navigated drones; sea drones of disputed origin | Treat as unknown; detection doesn't need attribution |
| **Criminals** | Small drones for smuggling across the Danube/Prut or scouting sites | Same sensors catch them — fits the "crime" half of the theme |

> **Framing rule:** say *"suspected"* where Romanian officials have not formally attributed an incident. Our system detects and documents; attribution is for the state.

---

## 6. Scope: in and out

### In scope (hackathon)

- Map + importance tiers for critical sites in Dobrogea (Copernicus + OSM).
- Acoustic sensor node prototype, Galileo-timed, with drone/no-drone classification and direction/position estimate.
- Visual detection model (camera) for drone vs. bird vs. aircraft.
- Trajectory prediction with uncertainty, and "which site is threatened" estimate.
- Fusion + alert dashboard.
- GNSS interference flag at each node (EGNOS / OSNMA status).
- Post-incident damage mapping workflow with Sentinel-1/2.

### Explicitly out of scope (say this on stage)

- **Neutralisation** of any kind: jamming, spoofing, interception, lasers, nets. Military-only, and spoofing endangers civilian ships and aircraft.
- **Sea drones** — different sensors (hydrophones, marine radar). Next phase.
- **Attribution** of who launched a drone.
- **Tracking drones from satellites** — Sentinels revisit every few days; drones live minutes. Satellites map the ground, not the drone.

---

## 7. System architecture

```
                 ┌──────────────────────────────────────────────┐
                 │  COPERNICUS (Sentinel-2, Sentinel-1, CLMS)   │
                 │  + OpenStreetMap + public registries         │
                 └───────────────┬──────────────────────────────┘
                                 │ sites, land use, population
                                 ▼
                 ┌──────────────────────────────┐
                 │ A. SITE MAP & TIERS (Omar)   │──── where to put sensors
                 └───────────────┬──────────────┘
                                 │ sites.geojson (tier, score, geometry)
                                 ▼
 ┌──────────────────────┐   ┌──────────────────────┐
 │ B. ACOUSTIC NODES    │   │ C. CAMERA DETECTION  │
 │ (Ciobo)              │   │ (Flavius)            │
 │ mic array + Galileo  │   │ YOLO-class model     │
 │ time & position      │   │ drone/bird/plane     │
 └──────────┬───────────┘   └──────────┬───────────┘
            │ detections (time, bearing,│ detections (time, bearing,
            │ class, conf, GNSS status) │ class, conf)
            └─────────────┬─────────────┘
                          ▼
              ┌──────────────────────────┐
              │ D. TRACKER & PREDICTION  │
              │ (Voicu) Kalman/particle  │
              │ → track, future cone,    │
              │   threatened site, ETA   │
              └────────────┬─────────────┘
                           ▼
              ┌──────────────────────────┐
              │ E. FUSION + ALERTS       │
              │ risk = threat × tier     │
              │ dashboard, SMS/API to    │
              │ operator, MApN, ISU      │
              └────────────┬─────────────┘
                           ▼
              ┌──────────────────────────┐
              │ AFTER IMPACT: Sentinel-1/2│
              │ change detection → damage │
              │ report (insurer, DIICOT)  │
              └──────────────────────────┘
```

**Design principles**

1. **Cheap and many, not expensive and few.** Many €200–500 nodes beat one €2M radar for coverage of civilian sites.
2. **Every number has a confidence.** No bare "DRONE!" alerts.
3. **Tier-weighted.** The same detection is more urgent near a Tier 1 site.
4. **Trust the clock and the position.** Every node proves its time and position via Galileo (OSNMA) and flags GNSS interference — because the adversary jams GNSS.
5. **Record everything.** Time-stamped logs = evidence.

---

## 8. Where EU space technology sits (the judges' checklist)

| EU system | What we use | Module | Why it's essential, not decorative |
|---|---|---|---|
| **Copernicus Sentinel-2** (optical, 10 m) | Identify and verify critical sites; land use around them; recent changes (new tanks, expansions) | A | Builds the tier map independently of operator self-reporting |
| **Copernicus Land Monitoring Service** (CORINE Land Cover, Urban Atlas, Imperviousness, High-Resolution Layers) | Population exposure, urban fabric around each site | A | Feeds the "harm to people" criterion |
| **Copernicus Sentinel-1** (radar) | Post-impact change detection, fires/oil slicks, works through cloud & at night | E | Independent damage evidence within days |
| **Copernicus Emergency Management Service** (rapid mapping) | Activation path for major incidents | E | Official channel already used by Romania |
| **Copernicus DEM** (GLO-30) | Terrain for sensor line-of-sight and sound propagation | A, B | Where a node can actually hear/see |
| **Galileo timing** (PPS from GNSS receiver) | Synchronise all acoustic nodes to microseconds | B | Without common time, no TDOA triangulation |
| **Galileo OSNMA** | Authenticate each node's time & position | B, E | Adversary jams/spoofs GNSS — our sensors must prove they aren't fooled |
| **EGNOS** | Integrity & improved accuracy of each node's position | B | Node position error directly becomes drone position error |
| **Galileo PRS** (future) | Jamming-resistant government-grade time for state deployments | Roadmap | STS is PRS administrator in Romania — natural partner |

**Pitch line:** *"Copernicus tells us what to protect. Galileo and EGNOS let a hundred cheap sensors act as one instrument — and prove they weren't spoofed."*

---

## 9. Module A — Critical-site map & importance tiers (Omar)

### 9.1 Goal

A map of every critical site in Dobrogea, each with an **importance score (0–100)** and a **tier (1–3)**, built from open and Copernicus data, with a transparent and defensible method. It decides **where sensors go** and **how urgent each alert is**.

### 9.2 Candidate site list (to verify and extend)

| Category | Examples in Dobrogea | Notes |
|---|---|---|
| Ports | Port of Constanța (incl. oil terminal, grain terminals, container terminal), Midia, Mangalia, Tulcea, Sulina, Isaccea | Constanța is the main Black Sea port; Ukrainian grain transits it |
| Oil & refining | Petromidia refinery (Năvodari), Oil Terminal Constanța storage | High hazard, high value |
| Gas | Neptun Deep onshore facilities (Tuzla area), gas transmission pipelines and compressor stations (Transgaz), Black Sea offshore links | Neptun Deep due online 2027 |
| Power | Cernavodă nuclear power plant, wind farms in Dobrogea, substations, transmission lines | Cernavodă = treat as Tier 1 by default |
| Transport | Constanța–Bucharest motorway bridges, Danube bridges (Cernavodă, Brăila–Tulcea area), rail junctions | Chokepoints |
| Military / NATO (for context only) | Mihail Kogălniceanu air base | Already protected — **exclude from operator product**, show only as context |
| Water & public services | Water treatment plants, hospitals in Constanța and Tulcea | Harm-to-people criterion |
| Danube border crossings | Isaccea, Tulcea area | Incursion corridor across from Izmail/Reni |

> Verify each site's exact location in OSM and Sentinel-2, do not rely on memory. For sensitive sites (nuclear), use only what is public.

### 9.3 Data sources

| Data | Source | Use |
|---|---|---|
| Infrastructure points & polygons | **OpenStreetMap** via Overpass API (tags: `industrial=refinery`, `man_made=storage_tank`, `power=plant`, `power=substation`, `harbour`, `landuse=port`, `man_made=pipeline`, `bridge=yes` …) | Candidate list |
| Optical imagery | **Sentinel-2 L2A** (Copernicus Data Space / Browser / Sentinel Hub / openEO) | Verify each site; detect recent changes |
| Land cover | **CORINE Land Cover 2018** and **Urban Atlas** (CLMS) | Surroundings & population exposure |
| Population | **GHSL** (JRC Global Human Settlement Layer) or Eurostat population grid 1 km | People within 1/3/5 km |
| Terrain | **Copernicus DEM GLO-30** | Line of sight for sensors |
| Incidents | News, MApN releases, Wikipedia "2026 drone incidents in Romania" (cross-check) | Validation (§9.7) |
| Distance to threat | Distance to the Danube border opposite Izmail/Reni and to the coast | Exposure criterion |

### 9.4 Method — multi-criteria decision analysis (MCDA)

This is what a risk analyst at a civil-protection agency does: a **weighted multi-criteria score**, with weights set by a structured method (AHP) and tested for sensitivity.

**Criteria (each scored 0–1 after normalisation):**

| Code | Criterion | How to measure | Data |
|---|---|---|---|
| C1 | **Human impact** | People within 3 km (log-scaled) | GHSL / Eurostat |
| C2 | **Hazard if hit** | Category lookup: nuclear 1.0, refinery/LNG/fuel storage 0.9, chemical 0.8, gas compressor 0.7, substation 0.5, warehouse 0.2 | OSM tags + manual |
| C3 | **Economic & national value** | Category + size (area of site polygon from Sentinel-2/OSM) | OSM, Sentinel-2 |
| C4 | **Irreplaceability / cascade** | Does losing it cut power, fuel, gas, or export routes for the region? (0 / 0.5 / 1, justified per site) | Manual, documented |
| C5 | **Exposure to the threat** | Inverse distance to the Danube border corridor and the coast; past incidents nearby | Geometry + incident list |
| C6 | **Existing protection** (inverse) | Military-protected = low need for our product | Public info only |
| C7 | **Symbolic / strategic value** *(mentor's "ideology of the place")* | NATO-linked, energy-independence symbol (Neptun Deep), EU grain corridor | Manual, documented |

**Score:**

```
S(site) = 100 × Σ w_i × C_i        with Σ w_i = 1
```

**Weights with AHP (Analytic Hierarchy Process):**
1. The team compares criteria in pairs on Saaty's 1–9 scale ("C1 is 5× more important than C3").
2. Build the pairwise matrix, take the principal eigenvector → weights.
3. Check the **consistency ratio CR < 0.10**; if not, revisit the comparisons.
4. Ideally, ask the mentor to fill the matrix too — an expert-elicited weight set is stronger than ours.

**Starting weights (to replace with AHP output):**
C1 0.25 · C2 0.20 · C3 0.15 · C4 0.15 · C5 0.15 · C6 0.05 · C7 0.05

**Tiers:**
- **Tier 1** (S ≥ 70) — permanent sensor coverage, alert immediately, MApN cued.
- **Tier 2** (40 ≤ S < 70) — sensor coverage on approach corridors, alert operator.
- **Tier 3** (S < 40) — covered by regional nodes only, log and inform.
- **Override:** nuclear and anything with C2 ≥ 0.9 and C1 ≥ 0.7 is Tier 1 regardless.

### 9.5 Sensitivity analysis (Depth — don't skip)

A ranking that flips when you nudge a weight is worthless. Run:

1. **Monte Carlo on weights:** sample 10 000 weight vectors around the AHP weights (Dirichlet distribution), recompute ranks.
2. Report for each site: **median rank, 5–95% rank interval, % of runs in Tier 1**.
3. Sites that are Tier 1 in > 90% of runs = **robust Tier 1**. Show this on the map (solid vs. hatched).

### 9.6 Sensor placement (handoff to Ciobo and Flavius)

From the tier map, compute where nodes should go:

1. For each Tier 1/2 site, draw a **protection ring** (e.g. 3–5 km) and the **approach corridors** from the threat direction (Danube border to the north-west/north, sea to the east).
2. Use the DEM to compute **viewshed / line of sight** for camera nodes.
3. Solve a **maximal coverage location problem (MCLP)**: given *N* nodes, choose locations that maximise tier-weighted coverage. A greedy algorithm is fine for the hackathon and gets ≥ 63% of optimal (known bound for submodular coverage).
4. Output: `nodes_plan.geojson` and a chart "coverage vs. number of nodes" — this is also your **cost curve** for the business model.

### 9.7 How we know the tiers are right (outside judge)

- **Back-test against 2026 incidents:** were the sites near real incidents (Tulcea, Neptun Deep, Constanța port, Sulina) ranked as high-exposure? Report the hit rate.
- **Expert check:** ask the mentor (and any official judge) to rank 10 sites blind; compute **Spearman rank correlation** with our ranking. Target **ρ ≥ 0.7**.
- **Sensitivity result** (§9.5).

### 9.8 Tools

- Python: `geopandas`, `shapely`, `rasterio`, `osmnx` or `overpy`, `numpy`, `scipy` (eigenvectors for AHP), `folium` or `kepler.gl` for maps.
- QGIS for quick visual checks.
- Copernicus Browser / openEO for Sentinel-2 snippets.

### 9.9 Deliverables

- `sites.geojson` — id, name, category, geometry, C1–C7, score, tier, rank interval.
- `nodes_plan.geojson` — proposed sensor locations.
- Map (web) with tiers, rings, corridors, nodes.
- 1-slide method summary (criteria, AHP, sensitivity, validation).

---

## 10. Module B — Acoustic sensor network (Ciobo)

### 10.1 Goal

A cheap node that **hears** a drone, says **what** it probably is, and — together with other nodes — **where** it is, using **Galileo time** to synchronise them.

### 10.2 Why acoustic

- Shahed/Geran-type drones use small piston engines with a loud, characteristic sound ("moped" / "lawnmower"). Small quadcopters have a distinctive rotor whine.
- Microphones are cheap, passive (emit nothing — legal, undetectable), work at night and in fog.
- **Proven at scale:** Ukraine runs a nationwide civilian acoustic network (reported as *Sky Fortress*, thousands of cheap sensors) feeding air defence.

### 10.3 About temperature

Temperature sensors **can't detect a drone at a distance** — drop that idea. Two useful replacements:
- **Thermal camera** (if budget allows) — engine heat is visible at night; hand off to Flavius's model.
- **Weather sensor (temperature, humidity, wind)** at each node — **because the speed of sound depends on temperature** (c ≈ 331.3 + 0.606·T m/s) and wind shifts arrival times. This *improves localisation accuracy*. Keep the temperature sensor, for a different reason.

### 10.4 Hardware per node (prototype)

| Part | Example | Approx. cost |
|---|---|---|
| Compute | Raspberry Pi 4/5 | €60–90 |
| Microphone array | ReSpeaker 4- or 6-mic array, or 4× I2S MEMS mics | €30–70 |
| GNSS receiver with PPS output, Galileo + EGNOS (SBAS) | u-blox M8/M9/M10-class module; **for OSNMA, check firmware support or use a receiver that supports it (e.g. Septentrio mosaic family)** | €30–300 |
| Weather sensor | BME280 (temp/humidity/pressure) + optional anemometer | €5–50 |
| Power | Power bank / 12 V battery + small solar panel | €30–80 |
| Comms | Wi-Fi / 4G dongle / LoRa | €10–40 |
| Enclosure, windscreen for mics | Weatherproof box, foam/fur windscreen | €20 |

**Target node cost: under €500.** This number is a pitch weapon.

### 10.5 Processing pipeline on each node

1. **Capture** 16 kHz+ multi-channel audio, timestamp every buffer with **GNSS PPS-disciplined time** (chrony + gpsd, PPS on a GPIO pin).
2. **Features:** log-mel spectrogram (e.g. 64 mel bands, 25 ms window, 10 ms hop); also track the **fundamental frequency and harmonics** of engine noise.
3. **Classify:** small CNN or a pretrained audio model fine-tuned (e.g. a lightweight CNN on mel spectrograms; YAMNet/PANNs-type embeddings + small classifier). Classes: `fixed-wing piston drone`, `multirotor`, `aircraft/helicopter`, `vehicle/road`, `background/wind`.
4. **Direction of arrival (DOA)** from the node's own mic array: **GCC-PHAT** between mic pairs, or **SRP-PHAT / MUSIC** (library: `pyroomacoustics`).
5. **GNSS health:** log fix type, number of Galileo satellites, EGNOS in use, OSNMA authentication status, C/N0 drop, AGC level if available → `gnss_status = ok | degraded | suspected_jamming | suspected_spoofing`.
6. **Send** a detection message (§14) to the fusion server.

### 10.6 Localisation across nodes — TDOA

With ≥ 3 nodes hearing the same sound:

```
For nodes i and j at positions p_i, p_j and source at x:
    c · (t_i − t_j) = ‖x − p_i‖ − ‖x − p_j‖
```

Each pair gives a hyperbola; intersect them (least squares, e.g. Gauss–Newton or `scipy.optimize.least_squares`). Combine with DOA bearings from each array for robustness.

**Error budget (why Galileo matters):**

| Error source | Size | Effect on position |
|---|---|---|
| Clock error between nodes **without** GNSS sync (NTP over 4G) | 1–20 ms | 0.3–7 m per ms → **tens of metres to kilometres** — unusable |
| Clock error **with** GNSS PPS | ≈ 20–100 ns | < 0.1 mm — negligible |
| Node position error, GNSS single-frequency + EGNOS | ≈ 1–3 m | ~1–3 m |
| Speed-of-sound error (temperature unknown, ±10 °C) | ≈ 1.8% | grows with distance → **use the BME280** |
| Wind | up to several m/s | biggest real-world error at long range; model or accept |

> **Pitch line:** *"Galileo turns a hundred €300 boxes into one instrument. Without it, the clocks drift and the network is blind."*

### 10.7 Data to train and test

- **Public drone-audio datasets**: e.g. Al-Emadi et al. *Drone audio dataset* (GitHub), DREGON (drone-embedded audio), plus aircraft/vehicle/background from **ESC-50** and **UrbanSound8K** for negatives.
- **Fixed-wing piston engine sounds**: public videos of incidents exist; also model-aircraft and small piston engines (similar acoustic family) — **check licences, and label carefully**.
- **Own recordings**: a consumer quadcopter (where legal), road traffic, wind, sea, birds at the test site.
- **Field test**: play a recorded drone sound from a loudspeaker at a known GNSS-surveyed position → ground truth for localisation.

### 10.8 Outside judge for Module B

- **Classifier:** precision/recall and **false alarms per hour** on a held-out set with recordings never seen in training. Target: recall ≥ 0.9 on drone class, **< 1 false alarm per node per day** projected.
- **Localisation:** loudspeaker test with 3–4 nodes — median error vs. surveyed position. Target: **< 30 m at 300 m range** in the hackathon test.
- **Sync proof:** show two nodes' PPS-stamped timestamps for the same clap agree within < 1 ms; compare to NTP-only.
- **Detection range** measured, not claimed.

### 10.9 Deliverables

- 1–3 working nodes (or 1 node + simulated others).
- Detection messages streaming to the fusion server.
- Error-budget chart and loudspeaker-test result.

---

## 11. Module C — Visual detection with ML (Flavius)

### 11.1 Goal

A camera-based detector that confirms what the acoustic node hears: **drone vs. bird vs. aircraft**, with bearing and elevation. Cameras give the classification confidence that kills false alarms.

### 11.2 Why vision on top of acoustics

- Acoustics hear far but confuse sounds (motorbike vs. drone). Vision confirms at shorter range.
- **Two independent sensors agreeing** is what makes the alert trustworthy (§13).

### 11.3 Model

- **Object detector:** a YOLO-family model (e.g. YOLOv8/YOLO11 via Ultralytics) — fast, good with small objects, easy to fine-tune.
- **Small-object tricks:** higher input resolution (1280), tiling (SAHI — slicing-aided inference), anchor/scale tuning, and **frame-to-frame tracking** (ByteTrack / BoT-SORT) because a drone is often a few pixels.
- **Classes:** `drone_fixed_wing`, `drone_multirotor`, `bird`, `aircraft`, `helicopter`.
- **Night:** thermal (IR) camera if available; train/test on IR data separately.

### 11.4 Data (supervised learning)

| Dataset | Content | Use |
|---|---|---|
| **Anti-UAV** (Anti-UAV challenge dataset) | RGB + thermal IR videos of drones | Training & IR |
| **Drone-vs-Bird** challenge dataset | Drones and birds at distance | Hard negatives |
| **DUT Anti-UAV** | Drone detection & tracking | Training |
| Own footage | Sky over the coast, birds (gulls!), planes landing at Constanța | Domain adaptation & test |
| Synthetic | Render Shahed-like silhouettes over real sky backgrounds | Fill the gap — no public labelled Shahed dataset |

> Check every dataset's licence before using it. Note honestly: **public data is mostly quadcopters**; fixed-wing attack-drone data is scarce → synthetic data + say so on stage.

### 11.5 Where it connects to EU space

- Camera node also carries a **Galileo/EGNOS receiver** → authenticated position and time on every detection; camera orientation from GNSS + compass for correct bearing.
- Camera placement chosen from Omar's viewshed (Copernicus DEM).

### 11.6 Outside judge for Module C

- **mAP@0.5** on a held-out test set that includes **only footage not seen in training** (different days/places). Report per class.
- **Bird-vs-drone confusion** specifically — gulls along the coast are the real enemy.
- **False positives per hour** on 1+ hour of empty-sky footage from the coast. Target: **< 1 per hour after tracking filter**.
- **Latency** on target hardware (Raspberry Pi / Jetson / laptop): frames per second.

### 11.7 Deliverables

- Trained model + inference script on a video file and live webcam.
- Detection messages to fusion server (same format as acoustic).
- Confusion matrix and false-alarm-per-hour chart.

---

## 12. Module D — Trajectory prediction (Voicu)

### 12.1 Goal

Turn noisy detections into a **track**, predict **where the drone will be in 1–10 minutes** with an **uncertainty cone**, and estimate **which site is threatened** and the **ETA**.

### 12.2 Why not Grover's algorithm

Grover's is a quantum algorithm that speeds up **searching an unsorted list** (√N instead of N queries). It doesn't model motion, needs a quantum computer or simulator, and gives no advantage at hackathon scale. Judges with a technical background will flag it. *(Optional: one slide "future: quantum optimisation for sensor placement" — but don't make it a core claim.)*

### 12.3 Method — what a tracking engineer would do

**Step 1 — State-space model.**
State `x = [east, north, altitude, v_east, v_north, v_up]`. Start with a **constant-velocity model**; drones mostly cruise.

**Step 2 — Kalman filter (KF / EKF).**
- Predict: `x̂ₖ⁻ = F x̂ₖ₋₁`, `Pₖ⁻ = F Pₖ₋₁ Fᵀ + Q`
- Update with a measurement `z` (position from TDOA, or bearing from a single node → **EKF/UKF** because bearing is non-linear): `K = P⁻Hᵀ(HP⁻Hᵀ + R)⁻¹`, `x̂ = x̂⁻ + K(z − Hx̂⁻)`, `P = (I − KH)P⁻`.
- Measurement noise `R` comes from each sensor's own confidence and **GNSS status** (degraded GNSS → bigger R).

**Step 3 — Handle zig-zags: IMM (Interacting Multiple Model).**
Run several models at once — constant velocity, coordinated turn, loiter — and let the filter weight them. This is the standard answer to "they don't fly straight".

**Step 4 — Or a particle filter** for very non-linear behaviour and bearings-only tracking.

**Step 5 — Data association.** Many targets + decoys → assign detections to tracks with **Global Nearest Neighbour** (Hungarian algorithm) or **JPDA**. Libraries: `filterpy`, `stonesoup` (UK DSTL's open-source tracking framework — the professional choice).

**Step 6 — Threat estimation.**
- Propagate the track forward (Monte Carlo over the filter's uncertainty) → **probability cone** for 1, 5, 10 minutes.
- For each site from Module A: `P(site reached within T)` = share of propagated samples that enter its protection ring.
- **Destination prior:** combine with tier — attackers target valuable sites, so weight destinations by tier (a Bayesian prior). This is the mathematically honest version of "predict the target even though the route zig-zags".
- **ETA** = median time to ring entry.

**Step 7 — Optional ML layer.** Learn from simulated + historical track shapes (e.g. a small LSTM / transformer on track sequences) to predict heading changes. Only if Steps 1–6 work first.

### 12.4 Data

- **Simulated tracks:** write a simulator — waypoint routes from the Danube corridor to sites, with random zig-zags, loiters, speed 150–185 km/h for Shahed-class, 40–80 km/h for small drones; add sensor noise matching Module B/C error budgets; add decoys.
- **Public flight-path reconstructions** of 2026 incursions (news maps, open-source analysts) — for qualitative validation only.

### 12.5 Outside judge for Module D

- **RMSE of position** at 30 s / 2 min / 5 min prediction horizons on held-out simulated tracks.
- **Cone calibration:** the 90% cone should contain the true position ~90% of the time (coverage test). Over-confident cones are dangerous.
- **Target-site accuracy:** top-1 / top-3 correct threatened site vs. the simulated true target.
- **Baseline comparison:** beat a straight-line extrapolation. If you don't beat it, say so.

### 12.6 Deliverables

- Tracker module (Python) consuming detections, emitting tracks.
- Simulator + evaluation notebook with the metrics above.
- Visual: track + cone + threatened site on Omar's map.

---

## 13. Module E — Fusion, alerting and dashboard

*(Owner: shared; suggest Omar for the map UI since it builds on Module A, Voicu for the server since it hosts the tracker.)*

### 13.1 Fusion logic

1. **Confirmation rule:** a track becomes an **alert** when it has ≥ 2 independent confirmations (two acoustic nodes, or acoustic + camera) within a time window.
2. **Confidence:** combine sensor confidences (e.g. naive Bayes / Dempster–Shafer; keep it simple: `1 − Π(1 − cᵢ)` with a penalty for degraded GNSS).
3. **Risk score:**
   ```
   risk(alert, site) = P(threat is real) × P(site reached within T) × tier_weight(site)
   ```
4. **Alert levels:**
   - 🟢 **Watch** — single sensor, low confidence: log only.
   - 🟡 **Warning** — confirmed track, any site: notify operators in the cone.
   - 🔴 **Alert** — confirmed track, Tier 1/2 site, ETA < 10 min: notify operator + MApN + ISU, with recommended actions (shelter staff, stop transfers).

### 13.2 Dashboard

- Map: sites by tier, sensor nodes with health (green/yellow/red GNSS status), live tracks, cones.
- Alert panel: what, where, heading to, ETA, confidence, which sensors confirmed.
- **GNSS interference layer:** nodes reporting degraded/suspected jamming → a live interference map (valuable to STS on its own).
- Timeline replay for after-action review.

Tech: Python backend (FastAPI) + WebSocket; front-end with Leaflet/MapLibre or `kepler.gl`; or Streamlit for speed in the hackathon.

### 13.3 After impact — Copernicus damage workflow

1. Get the latest **Sentinel-1** scene before and after the incident (radar = no cloud problem).
2. **Change detection:** log-ratio of backscatter, threshold → changed pixels; for Sentinel-2, NBR (burn ratio) / NDVI difference for fires.
3. Mask to the site polygon → **damage polygon + area**.
4. Export a PDF/GeoJSON report with timestamps: for insurers, DIICOT, ISU.
5. For big events, recommend activating **Copernicus EMS Rapid Mapping**.

---

## 14. Interfaces between modules (data contracts)

Agree these **on day one** so modules plug together.

### 14.1 Detection message (B and C → D)

```json
{
  "msg_type": "detection",
  "node_id": "AC-03",
  "sensor": "acoustic",            // "acoustic" | "camera_rgb" | "camera_ir"
  "t_utc": "2026-11-28T03:14:15.123456Z",
  "time_source": "gnss_pps",       // "gnss_pps" | "ntp" | "free_running"
  "node_pos": {"lat": 44.1733, "lon": 28.6383, "alt_m": 12.0, "hpe_m": 1.5},
  "gnss_status": {
    "fix": "3d", "sbas_egnos": true, "galileo_sats": 8,
    "osnma": "authenticated",      // "authenticated" | "not_available" | "failed"
    "health": "ok"                 // "ok" | "degraded" | "suspected_jamming" | "suspected_spoofing"
  },
  "class": "drone_fixed_wing",
  "class_conf": 0.87,
  "bearing_deg": 312.5, "bearing_sigma_deg": 4.0,
  "elevation_deg": 8.0,
  "tdoa_ref": "evt-000123",        // shared id for the same sound across nodes, if matched
  "extra": {"f0_hz": 0}            // optional sensor-specific fields
}
```

### 14.2 Track message (D → E)

```json
{
  "msg_type": "track",
  "track_id": "TRK-0042",
  "t_utc": "2026-11-28T03:14:20Z",
  "state": {"lat": 45.10, "lon": 28.50, "alt_m": 150, "speed_mps": 48, "heading_deg": 150},
  "cov_m": [[400, 0], [0, 400]],
  "class": "drone_fixed_wing", "p_real": 0.78,
  "confirmations": ["AC-03", "AC-05", "CAM-01"],
  "prediction": [
    {"dt_s": 60,  "lat": 45.07, "lon": 28.54, "radius90_m": 600},
    {"dt_s": 300, "lat": 44.95, "lon": 28.70, "radius90_m": 3500}
  ],
  "threatened_sites": [
    {"site_id": "S-017", "p_reach_10min": 0.41, "eta_s": 420, "tier": 1}
  ]
}
```

### 14.3 Site record (A → D, E)

```json
{
  "type": "Feature",
  "properties": {
    "site_id": "S-017", "name": "…", "category": "fuel_storage",
    "C": {"C1": 0.6, "C2": 0.9, "C3": 0.8, "C4": 0.7, "C5": 0.5, "C6": 0.9, "C7": 0.4},
    "score": 72.5, "tier": 1, "rank_p05": 3, "rank_p95": 9, "p_tier1": 0.93,
    "ring_m": 3000
  },
  "geometry": {"type": "Polygon", "coordinates": [[…]]}
}
```

**Conventions:** times in UTC ISO-8601; coordinates WGS84 (EPSG:4326) for exchange, a metric projection (e.g. UTM 35N, EPSG:32635) for computations; distances in metres.

---

## 15. Outside judges: how we prove each part works

| Module | Judge (not us) | Pass mark for the hackathon |
|---|---|---|
| A — Tiers | Mentor's blind ranking (Spearman ρ); back-test vs. 2026 incidents; Monte Carlo robustness | ρ ≥ 0.7; incident sites in top tier band; robust Tier 1 list |
| B — Acoustic | Held-out recordings; loudspeaker field test; PPS vs. NTP sync test | recall ≥ 0.9; < 30 m error at 300 m; sync < 1 ms |
| C — Vision | Held-out mAP; 1 h empty-sky false-alarm test | mAP@0.5 reported per class; < 1 FP/h after tracking |
| D — Tracking | Held-out simulated tracks; cone coverage test; vs. straight-line baseline | beats baseline at 2 and 5 min; 90% cone covers 85–95% |
| E — System | End-to-end replay of a scripted incursion | alert raised, correct site, ETA error < 30% |

**Rule:** report real numbers, even if a target is missed. "We hit 22 m instead of 30 m" and "we missed: 0.62 instead of 0.7, here's why" are both strong. Invented numbers are fatal.

---

## 16. Hackathon timeline

*(Adjust to the actual event length; assumes ~48 h.)*

| Time | Everyone | Omar (A) | Ciobo (B) | Flavius (C) | Voicu (D) |
|---|---|---|---|---|---|
| **H0–H2** | Lock §14 contracts, repo, roles, demo story | OSM extract for Dobrogea | Order/assemble parts, GNSS PPS working | Download datasets, baseline YOLO running | Simulator skeleton |
| **H2–H8** | | Criteria C1–C5 computed; first map | Audio capture + timestamps; DOA on one node | Fine-tune on Anti-UAV / Drone-vs-Bird | Constant-velocity KF on simulated tracks |
| **H8–H16** | Mid-point integration: fake detections → tracker → map | AHP weights with mentor; tiers; sensitivity | Classifier trained; detection messages sent | Tracking filter (ByteTrack); FP test | IMM / particle filter; threatened-site estimate |
| **H16–H24** | **Integration #1: end-to-end with recorded data** | Node placement (MCLP) + coverage curve | Loudspeaker localisation test (2–3 nodes or simulated) | Live webcam demo; IR if available | Cone calibration, baseline comparison |
| **H24–H32** | Sleep in shifts | Damage-mapping workflow (Sentinel-1 before/after) | GNSS health / OSNMA status in messages | Synthetic fixed-wing data | Dashboard backend |
| **H32–H40** | **Integration #2: scripted incursion replay** | Dashboard map polish | Error-budget chart | Confusion matrix chart | Evaluation notebook |
| **H40–H46** | Pitch deck, rehearsal ×3, Q&A drill (§21) | Method slide | Hardware slide + cost | Vision slide | Tracking slide |
| **H46–H48** | Buffer, record backup demo video | | | | |

**Golden rule:** at every integration point, **a working fake beats a broken real**. Keep simulated fallbacks for every sensor.

---

## 17. Demo script

**Total ≈ 5 minutes. Rehearse it.**

1. **(0:00) Hook.** *"20 August 2026: an explosive drone a few hundred metres from Neptun Deep. June: a drone explodes in Constanța port — and our coastal system couldn't see it."* One photo/map.
2. **(0:30) The gap.** Military protects military sites; refineries, ports, substations are blind. Decoys + zig-zags make it worse.
3. **(1:00) The map.** Omar shows Dobrogea: sites coloured by tier, rings, approach corridors from the Danube. *"Built from Copernicus and open data. Robust to how we weight it."*
4. **(1:45) The sensor.** Ciobo holds up a node. Plays a drone sound from a phone/speaker → detection appears live. *"€400. Galileo keeps every node on the same microsecond, EGNOS gives its position, OSNMA proves it wasn't spoofed."*
5. **(2:30) The confirmation.** Flavius: camera confirms drone vs. gull.
6. **(3:00) The prediction.** Voicu replays a scripted incursion: zig-zag track, cone, *"62% heading to site S-017, ETA 7 min"* → 🔴 alert to operator + MApN.
7. **(3:45) After impact.** Sentinel-1 before/after change map → damage report.
8. **(4:15) Business & next steps.** Cost curve (nodes vs. coverage), who pays, pilot ask.
9. **(4:45) Close.** *"We don't shoot drones down. We make sure nobody in Dobrogea is surprised by one."*

**Backup:** recorded video of the full demo in case live hardware fails.

---

## 18. Business model: who pays

### 18.1 Customers

| Segment | Offer | Price logic (to validate) |
|---|---|---|
| **Critical-infrastructure operators** (port, refinery, energy, gas) | Sensor nodes + monitoring subscription per site; tier report | Hardware at cost + annual SaaS per site, scaled by tier |
| **State** (MApN, STS, MAI) | Regional network feed; GNSS interference map; PRS-ready version | Pilot contract → framework agreement |
| **Insurers** | Tier scores + post-incident damage reports | Per-report or data licence |
| **EU** | Black Sea Maritime Security Hub (Constanța/Varna, up to ~€50 M, target 2027), European Defence Fund, Horizon Europe, EUSPA calls | Grants for pilot and scale-up |

### 18.2 Cost model (to compute from Module A's coverage curve)

```
Cost(region) = N_nodes × (hardware ≈ €400–500 + install ≈ €200)
             + server & ops per year
             + monitoring staff (or operator's own staff)
```

Example to fill: *"Covering all Tier 1 and 2 sites in Dobrogea needs ~N nodes ≈ €X — less than one interceptor missile."* (Use a real public figure for an interceptor cost and cite it, or skip the comparison.)

### 18.3 Why us vs. alternatives

| Alternative | Problem |
|---|---|
| Military radar / air defence | Expensive, protects military priorities, not civilian sites |
| Commercial counter-drone systems | Expensive per site, usually focused on small quadcopters, often include jamming (illegal for civilians) |
| Do nothing | Operators learn from the impact |
| **Us** | Cheap, passive, legal, tier-prioritised, EU-space-backed, evidence-grade |

---

## 19. Legal and ethical position

- **Passive sensing only.** Microphones and cameras receive; nothing is transmitted against the drone. No jamming, no spoofing — those are military-only and would endanger ships and aircraft in an area already heavily affected by GNSS interference.
- **Privacy (GDPR).** Cameras point at the sky; audio is processed on the node; only detections leave the node, not raw audio/video (except clips around a confirmed alert, retained under a defined policy).
- **Hand-off, not engagement.** The system recommends; MApN decides.
- **Attribution.** We record; the state attributes. Use "suspected" in all public material.
- **Sensitive data.** Site tiers are sensitive for real deployments — in the hackathon use only public data; in production, tier maps are shared only with authorised users.
- **Drone flights for testing.** Follow AACR (Romanian Civil Aeronautical Authority) rules; prefer loudspeaker playback over real flights near infrastructure.

---

## 20. Risks and mitigations

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Judges say "not enough space data" | Medium | High | §8 table on a slide; demo shows Galileo sync, OSNMA status, Copernicus map and damage workflow explicitly |
| Judges say "this is a military problem" | Medium | High | Civilian user, passive, hand-off to MApN, crime use cases (smuggling drones) |
| Hardware doesn't arrive / breaks | Medium | High | Simulated nodes from recorded audio; backup video |
| No fixed-wing attack-drone training data | High | Medium | Synthetic data + small-engine recordings; state the limitation |
| Too many false alarms in demo | Medium | High | Two-sensor confirmation rule; demo on curated replay |
| GNSS PPS / OSNMA setup takes too long | Medium | Medium | Show PPS sync first (easier); OSNMA status from receiver if supported, else explain the roadmap |
| Integration fails late | Medium | High | §14 contracts on day one; integration at H8, H16, H24, H32 |
| Numbers in pitch are wrong | Medium | High | Cite sources; verify against official releases; use only Romania/Black Sea numbers |
| Scope creep (sea drones, dark ships) | High | Medium | Put them in "next steps" slide only |

---

## 21. Questions judges will ask, with answers

1. **"Why not just use satellites to see the drones?"** — Sentinels revisit every few days and drones fly for minutes. Satellites map what to protect and document damage; Galileo makes the ground sensors work.
2. **"Ukraine already has acoustic sensors — what's new?"** — Applying it to Romanian civilian infrastructure, prioritised by a Copernicus-based tier map, with Galileo OSNMA authentication against spoofing, and an operator-facing alert plus evidence chain.
3. **"How do you handle decoys?"** — We don't need to tell decoy from real to warn; we give a confidence and the threatened site. Acoustic + visual signatures may help separate classes over time; we report this as a research question, not a solved problem.
4. **"What if GNSS is jammed at the sensor?"** — The node detects it, flags it, and keeps time on a disciplined local oscillator for a holdover period; the tracker down-weights that node. The jamming report itself is useful intelligence for STS.
5. **"How many false alarms?"** — Show the measured number from §15 and the two-sensor rule.
6. **"Who pays?"** — Operators per site; state pilot; EU Black Sea hub and EDF. Show the cost curve.
7. **"Is it legal?"** — Passive sensing only; GDPR by design; no countermeasures.
8. **"Why should STS care?"** — National GNSS interference map from distributed sensors; natural path to Galileo PRS-based time for state deployments.
9. **"What's next?"** — Pilot at one port or terminal; sea-drone module (hydrophones); integration with MApN and the EU hub.
10. **"How do you know your tiers are right?"** — AHP with expert input, Monte Carlo sensitivity, back-test on 2026 incidents.

---

## 22. Open decisions (next grilling round)

These are still unsettled — decide them as a team:

1. **Demo pilot site:** which single site is the story (Constanța port? Petromidia? Neptun Deep onshore)?
2. **Number of real hardware nodes** you can build (1, 3, more?) and what is simulated.
3. **Which GNSS receiver** — and does it actually expose OSNMA status? (Check before buying.)
4. **Thermal camera:** in or out?
5. **Who owns Module E** (fusion + dashboard)?
6. **Mentor involvement:** will they fill the AHP matrix and do the blind ranking?
7. **Product name** and one-line tagline.
8. **Pitch language:** English, Romanian, or both?
9. **Do we keep a "crime" use case** (smuggling drones across the Danube/Prut) in the pitch to match the theme name?
10. **Which numbers we cite** after verification.

---

## 23. Glossary

| Term | Meaning |
|---|---|
| **AHP** | Analytic Hierarchy Process — method to derive criterion weights from pairwise comparisons |
| **AIS** | Automatic Identification System — ships broadcast identity and position |
| **CLMS** | Copernicus Land Monitoring Service |
| **DOA** | Direction of arrival — bearing of a sound from a mic array |
| **EGNOS** | European augmentation system — improves GNSS accuracy and gives integrity warnings |
| **EKF / UKF** | Extended / Unscented Kalman filter — versions for non-linear measurements |
| **GCC-PHAT** | Generalised cross-correlation with phase transform — standard method to estimate time delay between microphones |
| **GNSS** | Global Navigation Satellite System (GPS, Galileo, …) |
| **IMM** | Interacting Multiple Model — tracker that mixes several motion models |
| **Jamming** | Drowning GNSS signals in noise so receivers lose position |
| **Kalman filter** | Recursive estimator that combines a motion model with noisy measurements |
| **mAP** | Mean average precision — standard detection accuracy metric |
| **MCDA** | Multi-criteria decision analysis |
| **MCLP** | Maximal Covering Location Problem — where to put N sensors to cover the most value |
| **OSNMA** | Galileo Open Service Navigation Message Authentication — lets receivers verify signals are genuine |
| **PPS** | Pulse per second — precise timing pulse from a GNSS receiver |
| **PRS** | Galileo Public Regulated Service — encrypted, jamming-resistant service for governments |
| **SAR** | Synthetic Aperture Radar (Sentinel-1) |
| **Spoofing** | Sending fake GNSS signals so receivers compute a wrong position/time |
| **TDOA** | Time difference of arrival — locating a source from arrival time differences at several sensors |

---

## 24. Sources and tools

> Collected 27 Nov 2026. Re-open and verify before citing.

### Incidents and context
- Wikipedia — 2026 drone incidents in Romania: https://en.wikipedia.org/wiki/2026_drone_incidents_in_Romania
- Radio Romania International — Russian drones, a recurring threat: https://www.rri.ro/en/news-and-current-affairs/today-in-the-news/russian-drones-a-recurring-threat-id1010463.html
- Insurance Journal — marine drone near Neptun Deep: https://www.insurancejournal.com/news/international/2026/08/20/882297.htm
- RTÉ — Romania destroys sea drone: https://www.rte.ie/news/2026/0820/1588649-romania-destroys-sea-drone-eu-slams-escalating-threats/
- Spotmedia — why SCOMAR missed the Constanța drone: https://spotmedia.ro/en/news/news/romanias-interior-ministry-explains-why-the-scomar-system-failed-to-detect-the-drone-that-exploded-in-the-port-of-constanta-it-is-not-a-military-anti-drone-system
- Maritime Executive — ships hit off Romania: https://maritime-executive.com/article/three-more-ships-hit-by-drone-strikes-off-coast-of-romania
- Seatrade — four ships hit near Romanian coast: https://www.seatrade-maritime.com/security/black-sea-drone-strikes-hit-four-ships-near-romanian-coast
- Maritime Security Forum — protecting offshore platforms: https://www.forumulsecuritatiimaritime.ro/integrated-military-cooperation-for-the-protection-of-offshore-energy-platforms-in-the-black-sea/
- SSBCrack — NATO on incident surge: https://news.ssbcrack.com/black-sea-incidents-surge-raising-risks-for-nato-and-global-trade/

### GNSS interference
- Spire — GNSS interference over the Black Sea and Romania: https://spire.com/blog/space-reconnaissance/gnss-interference-report-black-sea-romanian-airspace/
- gpsinterference.com — Romania: https://gpsinterference.com/region/romania
- IMCA Information Note 1730: https://www.imca-int.com/umbraco/surface/downloaddocument/download/?documentKey=76253923-48fd-479a-b310-acc28e711c64

### Institutions and funding
- Government Decision HG 412/2023 on Galileo PRS (STS role): https://rosa.ro/docs/legislatie/HG_412_04.05.2023_PRS.pdf
- EU Perspectives — Black Sea security hub 2027: https://euperspectives.eu/2026/11/eu-black-sea-security-hub-2027/
- Defence Matters — €50 M hub: https://defencematters.eu/eu-black-sea-security-hub-50-million-romania-bulgaria/

### EU space data and services
- Copernicus Data Space Ecosystem & Browser: https://dataspace.copernicus.eu · https://browser.dataspace.copernicus.eu
- Copernicus Land Monitoring Service: https://land.copernicus.eu
- Copernicus Emergency Management Service: https://emergency.copernicus.eu
- Copernicus DEM: available via Copernicus Data Space
- EUSPA (Galileo, EGNOS, OSNMA info): https://www.euspa.europa.eu
- Galileo Service Centre (OSNMA documentation): https://www.gsc-europa.eu
- EGNOS user support: https://egnos-user-support.essp-sas.eu

### Software
- Geospatial: GeoPandas, Shapely, Rasterio, OSMnx / Overpass API, QGIS, openEO, Sentinel Hub
- Audio: librosa, pyroomacoustics (DOA, GCC-PHAT), PyTorch / TensorFlow
- Vision: Ultralytics YOLO, SAHI, ByteTrack / BoT-SORT
- Tracking: FilterPy, Stone Soup
- GNSS timing: gpsd, chrony (PPS), u-center / receiver tools
- Dashboard: FastAPI, Leaflet / MapLibre, Streamlit, kepler.gl

### Datasets (check licences)
- Drone audio: Al-Emadi et al. drone audio dataset (GitHub); DREGON
- Negatives: ESC-50, UrbanSound8K
- Vision: Anti-UAV, Drone-vs-Bird, DUT Anti-UAV
- Population: GHSL (JRC), Eurostat population grid
- Land cover: CORINE Land Cover, Urban Atlas
