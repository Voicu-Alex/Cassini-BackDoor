# Dobrogea Shield — Project Plan

> **Working name:** *Dobrogea Shield* (rename freely).
> **Hackathon:** CASSINI — Countering transnational crime and terrorism with EU space data.
> **Team:** Ciobo (edge hardware node configuration, sensor gathering & Kinéis satellite uplink) · Flavius (Spaceborne YOLO11s Sentinel-1 SAR dark-vessel detector, H3 jamming forecaster & post-satellite acoustic ML: drone type + explosive payload/decoy detection) · Omar (critical-site mapping & tiering) · Voicu (trajectory prediction).
> **Status:** decisions from the grilling session, round 1 — all six accepted (see §2); updated 28 Nov 2026 with Spaceborne YOLO11 Sentinel-1 SAR dark-vessel/RFI pipeline (`Machine Learning/`) and 23-byte Kinéis acoustic payload ML (ground cameras `Mod C4` removed).
> **Date:** 28 November 2026.

---

> **Rules and interfaces:** every agent session in this repo follows [`AGENTS.md`](AGENTS.md). The interfaces between modules (the 23-byte frame, the messages, the shared files and enums) are defined only in [`docs/CONTRACTS.md`](docs/CONTRACTS.md), and §14 links to it. Decisions and their reasons are logged in [`docs/DECISIONS.md`](docs/DECISIONS.md).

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
10. [Module B — Hardware node configuration, sensor gathering & Kinéis uplink (Ciobo)](#10-module-b--hardware-node-configuration-sensor-gathering--kinéis-uplink-ciobo)
11. [Module C — Spaceborne YOLO11 (Sentinel-1 SAR) + Post-Satellite Acoustic Payload ML (Flavius)](#11-module-c--spaceborne-yolo11-sentinel-1-sar--post-satellite-acoustic-payload-ml-flavius)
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

Russian drones attacking Ukrainian Danube ports keep crossing into Romania, sea drones have come within metres of the Neptun Deep gas platform, and Romania's coastal surveillance (SCOMAR) cannot see drones. Military air defence cannot cover every refinery, port and pipeline in Dobrogea. **Dobrogea Shield** is a two-layer, EU-space-backed early-warning system: **from space**, a fine-tuned **Ultralytics YOLO11 detector on Copernicus Sentinel-1 radar** spots AIS-dark vessels (`96.6%` recall, `0%` false alarms) and maps where military electronic warfare blinds satellite radar, while a **LightGBM H3 forecaster** predicts next week's GNSS jamming spikes (flagging Neptun Deep #2 and the Danube Delta #4) and a Copernicus land/population map ranks every critical site by tier; **on the ground and offshore**, right inside those satellite blind spots, cheap passive acoustic hardware nodes **synchronised and positioned with Galileo and EGNOS** extract compact 23-byte spectral fingerprints relayed via **Kinéis LEO satellites**; our cloud **Acoustic ML engine** classifies the drone type and **detects whether the drone carries an explosive payload or is an unarmed decoy** from its de-Dopplerized motor harmonics; and a Kalman tracker predicts where each drone is heading to alert operators and MApN minutes earlier. After an incident, Sentinel-1/2 change detection documents the damage for insurers and prosecutors.

**One sentence for the stage:** *"We don't shoot drones down. We make sure nobody in Dobrogea is surprised by one."*

---

## 2. Decisions locked so far

| # | Decision | Choice |
|---|---|---|
| Q1 | Primary user | **Critical-infrastructure operators** (port, refinery, energy, gas). Alerts go to MApN and police. |
| Q2 | Detect vs. neutralise | **Detect, predict, warn, recommend** — hand off to the military. Neutralisation is explicitly out of scope. |
| Q3 | Threats in scope | **Air drones** (Shahed/Geran attack drones, Gerbera decoys, FPV/quadcopters — **loaded with explosive payloads vs. unloaded**) + **AIS-dark vessels & EW blind spots** from Sentinel-1 SAR (`Machine Learning/`). |
| Q4 | Area | **Dobrogea & Black Sea**: Constanța–Tulcea coast, Romanian Danube bank, and Black Sea H3 hexagonal grid (incl. Neptun Deep). |
| Q5 | Role of EU space tech | **Backbone**: Copernicus Sentinel-1/2 (YOLO11 SAR dark ships, RFI maps, site tiering, damage), Galileo (PPS timing, OSNMA anti-spoofing), EGNOS, and **Kinéis LEO satellite IoT connectivity**. |
| Q6 | Grover's algorithm | **Replaced** by a Kalman / IMM / particle filter. |
| Q7 | Sensors, YOLO & ML split | **Ciobo (Mod B)** owns the edge hardware node (acoustic + environmental sensors only), 5-gate edge noise filtering & 23-byte Kinéis satellite uplink; **Flavius (Mod C)** owns the **Spaceborne Ultralytics YOLO11s Sentinel-1 SAR dark-vessel detector**, the **H3 GNSS jamming/incident forecaster**, and the **post-satellite Acoustic ML model** (drone type + explosive payload/decoy detection). Ground cameras (`Mod C4`) are excluded. |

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

- **Macro Space Intelligence Layer (`Machine Learning/` — Flavius):**
  - **Ultralytics YOLO11s Sentinel-1 SAR Vessel Detector (`models/blacksea_vessel_yolo11s.onnx`)** fused with Sentinel-2 SCL water masks and Global Fishing Watch AIS to flag **AIS-dark vessels** (`mAP@50 = 0.88`, `96.6%` recall, `0%` empty-sea false alarms) and **C-band Radar RFI blind spots** where military emitters blind Sentinel-1.
  - **H3 Hexagonal LightGBM Next-Week Forecaster (`src/ml/forecast.py`)** predicting **GNSS jamming spikes** (`41.9%` precision@20 — flagging Neptun Deep #2 and Sfântu Gheorghe #4) and recurring drone incident hotspots (`next_week_watchlist.csv`) to guide where in-situ Kinéis sensors are placed first.
- **Critical-Site Map & Importance Tiers (`Module A` — Omar):** Dobrogea infrastructure ranked into Tiers 1–3 using Copernicus + OSM + H3 threat exposure, with MCLP sensor placement.
- **Acoustic & Environmental Hardware Node + 23-Byte Kinéis Satellite Uplink (`Module B` — Ciobo):** Galileo-PPS-timed edge hardware node (Grove Kit + Kinéis KIM1 + mic + `DHT20`/`BMP280`/`LIS3DHTR`) running 5-gate edge noise filtering, extracting a **23-byte (184-bit) spectral & weather fingerprint**, and beaming it via Kinéis LEO satellites.
- **Post-Satellite Acoustic ML (`Module C2/C3` — Flavius):**
  - Cloud ML model decoding the 23-byte Kinéis packets to classify **drone type** (fixed-wing Shahed vs. multirotor vs. non-drone) AND **explosive payload status** (**`armed_or_loaded`** vs. **`unloaded_or_decoy`**).
- **Trajectory Prediction (`Module D` — Voicu):** Kalman / IMM / particle filter with uncertainty cone, threatened site, ETA, and velocity feedback for Doppler correction.
- **Fusion, Alert Dashboard & Post-Impact Sentinel-1/2 Damage Mapping (`Module E` — Shared).**

### Explicitly out of scope (say this on stage)

- **Neutralisation** of any kind: jamming, spoofing, interception, lasers, nets. Military-only, and spoofing endangers civilian ships and aircraft.
- **Ground optical / thermal cameras (`Mod C4`)** — our computer vision (`YOLO11s`) runs on **Copernicus Sentinel-1 Satellite Radar** to find offshore dark vessels and radar blind spots, while our ground/buoy hardware nodes use **100% passive acoustic + environmental sensors** relayed via 23-byte Kinéis satellite frames.
- **Sub-surface sea drones** — hydrophones. Next phase.
- **Attribution** of who launched a drone.
- **Tracking flying drones directly from satellite images** — Sentinels revisit every few days and have 10 m pixels; satellites find **AIS-dark motherships, radar/GNSS jamming blind spots, and critical sites**, while our **Galileo-timed Kinéis acoustic nodes** track the flying drones inside those blind spots.

---

## 7. System architecture

```
 ┌──────────────────────────────────────────────────────────────────────────────┐
 │ LAYER 1 — MACRO SPACE INTELLIGENCE (Copernicus + YOLO11 + H3 Forecaster)     │
 │ • Sentinel-1 SAR + Sentinel-2 SCL + GFW AIS → YOLO11s Dark-Vessel Detector   │
 │   (mAP50=0.94, 100% chip recall, 0% FP) + C-Band Radar RFI Blind-Spot Map    │
 │ • GDELT + GPSJam + NAVAREA → H3 GBDT Next-Week Jamming & Threat Forecast     │
 └──────────────────────────────────────┬───────────────────────────────────────┘
                                        │ next_week_watchlist.csv, sar_vessel_scan.csv,
                                        │ Copernicus Sentinel-2/CLMS/DEM + OSM
                                        ▼
                        ┌──────────────────────────────┐
                        │ A. SITE MAP & TIERS (Omar)   │──── where to put sensors
                        └───────────────┬──────────────┘
                                        │ sites.geojson + nodes_plan.geojson
                                        ▼
 ┌──────────────────────────────────────────────────────────────────────────────┐
 │ B. HARDWARE NODE & KINÉIS SATELLITE UPLINK (Ciobo)                           │
 │ • Grove Kit + Mic + Weather (DHT20/BMP280) + IMU (LIS3DHTR)                  │
 │ • Galileo PPS microsecond sync + EGNOS pos + OSNMA status                    │
 │ • Edge Noise Gates 1–2 + FFT feature extraction (f0, Δf/Δt, H1..H4, DOA, ToA)│
 │ • Packs optimal 23-Byte (184-bit) frame → Kinéis KIM1 (401 MHz UHF)          │
 └──────────────────────────────────────┬───────────────────────────────────────┘
                                        │ 23-Byte Kinéis Satellite Packet
                                        │ (via Verhaert Connect MQTT + ABCL)
                                        ▼
 ┌──────────────────────────────────────────────────────────────────────────────┐
 │ C. SPACEBORNE YOLO11 (SAR) & POST-SATELLITE ACOUSTIC PAYLOAD ML (Flavius)    │
 │ • C1 (Space YOLO11): Sentinel-1 SAR dark vessels & offshore launch priors    │
 │ • C2 (Acoustic ML Head 1): Drone Type (Shahed fixed-wing / multirotor /      │
 │   aircraft / vehicle / wind) + Cloud Noise Gates 3–4                         │
 │ • C3 (Acoustic ML Head 2): De-Dopplerized BPF & Harmonic Payload Analyzer →  │
 │   Armed (Explosive Payload) vs. Unloaded / Gerbera Decoy                     │
 └──────────────────────────────────────┬───────────────────────────────────────┘
                                        │ Detection JSON (§14.1: time, pos/bearing,
                                        │ class, payload_assessment, GNSS status)
                                        ▼
                     ┌──────────────────────────────────┐
                     │ D. TRACKER & PREDICTION (Voicu)  │
                     │ • Kalman / IMM / Particle filter │
                     │ • Velocity feedback for Doppler  │
                     │ → track, future cone,            │
                     │   threatened site, ETA           │
                     └──────────────────┬───────────────┘
                                        ▼
                     ┌──────────────────────────────────┐
                     │ E. FUSION + ALERTS (Shared)      │
                     │ risk = P(real)×W(payload)×tier   │
                     │ dashboard, SMS/API to            │
                     │ operator, MApN, STS, ISU         │
                     └──────────────────┬───────────────┘
                                        ▼
                     ┌──────────────────────────────────┐
                     │ AFTER IMPACT: Sentinel-1/2       │
                     │ change detection → damage        │
                     │ report (insurer, DIICOT)         │
                     └──────────────────────────────────┘
```

**Design principles**

1. **Cheap and many, not expensive and few.** Many €200–500 acoustic nodes beat one €2M radar for coverage of civilian sites.
2. **Split-compute across space.** Simple edge hardware extracts a compact 23-byte Fourier/environmental fingerprint and beams it over Kinéis LEO satellites; heavy ML classification and payload weight analysis run in the cloud.
3. **Every number has a confidence — including payload status.** No bare "DRONE!" alerts; we report drone class, confidence, and whether it carries an explosive payload or is a decoy.
4. **Tier-weighted & payload-prioritised.** An armed drone heading toward a Tier 1 site triggers immediate priority alerting.
5. **Trust the clock and the position.** Every node proves its time and position via Galileo (OSNMA) and flags GNSS interference — because the adversary jams GNSS.
6. **Record everything.** Time-stamped logs = evidence.

---

## 8. Where EU space technology sits (the judges' checklist)

| EU / Space system | What we use | Module | Why it's essential, not decorative |
|---|---|---|---|
| **Copernicus Sentinel-2** (optical, 10 m) | Identify and verify critical sites; land use around them; recent changes (new tanks, expansions) | A | Builds the tier map independently of operator self-reporting |
| **Copernicus Land Monitoring Service** (CORINE Land Cover, Urban Atlas, Imperviousness, High-Resolution Layers) | Population exposure, urban fabric around each site | A | Feeds the "harm to people" criterion |
| **Copernicus Sentinel-1** (radar) | Post-impact change detection, fires/oil slicks, works through cloud & at night | E | Independent damage evidence within days |
| **Copernicus Emergency Management Service** (rapid mapping) | Activation path for major incidents | E | Official channel already used by Romania |
| **Copernicus DEM** (GLO-30) | Terrain for acoustic propagation and sensor placement | A, B | Where an acoustic node can actually hear |
| **Galileo timing** (PPS from GNSS receiver) | Synchronise all acoustic nodes to microseconds | B | Without common time, no TDOA triangulation |
| **Galileo OSNMA** | Authenticate each node's time & position | B, E | Adversary jams/spoofs GNSS — our sensors must prove they aren't fooled |
| **EGNOS** | Integrity & improved accuracy of each node's position | B | Node position error directly becomes drone position error |
| **Kinéis LEO Satellite IoT** (KIM1 module, 401 MHz UHF) | Relays 23-byte (184-bit) compressed acoustic & environmental feature vectors from edge hardware nodes to Verhaert Connect MQTT | B, C | Jam-resistant, off-grid satellite backhaul from remote Danube Delta / coastal nodes to the cloud ML engine |
| **Galileo PRS** (future) | Jamming-resistant government-grade time for state deployments | Roadmap | STS is PRS administrator in Romania — natural partner |

**Pitch line:** *"Copernicus tells us what to protect. Galileo and EGNOS let a hundred cheap acoustic sensors act as one instrument. Kinéis satellites bring their 23-byte acoustic fingerprints to our cloud ML engine even when cellular networks are jammed."*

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

**Score: threat × consequence** (built in `module_a/build.py`; decision [0019](docs/decisions/0019-multiplicative-site-risk.md) replaces the earlier weighted sum, which is still computed as a baseline):

```
S(site) = 100 × [ (1 − w7) · T · Cons · Need  +  w7 · C7 ]        w7 = 0.1
T    = 0.2 + 0.8 · (0.8 · Reach + 0.2 · Spillover), normalised; stored as C5 (decision 0037)
Reach     = how easily a drone gets there: distance to the Danube border and the coast, C1 watchlist
            and hotspot cells, and dark vessels outside C1's control areas
Spillover = where drones have been coming down: incident density (20 km kernel), each incident
            halving in weight every 60 days (decision 0040)
Cons = AHP-weighted mean of C1, C2, C3, C4
Need = 1 − 0.5 · C6
```
An asset with nothing behind it scores low however many people live nearby, and so does a big asset nobody threatens. C7 is added on its own so that a target chosen to cause panic never scores 0. The values for each criterion are placeholders (decision [0022](docs/decisions/0022-criteria-placeholders-and-tiers.md)).

**Weights with AHP (Analytic Hierarchy Process), team only** (decision [0020](docs/decisions/0020-team-ahp-no-mentor.md)):
1. AHP weighs the four consequence criteria C1–C4. Each team member copies `module_a/ahp/template.csv` to `module_a/ahp/<name>.csv` and fills in the upper triangle on Saaty's 1–9 scale ("C1 is 5× more important than C3").
2. The four matrices are combined with the element-wise geometric mean, then the principal eigenvector gives the weights.
3. Check the **consistency ratio CR < 0.10**; if not, revisit the comparisons.
4. There is no mentor input.

**Team weights:** C1 0.344 · C2 0.240 · C3 0.255 · C4 0.161, CR 0.013. Four files but two judgements: Voicu's is a copy of Omar's and Flavius's of Ciobo's, with their approval, and Ciobo's was filled in by his agent (decision [0072](docs/decisions/0072-team-ahp-matrices-two-judgements.md)). They replace the placeholder C1 0.333 · C2 0.267 · C3 0.200 · C4 0.200; Tier 1 is unchanged and 7 sites move between Tiers 2 and 3.

**Tiers** (cut-offs by quantile of the base run, decision 0022; first run: S ≥ 26.2 and S ≥ 20.5):
- **Tier 1** (top 15 %): permanent sensor coverage, alert immediately, MApN cued.
- **Tier 2** (next 35 %): sensor coverage on approach corridors, alert operator.
- **Tier 3** (the rest): covered by regional nodes only, log and inform.
- **Override:** nuclear and anything with C2 ≥ 0.9 and C1 ≥ 0.7 is Tier 1 regardless.

**Spillover exposure:** settlements near the Danube border, where drones aimed at Ukraine come down, are scored as population × Spillover in a separate layer for ISU, not as sites (decision [0024](docs/decisions/0024-spillover-layer.md)).

**Zones of interest:** a site with an incident within 15 km in the last 30 days is flagged in `zones_of_interest.geojson`. The flag never changes the score or the tier; Module E can use it to raise alert sensitivity (decision [0040](docs/decisions/0040-recency-weighting-and-zones-of-interest.md)).

### 9.5 Sensitivity analysis (Depth — don't skip)

A ranking that flips when you nudge a weight is worthless. Run:

1. **Monte Carlo on weights and threat:** sample 10 000 weight vectors around the AHP weights (Dirichlet distribution, concentration 50). Draw the threat bandwidth from U(12, 30) km and the floor from U(0.1, 0.3) in the same runs, then recompute ranks.
2. Report for each site: **5–95% rank interval and % of runs in Tier 1** (`rank_p05`, `rank_p95`, `p_tier1` in `sites.geojson`).
3. Sites that are Tier 1 in > 90% of runs = **robust Tier 1**. On the map, robust sites are solid. Unstable ones have a dashed outline and a light fill, because folium has no hatch fill (decision 0025).

### 9.6 Sensor placement (handoff to Ciobo and Flavius)

From the tier map, compute where acoustic nodes should go. Built in `module_a/place_nodes.py`, which runs after `build.py` and reads `out/sites.geojson`. Every value is a placeholder with its own decision (0041–0053). The aim is that no attack reaches an important site without a confirmed alert at least a minute before impact, and a red team checks that on every run.

1. **Protection ring and approach corridors** (decisions [0043](docs/decisions/0043-ring-points-and-direction-weights.md), [0044](docs/decisions/0044-placement-tier-weights.md)):
   - Each Tier 1/2 ring (`ring_m`: 5 km and 3 km) gets 36 points, one every 10°.
   - A point is weighted by the threat direction: `cos²` lobes toward the nearest border point, toward the coast (× 0.6) and toward the C1 watchlist and hotspot cells (× cell weight × e^(−d/30 km)), with a floor of 0.2. Then × the tier weight: Tier 1 = 3, Tier 2 = 1, Tier 3 = 0.
2. **Our sensor, measured** (decision [0052](docs/decisions/0052-measured-sensor-model.md)):
   - Synthetic Shahed, Gerbera and multirotor passes are flown through Module C's synthesiser and the node's gate 1–2 DSP over coastal backgrounds, on a normal coast and one 10 dB louder.
   - The result is P(frame) per second against distance. No extrapolation beyond the data; background alone sent 0 frames.
   - On a normal coast, a Shahed-class drone gets a frame in ≥ 50 % of seconds out to 2.4 km, a Gerbera decoy to 0.6 km. A small multirotor is heard less than half the time even within 250 m.
   - The planning reach is for a drone 500 m above the ground (2,320 m in the first run). Terrain line of sight from Copernicus DEM GLO-90 applies (decisions [0042](docs/decisions/0042-line-of-sight.md), [0047](docs/decisions/0047-dem-glo90-aws.md)). Candidates lie on a 500 m land grid (decision [0045](docs/decisions/0045-candidate-node-locations.md)).
3. **A plan in three layers** (decisions [0046](docs/decisions/0046-greedy-mclp-and-node-count.md), [0050](docs/decisions/0050-layered-node-plan.md), [0053](docs/decisions/0053-red-team-confirmation-plan.md)). Any prefix of the file is a plan.
   - **Detection:** greedy MCLP to the knee.
   - **Confirmation fill:** every Tier 1 threat-side ring point, and every point all the way round the 24 **focus sites**, is heard by **2 nodes**, because Module E confirms with two (a single node sends 28 false frames an hour, `module_c/README.md`). The focus sites are Cernavodă, the refinery, Portul Constanța, the two Oil Terminal depots, and every Tier 1 site within 30 km of the Danube border.
   - **Triangulation (`role: locate`):** 3 nodes spanning at least 60° on the focus sites' threat side (TDOA).
4. **Red team, the judge** (decision [0053](docs/decisions/0053-red-team-confirmation-plan.md)):
   - Straight attacks on each focus site from every 10°, from 15 km out at 47 m/s, at 50 / 500 / 1,000 m.
   - Each node sends frames with the measured probability. Confirmed when 2 nodes have each sent 4 frames.
   - Pass: ≥ 95 % of land-side attacks confirmed ≥ 60 s before impact, and ≥ 90 % with any one node lost.
   - The planning level runs from sparse to dense, and the sparsest one that passes is kept. Sea-side attacks are reported apart, because land nodes can only hear them from the shore.
5. **Output:** `out/nodes_plan.geojson` (contract: [docs/CONTRACTS.md](docs/CONTRACTS.md#nodes_plangeojson-hop-1)), `out/coverage_curve.png` (the **cost curve**), `out/nodes_report.md` (red team, per-site results), and the sensor layers of `out/map.html` (decisions [0051](docs/decisions/0051-node-preview-map-display.md), [0054](docs/decisions/0054-one-module-a-map.md)). First run, all synthetic:
   - **199 nodes. 23 of 24 focus sites pass:** 100 % of land-side attacks are confirmed ≥ 60 s before impact.
   - **Sulina port (S-110) fails** (82.4 % on land, 0 s from its worst direction). It sits in the Danube Delta, where the DEM reads 0 m and the sea filter removes every candidate node. Fixing it needs candidates placed by hand on Sulina's town and jetties.
   - Against the same judge, the previous method (81 nodes, 2 km disc, one node counts) stops 80.7 % of attacks; this plan stops 97.5 %.
   - **Still open:**
     - Shahed on a coast 10 dB louder: 88.6 %;
     - Gerbera decoys: 86.3 %, and 23.3 % on a loud coast;
     - small multirotors, which perimeter nodes can't cover.
   - The warning assumes a terrestrial alert link. Kinéis alone waits 5–15 min for a pass (WEAKNESSES W1).
   - 199 nodes need an 8-bit `node_id`; the frame has 4 (CONTRACTS open point 7, Ciobo).
6. **Maritime nodes on moored buoys** (`module_a/place_sea.py`, decision [0069](docs/decisions/0069-maritime-buoy-nodes.md); proposed file `out/sea_nodes.geojson`, [CONTRACTS hop 11](docs/CONTRACTS.md#sea_nodesgeojson-hop-11), open point 19):
   - Protects every Tier 1 and critical site that an attack can approach from over the sea (27 sites). Candidates are open-water points; the same node is designed on the measured curve with the background 10 dB louder (reach 1,010 m).
   - Greedy multi-cover, sparse to dense: each sea-side attack must be confirmable by k nodes, land nodes first. Judged by the same red team on sea-side attacks, with 0053's bar.
   - Coastal sites: all 27 pass, including with any one buoy lost. With land nodes only, most of them stood at 8–57 %.
   - **Offshore assets** (decision [0070](docs/decisions/0070-offshore-assets-and-platform-nodes.md)): Neptun Deep, the Ana platform, six OMV Petrom platforms and the Constanța anchorage are targets too. Every platform carries a node on its deck (air mic + hydrophone), and Domino's subsea wells get a hydrophone (not judged). Each goes from 0 % to 100 %. Neptun, Ana and the anchorage are at approximate third-party positions.
   - **Final sea plan: 216 nodes (207 buoys, 8 on platforms, 1 subsea), 36 of 36 targets pass.**
   - **Sulina is fixed:** 100 % over all directions with the buoys (82.0 % with land only).
   - Not modelled: decoys, drone boats and mines at sea, depth, shipping lanes, moorings, power and permits. The open sea and the shipping corridor are left to C1's AIS/SAR layer and to ship-mounted sensors.

### 9.7 How we know the tiers are right (outside judge)

Six checks, pass bars pre-registered in decision [0036](docs/decisions/0036-module-a-preregistered-judges.md), run in `module_a/build.py` and written to `module_a/out/report.md`. Every AUC has a 95% bootstrap CI. The results below are from the run of 2026-11-28, after the two extraction fixes of decision [0039](docs/decisions/0039-extraction-fixes-after-results.md), which also gives the numbers before them.
1. **Spillover back-test:** Spillover built only from incidents before 2026-08-01, scored against incidents after it (within 15 km of the site). **PASS:** 0.764 [0.665, 0.854] against 0.702 for distance to the border alone. The paired CI of the difference (−0.005 to +0.129) includes 0, so the edge is not significant. (The first build tested the full score and failed: 0.655 vs 0.726, decision 0023.)
2. **Stability:** ≥ 80 % of Tier 1 sites with `p_tier1` > 0.9. **PASS**, 83 % (85 % with the placeholder weights). The team AHP needs CR < 0.10: **PASS**, 0.013, from two judgements in four files (decision [0072](docs/decisions/0072-team-ahp-matrices-two-judgements.md)).
3. **Red team** (replaces the mentor's blind ranking, decision 0020): at most 5 sites two tiers away from an attack planner's ranking. **PASS**, 3: one override, plus Tulcea county hospital and a Tulcea wastewater plant, which population and spillover lift.
4. **Schema check** of `sites.geojson` against `docs/CONTRACTS.md`: **PASS**.
5. **Strike targets:** struck vs. unstruck assets on the Ukrainian Danube bank, scored by Cons × Need. Needs ≥ 10 strikes with two independent non-GDELT sources each. **Not run / underpowered:** 2 strikes meet the source rule (`module_a/ref/rejected.csv` lists the other candidates and why each was dropped), and OSM has no port polygons for Reni or Izmail under the tags queried.
6. **Readability:** every Tier 1 site has a "why" line, and a screenshot of the map shows the legend and readable tiers. **PASS.**

An ablation table in `report.md` shows what drives the ranking: dropping Reach changes 66 tiers, dropping Spillover 16.

### 9.8 Tools

- Python: `shapely`, `pyproj`, `numpy`, `scipy` (eigenvectors for AHP), `h3`, `tifffile` (GHSL), `folium` for maps, and Overpass via `requests`. The plan first listed geopandas, rasterio and osmnx; they were left out to avoid GDAL on Windows (decision [0025](docs/decisions/0025-module-a-tooling.md)).
- QGIS for quick visual checks.
- Copernicus Browser / openEO for Sentinel-2 snippets.

### 9.9 Deliverables

- `module_a/out/sites.geojson`: id, name, category, geometry, C1–C7, score, tier, rank interval. **Built** (229 sites from OSM, decisions [0021](docs/decisions/0021-site-list-from-osm.md), [0038](docs/decisions/0038-missing-ports-and-tuzla.md), [0039](docs/decisions/0039-extraction-fixes-after-results.md)).
- `module_a/out/spillover.geojson`: settlements exposed to spillover near the Danube border. **Built; interface proposed** (CONTRACTS open point 14).
- `module_a/out/nodes_plan.geojson`: proposed acoustic node locations, with `coverage_curve.png` (coverage vs. number of nodes) and `nodes_report.md`. **Built** (199 nodes in three layers; 23 of 24 focus sites pass the red team on land, Sulina port fails; decisions [0048](docs/decisions/0048-nodes-plan-contract.md), [0052](docs/decisions/0052-measured-sensor-model.md), [0053](docs/decisions/0053-red-team-confirmation-plan.md)).
- `module_a/out/sea_nodes.geojson`, `sea_assets.geojson` and `sea_report.md`: 216 maritime nodes (buoys, platform decks, one subsea hydrophone) for the coastal sites and the offshore assets. **Built; interface proposed** (CONTRACTS open point 19, decisions [0069](docs/decisions/0069-maritime-buoy-nodes.md), [0070](docs/decisions/0070-offshore-assets-and-platform-nodes.md)).
- `module_a/out/map.html`: the one Module A map: tiers, merged protection zones, zones of interest, the sensors and their reach, plus the threat surface, spillover and military context as layers. Drawn by `build.py`; `place_nodes.py` refreshes it. **Built** (decision [0054](docs/decisions/0054-one-module-a-map.md)). Corridors are not drawn yet.
- `module_a/out/zones_of_interest.geojson`: sites with an incident nearby in the last 30 days. **Built; interface proposed** (CONTRACTS open point 15).
- `module_a/out/report.md`: the outside-judge results.
- 1-slide method summary (criteria, AHP, sensitivity, validation).

---

## 10. Module B — Hardware node configuration, sensor gathering & Kinéis uplink (Ciobo)

### 10.1 Goal

Configure the low-cost physical hardware node that **gathers acoustic and environmental sensor data**, stamps it with **Galileo PPS time** and **EGNOS/OSNMA health**, extracts a compact **23-byte (184-bit) spectral & sensor fingerprint** on the edge (without needing an on-chip ML model), and transmits it via the **Kinéis KIM1 satellite module** to the cloud for Flavius's ML classifier (Module C).

### 10.2 Why acoustic + environmental sensors on the hardware node

- Shahed/Geran-type drones use small 2-stroke piston engines with a loud, characteristic sound ("moped" / "lawnmower"). Small quadcopters have a distinctive rotor whine.
- Microphones are cheap, passive (emit nothing — legal, undetectable), work at night and in fog.
- **Proven at scale:** Ukraine runs a nationwide civilian acoustic network (reported as *Sky Fortress*, thousands of cheap sensors) feeding air defence.
- **Why weather & vibration sensors on the same node ([Grove Beginner Kit](https://wiki.seeedstudio.com/Grove-Beginner-Kit-For-Arduino/)):**
  - **Temperature & Humidity (`DHT20`) + Pressure (`BMP280`):** The speed of sound depends on temperature ($c \approx 331.3 + 0.606 \cdot T\text{ m/s}$), which is required for accurate TDOA triangulation, and local air density ($\rho = \frac{P}{R \cdot T}$) calibrates propeller thrust-to-RPM scaling for Flavius's payload estimator.
  - **3-Axis Accelerometer (`LIS3DHTR`):** Measures physical mast/pole vibration so wind gusts shaking the sensor aren't mistaken for an acoustic drone spike.

### 10.3 The Edge-to-Satellite Constraint & Split-Compute Solution

A simple microcontroller node (e.g. Seeeduino Lotus / Arduino Uno Rev3 `ATmega328P` with 2 KB SRAM, or a low-power MCU) lacks the memory to run a full deep learning model on-chip, and the **Kinéis KIM1 satellite module** transmits strictly **23 bytes (184 bits = 46 hex characters)** per uplink frame (`Presentation Technical Guide.pdf`, Slide 5).

**Ciobo's Split-Compute Pipeline on the Node:**
1. **Gather Raw Sensor Data:** Sample acoustic waveform/loudness (`A2` / mic array), temperature & humidity (`DHT20`), barometric pressure (`BMP280`), mast vibration (`LIS3DHTR`), and GNSS/OSNMA status (or simulated jamming via Potentiometer `A0`).
2. **Lightweight Edge DSP (No ML on Chip):** Run a fast fixed-point FFT / Goertzel harmonic extractor in RAM to pull the **17 sufficient spectral & environmental statistics** needed by Flavius's cloud ML model.
3. **Optimal 23-Byte (184-Bit) Kinéis Packet Encoding (100% utilisation, 0 padding bytes):** the byte-by-byte layout (Bytes `0–22`, from `node_id` to `mode_and_ref`) is defined in [`docs/CONTRACTS.md` → 23-byte frame](docs/CONTRACTS.md#23-byte-frame-hop-3), and only there. The `Byte` numbers quoted in §10.4, §10.6, §10.7, §11.3 and §21 refer to that table. To change the layout, edit that file, not this section (see §14).
4. **Transmit via Kinéis KIM1 (`AT+TX=<46_hex_chars>`):** Relayed by Kinéis LEO satellites to **Verhaert Connect (AllThingsTalk MQTT)** and decoded via `ABCL Converter.json` (with a direct USB Serial / local JSON fallback for indoor stage demos).

### 10.4 Multi-Stage Acoustic Noise Bypass & Post-Fourier Filtering (Edge + Cloud Integrity Pipeline)

In a real coastal, port, or Danube border deployment, microphones face severe background interference: **wind gusts, sea waves, stationary refinery/port machinery, and 2-stroke look-alikes (mopeds, chainsaws, lawnmowers, outboard boat motors)**. To guarantee `< 1 false alarm per node per day`, noise is filtered out across **5 sequential gates** split between **Ciobo's Edge Node (Gates 1–2, pre-satellite)** and **Flavius's/Voicu's Cloud Pipeline (Gates 3–5, post-satellite)**:

```
[Raw Mic + IMU] ──► GATE 1: Pre-FFT Hardware & Time-Domain Gate (Ciobo Edge)
                     • 70 Hz High-Pass Wind Filter + LIS3DHTR Mast-Vibration Veto
                         │
                         ▼
                    GATE 2: Post-Fourier Spectral Denoising (Ciobo Edge FFT)
                     • EMA Stationary Background Subtraction (cancels refinery/port hum)
                     • Spectral Flatness (SFM < 0.35) + Harmonic Product Spectrum (HPS Comb)
                         │  (Only clean harmonic candidates trigger 23-Byte Kinéis Uplink!)
                         ▼
                    GATE 3: Temporal & Kinematic Coherence Gate (Flavius Cloud ML)
                     • Autopilot RPM Jitter Gate (rejects revving mopeds/chainsaws)
                     • Monotonic Doppler S-Curve (df0/dt ≤ 0) + Angular Bearing Sweep (dθ/dt)
                         │
                         ▼
                    GATE 4: Atmospheric & Spatial Context Gate (Flavius ML + Omar Map)
                     • ISO 9613-1 High-Harmonic Attenuation Compensation (using DHT20/BMP280)
                     • 3D Elevation Angle (φ > 5°) + OSM Road/Waterway Traffic Mask
                         │
                         ▼
                    GATE 5: Multi-Node Kinematic & ADS-B Veto (Voicu Tracker + Mod E)
                     • Inter-node Airspeed Gate (10–65 m/s) + OpenSky ADS-B Aircraft Veto
```

| Gate | Stage & Owner | Noise Target Eliminated | Mathematical / Physical Mechanism |
|---|---|---|---|
| **Gate 1a** | **Pre-FFT (Ciobo Edge)** | **Wind diaphragm buffeting** ($1/f$ low-frequency pseudo-sound) | Physical foam/fur windscreen + 2nd-order Butterworth High-Pass Filter at **$f_c = 70\text{ Hz}$** strips $>90\%$ of wind energy before ADC/FFT clipping while preserving Shahed ($100/200\text{ Hz}$) and quadcopter ($150\text{–}400\text{ Hz}$) tones. |
| **Gate 1b** | **Pre-FFT (Ciobo Edge)** | **Pole/mast shake & heavy truck ground rumble** | Cross-checks Grove 3-Axis Accelerometer (`LIS3DHTR`, Byte `21`) RMS acceleration $a_{\text{rms}}$ against acoustic SPL. If $a_{\text{rms}} > a_{\text{thresh}}$ without a narrowband harmonic comb, the trigger is vetoed locally (saving satellite bandwidth). |
| **Gate 2a** | **Post-FFT (Ciobo Edge)** | **Stationary industrial hum** (refinery pumps, port generators, $50/100\text{ Hz}$ transformers, river rapids) | **Exponential Moving Average (EMA) Spectral Subtraction (Whitening):** Node maintains a slow background spectrum $\mu_{\text{bg}}(f, t) = (1-\alpha)\mu_{\text{bg}}(f,t-1) + \alpha|X(f,t)|$ ($\tau \approx 60\text{ s}$) and computes $|X_{\text{clean}}(f,t)| = \max(0, |X(f,t)| - \beta\mu_{\text{bg}}(f,t))$. Constant machinery cancels to **zero**; only transient approaching aircraft emerge. |
| **Gate 2b** | **Post-FFT (Ciobo Edge)** | **Broadband gusts, rain, thunder & crashing waves** | **Spectral Flatness Measure (Wiener Entropy):** $\text{SFM} = \frac{(\prod_{k} S_k)^{1/K}}{\frac{1}{K}\sum_k S_k}$. Broadband noise is flat ($\text{SFM} \in [0.5, 1.0]$); periodic rotor/piston tones are spiky ($\text{SFM} < 0.25$). Frames with $\text{SFM} > 0.40$ are dropped before satellite transmission. |
| **Gate 2c** | **Post-FFT (Ciobo Edge)** | **Non-harmonic transient clanks, bangs & bird calls** | **Harmonic Product Spectrum (HPS Comb Filter):** $Y(f) = \prod_{r=1}^{4} |X_{\text{clean}}(r \cdot f)|$. Suppresses any spectral peak that lacks integer harmonic multiples ($f_0, 2f_0, 3f_0, 4f_0$) by $20\text{–}30\text{ dB}$. |
| **Gate 3a** | **Post-Satellite (Flavius ML)** | **2-stroke mopeds, chainsaws & brush-cutters** *(same 2-stroke comb as Shahed!)* | **Autopilot RPM Stability vs. Human Throttle Jitter:** Cruising drones run at fixed autopilot throttle ($\sigma_{\Delta f_0} < 2\text{ Hz/s}^2$). Mopeds shifting gears or chainsaws under cutting load exhibit erratic RPM jumps ($\sigma_{\Delta f_0} > 15\text{ Hz/s}^2$). |
| **Gate 3b** | **Post-Satellite (Flavius ML)** | **Stationary lawnmowers & revving parked vehicles** | **Monotonic Doppler S-Curve & Bearing Rate Gate:** A flying drone passing a node must exhibit a smooth, monotonically decreasing Doppler slope ($\frac{\mathrm{d}f_0}{\mathrm{d}t} \le 0$, Byte `9`) paired with a non-zero azimuthal bearing sweep ($\frac{\mathrm{d}\theta}{\mathrm{d}t} \neq 0$). Stationary mowers have $\frac{\mathrm{d}\theta}{\mathrm{d}t} \approx 0$ and $\frac{\mathrm{d}f_0}{\mathrm{d}t} \approx 0$. |
| **Gate 4a** | **Post-Satellite (Flavius ML)** | **Atmospheric distortion of payload harmonics at long distance** | **ISO 9613-1 Absorption Compensation:** Using `DHT20` ($T, H$) and `BMP280` ($P$) from Bytes `3–6`, Flavius's ML corrects higher harmonics ($H_3, H_4$) for frequency-dependent air absorption $\alpha_{\text{atm}}(f,T,H,P)\cdot d$ before computing $A_2/A_1$ and $A_4/A_2$. |
| **Gate 4b** | **Post-Satellite (Flavius ML + Omar Map)** | **Highway traffic & Danube river boats** | **3D Elevation ($\phi > 5^\circ$) & OSM Road/Waterway Mask:** Ground cars and boats stay at elevation $\phi \approx 0^\circ$ (Bytes `18–19`) along mapped OSM roads/channels. Airborne targets have $\phi > 5^\circ$ and traverse off-road trajectories. |
| **Gate 5** | **Tracker & Fusion (Voicu + Mod E)** | **Uncorrelated local noises & civil airplanes/helicopters** | **Kinematic Airspeed Gate ($10\text{–}65\text{ m/s}$)** across $\ge 2$ nodes + **OpenSky ADS-B transponder veto** (suppresses known civil aircraft landing at Constanța / Kogălniceanu). |

### 10.5 Hardware per node (prototype, Unitary PCB & convertible land/buoy deployment)

Full engineering specifications, BOM pruning trade-offs, EW jammer cutoff budgets, and mechanical drawings live in [`module_b/HARDWARE_DEVICE_PLAN.md`](module_b/HARDWARE_DEVICE_PLAN.md) (decision 0064).

| Part | Hackathon Demo Setup | Production Unitary Node Setup (`module_b/HARDWARE_DEVICE_PLAN.md`) | Approx. cost |
|---|---|---|---|
| **Sensor & MCU Board** | **SeeedStudio Grove Beginner Kit** (Seeeduino Lotus + 10 onboard Grove modules) + **Arduino Uno Rev3** | **Unitary 4-Layer Carrier PCB** (`ATmega328P-AU` + `BME280` + `LIS3DHTR` + `MAX4466` + `DS3231` $0.5\text{ ppm}$ TCXO) — prunes 6 human-UI modules (`OLED`, `LED`, `Buzzer`, `Button`, `Pot`, `Light`), cutting compute+sensor BOM by **79%** (€34.00 $\rightarrow$ €7.15) and active current by **43.5%** ($31.0\text{ mA} \rightarrow 17.5\text{ mA}$) + 4-mic `ICS-43434` tetrahedral array (`90 mm` baseline) | €34 (Demo) / **€7.15 + €18 array** (Prod) |
| **Satellite & Comms** | **Kinéis KIM1 SPP Shield** + SMA Antenna ($401.62\text{ MHz}$ UHF LEO satellite uplink, $>750\text{ MHz}$ below L-band GNSS jammers with $+35.5\text{ dB}$ $E_b/(N_0+J_0)$ margin) + USB Serial | Kinéis KIM1/KIM2 satellite backhaul (carrying 28-bit hardware `DEVICE_ID` header to address all 199 nodes in `nodes_plan.geojson`, decision 0066) | €65 |
| **GNSS & Holdover Clock** | Simulated / USB GNSS PPS feed + Potentiometer `A0` for live jamming/spoofing injection | **u-blox `NEO-M9N`** (Galileo E1B/C OSNMA + EGNOS + 1PPS $<30\text{ ns}$) disciplining a €1.80 **`DS3231` $\pm 0.5\text{ ppm}$ TCXO** for 1-hr L-band jamming holdover ($<1.04\text{ ms}$ drift) | €38 + €1.80 |
| **Power & Convertible Hull** | USB 5 V / $12\text{ Wh}$ Li-Ion pack | **Config A (Land Mast, 3 m tripod):** $5\text{ W}$ solar + $38.4\text{ Wh}$ `LiFePO4` (69-day dark autonomy, **€230 total BOM**)<br/>**Config B (Offshore Spar Buoy):** Heave-plate spar hull + $5\text{ W}$ solar + **`HydroKeel` Venturi-ducted submerged wave/current turbine** ($f_{\text{BPF}} = 12\text{–}28\text{ Hz} < 70\text{ Hz}$ Gate 1a cutoff, harvesting $1.56\text{–}48.0\text{ Wh/day}$ = $2.8\times\text{–}86\times$ load, **€373.50 total BOM**) | €230 (Land) / €373.50 (Buoy) |

**Target node cost: under €500 (achieved: €230 Land Mast / €373.50 Offshore Spar Buoy with `HydroKeel`).** This number is a pitch weapon.

### 10.6 Localisation across nodes — TDOA & DOA

With $\ge 3$ nodes hearing the same sound (`tdoa_ref`):

```
For nodes i and j at positions p_i, p_j and source at x:
    c(T) · (t_i − t_j) = ‖x − p_i‖ − ‖x − p_j‖
```

Each pair gives a hyperbola; intersect them (least squares via `module_c/tdoa.py: solve`) using the temperature-corrected speed of sound $c(T) = 331.3 + 0.606 \cdot T$ from Byte `3` and combine with True-North clockwise DOA bearings from Bytes `18–19` (decision 0067).

**Measured Coastal 5.5 km Cluster Error Budget (`python -I module_b/build.py`, 1,000 Monte Carlo trials per regime):**

| Timing & Environmental Calibration Regime | Clock / Temp Error | Median Position Error | RMSE | 90th Percentile |
|---|---|---|---|---|
| **1. Nominal (Galileo 1PPS $<100\text{ ns}$ + `DHT20`/`BME280` $\pm 0.25^\circ\text{C}$)** | $\sigma_t < 100\text{ ns}$, $\sigma_T = 0.25^\circ\text{C}$ | **0.73 m** | **0.89 m** | 1.37 m |
| **2. 1-Hour Total L-Band GNSS Jamming (`DS3231` $0.5\text{ ppm}$ TCXO Holdover)** | $\sigma_t = 1.04\text{ ms}$ after 1 hr blackout | **0.95 m** | **1.16 m** | 1.76 m |
| **3. Cellular NTP Sync ($15\text{ ms}$ Jitter, No Galileo 1PPS)** | $\sigma_t = 15\text{ ms}$ | **4.82 m** | **6.07 m** | 9.37 m |
| **4. Uncalibrated Temperature ($\Delta T = 15^\circ\text{C}$, No `DHT20`/`BME280`)** | $\Delta c \approx 9.1\text{ m/s}$ ($2.7\%$) | **32.92 m** | **33.54 m** | 45.48 m |
| **5. 1-Hour Total L-Band GNSS Jamming (Stock $\pm 50\text{ ppm}$ Ceramic Resonator)** | $\sigma_t = 104\text{ ms}$ after 1 hr blackout | **57.22 m** | **69.40 m** | 107.18 m |

- **Impulsive Clock/Thermal Floor vs. Continuous-Wave Field Regime (`WEAKNESSES W3, W5` & Decision 0061):** The $0.73\text{–}0.95\text{ m}$ median numbers above isolate the **clock-synchronization ($\sigma_t$) and thermal speed-of-sound ($\Delta T$) error floor** on an impulsive/matched wavefront ($\sigma_{\text{ToA}} = 1\text{ ms}$) in still air. For a continuous-wave cruising drone hum (`W3`) in $8\text{–}15\text{ m/s}$ coastal winds (`W5`), 3-node CPA/TDOA+DOA accuracy is **$15\text{–}45\text{ m}$**, and Module D's directions-only particle filter (`--sensor module_c`, $\sigma_\theta = 9^\circ\text{–}15^\circ$) achieves **$102\text{–}259\text{ m}$ median track error** (decision 0061) — well inside a $1\text{–}3\text{ km}$ site protection ring.
- **On-Node Burst Latency vs. Kinéis Orbital Pass Wait (`WEAKNESSES W1`):** On-node edge DSP + `AT+TX` burst air-time is **$1.8\text{–}3.2\text{ s}$** ($2.0\text{–}3.5\text{ s}$ end-to-end over primary terrestrial LoRa/4G/serial or an active overhead Kinéis pass; **$5\text{–}15\text{ min}$ orbital store-and-forward wait** between LEO passes when terrestrial links are jammed).

> **Pitch line:** *"Galileo turns a hundred €230 boxes into one instrument. Even after an hour of total Russian L-band GPS jamming, a €1.80 PPS-disciplined TCXO keeps TDOA accuracy under 1.2 metres while Kinéis 401 MHz satellites carry the 23-byte acoustic fingerprints out of the jammed zone."*

### 10.7 Outside judge for Module B (Ciobo) — Measured Verification (`module_b/out/report.md`)

Reproduce all checks in one command from the repo root: `python -I module_b/selftest.py && python -I module_b/build.py`.

| Outside Judge Check | Target Pass Bar | Measured Result (`module_b/out/metrics.json`) | Status |
|---|---|---|---|
| **1. Payload Efficiency & Bit-Level Fidelity** | 100% of 23-byte (184-bit) frame utilized; $<0.5\text{ Hz}$ $f_0$ error; $<0.5\text{ dB}$ harmonic error | **100.0% utilization** (184/184 bits, 0 padding); **$f_0$ RMSE $0.029\text{ Hz}$** (max $0.05\text{ Hz}$); **Harmonics RMSE $0.1438\text{ dB}$** (max $0.2499\text{ dB}$); **0 bit discrepancies** across 200 frames between `Cassini_Drone_Node.ino`, `ABCL Converter.json`, and `module_c/frame.py` | **PASS** |
| **2. Edge Noise Rejection (Gates 1–2 & `HydroKeel`)** | Suppress mast shake, stationary hum, broadband wind & onboard `HydroKeel` turbine ($0$ false TX); pass drone comb with $>15\text{ dB}$ HPS gain | Broadband wind: **0/40 frames**; Mast vibration gust ($0.48\,g$): **0/40 frames**; Submerged `HydroKeel` ($22\text{ Hz}$ steady & wave-modulated): **0/40 frames**; Shahed-136 comb: **100.0% pass rate** (median HPS gain **$89.3\text{ dB}$**) | **PASS** |
| **3. Loudspeaker / Field TDOA Localization (300 m)** | Median error **$< 30\text{ m}$ at 300 m range** | **0.23 m median error** (90th pct: **0.46 m**, RMSE: **0.28 m**) with Galileo 1PPS + `DHT20`/`BME280` (vs. **4.13 m** with cellular NTP) | **PASS** |
| **4. Galileo 1PPS vs. NTP & Jamming Holdover Sync** | Two-node timestamp agreement **$< 1\text{ ms}$**; compare against NTP & jamming holdover | Inter-node Galileo 1PPS agreement **$< 0.0001\text{ ms}$ ($100\text{ ns}$)** vs. **$12.0\text{ ms}$** NTP; 1-hr L-band jamming holdover with `DS3231` $0.5\text{ ppm}$ TCXO keeps 5.5 km TDOA error at **0.95 m median** | **PASS** |
| **5. Hardware Serial / Kinéis Stream to `module_c`** | Live `AT+TX=<46_HEX>` stream decoded by Flavius's Module C service | `module_b/out/serial_demo_stream.txt` (Shahed-136, Gerbera decoy, and `A0` GNSS jamming injection `suspected_jamming`) decoded with **0 errors** by `python -I module_c/service.py --stdin` | **PASS** |

### 10.8 Deliverables (Ciobo — Built in `module_b/` & `module_a/ahp/ciobo.csv`)

- **Edge Firmware & Kinéis Driver:** [`module_b/Cassini_Drone_Node/Cassini_Drone_Node.ino`](module_b/Cassini_Drone_Node/Cassini_Drone_Node.ino) + [`KIM_Arduino_Library.h`](module_b/Cassini_Drone_Node/KIM_Arduino_Library.h) / [`KIM_Arduino_Library.cpp`](module_b/Cassini_Drone_Node/KIM_Arduino_Library.cpp) (1PPS interrupt discipline, `DHT20`/`BMP280`/`LIS3DHTR`/`A2`/`A0` polling, Gates 1–2, bit-exact 23-byte packer, `AT+TX` satellite uplink & USB serial stream).
- **Verhaert Connect ABCL Decoder:** [`module_b/ABCL Converter.json`](module_b/ABCL%20Converter.json) (maps all 184 bits / 23 bytes, decision 0065).
- **Hardware Architecture & EW Survival Plan:** [`module_b/HARDWARE_DEVICE_PLAN.md`](module_b/HARDWARE_DEVICE_PLAN.md) (Convertible Land/Buoy node, Unitary PCB pruning, `HydroKeel` wave harvester, and military jammer link budget, decision 0064).
- **Verification Suite, Error-Budget Charts & Demo Stream:** [`module_b/selftest.py`](module_b/selftest.py), [`module_b/build.py`](module_b/build.py), [`module_b/out/report.md`](module_b/out/report.md), [`module_b/out/metrics.json`](module_b/out/metrics.json), [`module_b/out/error_budget_and_tdoa.png`](module_b/out/error_budget_and_tdoa.png), and [`module_b/out/serial_demo_stream.txt`](module_b/out/serial_demo_stream.txt).
- **Ciobo's AHP Matrix for Module A:** [`module_a/ahp/ciobo.csv`](module_a/ahp/ciobo.csv) ($\text{CR} = 0.004 < 0.10$).

---

## 11. Module C — Spaceborne YOLO11 (Sentinel-1 SAR) + Post-Satellite Acoustic Payload ML (Flavius)

### 11.1 Goal

Combine **Macro Spaceborne Computer Vision & Forecasting (`Machine Learning/`)** with **Tactical Post-Satellite Acoustic ML** in one unified ML engine:
1. **C1 — Spaceborne Ultralytics YOLO11s Sentinel-1 SAR Dark-Vessel Detector & H3 Forecaster (Already Implemented in [`Machine Learning/`](./Machine%20Learning)):**
   - Detect ships in Copernicus Sentinel-1 radar imagery (`models/blacksea_vessel_yolo11s.onnx`), cross-check AIS to flag **AIS-dark vessels** (`mAP@50 = 0.94`, `100%` chip recall, `0%` empty-sea false alarms; decision 0028), map **C-band Radar RFI blind spots** (`sea_vv_median > -5 dB`), and forecast **next-week GNSS jamming spikes & incident hotspots** (gradient boosting, scikit-learn HGB, on 368 H3 hexagons, `41.9%` precision@20 — flagging **#2 Neptun Deep** and **#4 off Sfântu Gheorghe / Danube Delta**).
   - Feeds `next_week_watchlist.csv` and `sar_vessel_scan.csv` directly into Omar's Module A (`Criterion C5` & sensor placement) and Voicu's Module D (offshore dark-ship launch priors).
2. **C2 — Post-Satellite Acoustic ML: Drone Type Classifier:**
   - Unpack the 23-byte acoustic and environmental packet sent by Ciobo's hardware nodes via Kinéis satellites and classify: `drone_fixed_wing` (Shahed/Geran), `drone_multirotor` (FPV/quadcopter), `aircraft_helicopter`, `vehicle_road`, or `background_wind`.
3. **C3 — Explosive Payload & Warhead Analysis (`armed_or_loaded` vs. `unloaded_or_decoy`):**
   - Analyze de-Dopplerized motor/propeller rotational frequencies, Fourier harmonics, blade loading, and air-density normalization to determine whether the incoming drone carries an **explosive payload / heavy warhead** or is an **unloaded drone / unarmed Gerbera decoy**.

### 11.2 How the Spaceborne YOLO11s Model Works (`Machine Learning/src/cv/`)

- **Pseudo-RGB SAR Input (`_to_uint8` in `build_dataset.py`):** Maps Sentinel-1 IW GRD dual-polarization radar backscatter (10 m/px, 256×256 px chips upsampled to `imgsz=512`) into 3 channels: `R = VV dB [-25, 0]`, `G = VH dB [-32, -5]`, `B = VV - VH dB [0, 15]`, with land blanked out by a dilated (+30 m) **Sentinel-2 SCL water mask**.
- **Training & ONNX Deployment (`kaggle_train_vessel_detector.ipynb` & `detect.py`):** Trained on 672 chips (923 GFW+CFAR-labeled vessels, each chip cut from the Sentinel-1 pass that saw the vessel: decision 0028) with HSV augmentation disabled (`hsv_h=0, hsv_s=0` to preserve physical radar polarization ratios) and $180^\circ$ rotation/flips enabled. Runs via ONNX Runtime (`YoloOnnx`) over $1024 \times 1024\text{ px}$ ($10.24\text{ km}$) Sentinel-1 passes, matching detections against GFW 4Wings hourly AIS ($\pm 1\text{ h}$, $\pm 0.015^\circ$). Detections score $\ge 0.35$; detections of the same object on different passes share an `object_id`, and objects that never move (moored ships or piers/booms) are flagged `persistent` (decision 0029).
- **Why Space YOLO11 + Kinéis Acoustic Nodes Need Each Other:** As proven in `Machine Learning/docs/TECHNICAL.md`, military transmitters blind Sentinel-1 C-band radar (`rfi_suspected`) and jam aircraft GPS (`GPSJam`), and 10 m radar pixels cannot see small flying drones. The Space YOLO11 + H3 Forecaster identifies **where dark vessels hide and where satellites are blinded**, which is **where we deploy Ciobo's Kinéis acoustic nodes**.

### 11.3 Physics & Fourier Features Used by Flavius's Acoustic Payload ML Model

Flavius's ML service unpacks the 23-byte Kinéis satellite frame into a **19-dimensional physical feature vector** and computes:

1. **Environmental Normalization (from Ciobo's `DHT20` & `BMP280` bytes):**
   - Speed of sound: $c(T) = 331.3 + 0.606 \cdot T\text{ m/s}$
   - Air density: $\rho(P, T, H) = \frac{P}{R_{\text{specific}} \cdot T_{\text{K}}}$ (propeller thrust scales with $\rho \cdot \text{RPM}^2$, so air density normalizes motor RPM across weather conditions).
2. **3-Stage De-Dopplerization (Solving the "Fast Unloaded vs. Slow Loaded" Frequency Ambiguity):**
   - An approaching drone shifts observed frequencies upward by $f_{\text{obs}} = f_{\text{source}} \cdot \frac{c(T)}{c(T) - v_r}$.
   - Flavius's pipeline removes the Doppler shift using:
     1. **Edge Doppler Slope (`doppler_slope`, Byte 9) & Pass-By S-Curve (Mode `01`):** Analytically recovers rest-frame motor frequency $f_{\text{source}} = \frac{2 f_+ f_-}{f_+ + f_-}$ and speed $v = c(T)\frac{f_+ - f_-}{f_+ + f_-}$.
     2. **Closed-Loop Velocity Feedback from Voicu's Kalman Filter (Module D $\rightarrow$ Module C):** Projects track velocity $\mathbf{v}_{\text{drone}}$ onto the node line-of-sight to compute exact rest-frame $f_{\text{source}} = f_{\text{obs}}\left(1 - \frac{v_r}{c(T)}\right)$.
     3. **Doppler-Invariant Harmonic Ratios (Bytes `10–13`):** Because Doppler multiplies all harmonics $k \cdot f_0$ by the same scalar $\alpha$, differences in dB ($\text{HR}_{2/1} = H_2 - H_1$, $\text{HR}_{4/2} = H_4 - H_2$) and **Total Harmonic Distortion ($\text{THD} = \sqrt{A_2^2+A_3^2+A_4^2}/A_1$)** are **100% invariant to Doppler shift** on the very first frame.
3. **Dual-Architecture Payload Signatures:**
   - **Multirotors (Loaded with Explosive Warhead vs. Unloaded):**
     - Thrust must balance total mass $T = (M_{\text{empty}} + M_{\text{payload}})g / \cos\theta \implies \frac{\text{RPM}_{\text{loaded}}}{\text{RPM}_{\text{unloaded}}} \approx \sqrt{1 + \frac{M_{\text{payload}}}{M_{\text{empty}}}}$.
     - Adding a payload shifts the **Blade Passing Frequency** ($f_{\text{BPF}} = \frac{N_b \cdot \text{RPM}}{60}$) upward by **+20% to +40%**, increases blade-loading dipole harmonic ratio ($A_2/A_1$ and THD), and widens the $-3\text{ dB}$ harmonic peak spread ($\Delta B_{-3\text{dB}}$ in Byte 17) as the 4 motors fight the heavy load.
   - **Fixed-Wing (Armed Shahed-136 vs. Unarmed Gerbera Decoy & Loaded vs. Empty):**
     - **Armed Shahed-136 (~200 kg MTOW, 40–50 kg warhead):** Powered by a **4-cylinder, 2-stroke Mado MD-550 boxer engine** (~550 cc, 50 HP) cruising at **5,500–6,000 RPM** $\implies f_{\text{rot}} \approx 91\text{–}100\text{ Hz}$, 2-blade prop $f_{\text{BPF}} \approx 182\text{–}200\text{ Hz}$, with a strong **4th-order cylinder-firing harmonic at ~400 Hz** ($\text{HR}_{4/2}$ high).
     - **Unarmed Gerbera Decoy (~18 kg MTOW, 0 kg warhead):** Powered by a **2-cylinder, 2-stroke DLE-60 hobby engine** (~60 cc, 7 HP) spinning faster at **7,000–8,500 RPM** $\implies f_{\text{BPF}} \approx 235\text{–}285\text{ Hz}$, lacking the 4-cylinder firing cadence and exhibiting faster high-frequency roll-off.
     - **Same Airframe Loaded vs. Empty:** A 50 kg warhead increases induced drag $D_i \propto W^2 / (\rho v^2 b^2)$, creating a high **RPM-to-ground-speed anomaly** ($f_{\text{source}} / \|\mathbf{v}_{\text{drone}}\|$) and elevated blade-loading harmonic ratio $A_2/A_1$.

### 11.4 Model Architecture (Flavius)

As built in `module_c/` (decisions 0030-0034; method in one screen in `module_c/README.md`):
- **Node reference (`edge.py`).** A Python version of the node DSP of §10.4 turns audio into the exact 23-byte frames the cloud receives, so the heads train on what nodes send. Gates 1-2 are calibrated on training recordings (decision 0032). f0 is the lowest fundamental of the harmonic comb, so H1..H4 are the shaft orders on every frame (H4 = the 4-cylinder firing of a Shahed-class engine) and `est_rpm` = 60 f0 (decision 0035).
- **Features (`features.py`).** The 19 physical measurements of the frame are unpacked; the heads read 16 derived features that depend neither on loudness nor on geometry (harmonic ratios, THD, harmonic slope, band shape, tonality, peak width, crest, f0 and df0/dt). Doppler: invariant ratios, a straight-flight pass-by fit once the closest approach is past, or velocity feedback from Module D.
- **Head 1 (DroneClass)** and **Head 2 (PayloadStatus)**: scikit-learn `HistGradientBoostingClassifier` (the GBDT family of LightGBM, without its OpenMP dependency), balanced class weights; head 1 weights the real recordings x3 against the synthetic frames, a value chosen on a validation split of the training recordings (decision 0035). Head 2 runs on drone classes only and says `unknown` below 0.60 confidence.
- **Gates 3-4 (`gates.py`)** after head 1: RPM jitter (3a), stationary source for fixed-wing only (3b), ISO 9613-1 compensation when the distance is known (4a), elevation below 5° for nodes with direction finding (4b). The OSM road mask of 4b needs Module A's map and is not built.
- **Mode B (full-audio check).** The same GBDT on 128 log-mel statistics of the full 1-s audio measures what the 23-byte frame loses; no CNN or YAMNet was trained.

### 11.5 Data (supervised learning & physics-based augmentation)

| Dataset / Source | Content | Use |
|---|---|---|
| **Svanström et al. drone-detection audio (CC0)** | 90 outdoor 10-s clips: drone, helicopter, background | The only real drone recordings: train 001-020, test 021-030 |
| **ESC-50 (CC BY-NC 3.0)** | 2,000 five-second clips in 50 classes: aircraft, engines, chainsaws, wind, waves, rain, bells, animals | Hard negatives; folds 1-4 train, fold 5 tests; 5-fold false-alarm rate |
| **Physics synthesiser (`module_c/synth.py`)** | Shahed-class 4-cyl and Gerbera-class 2-cyl 2-stroke fixed-wing, loaded and empty multirotors ($\sqrt{1 + M_p/M_0}$), helicopter, light piston aircraft, ground engines; real pass-by Doppler, ISO 9613-1 absorption, coastal background | Fixed-wing and every payload label (no public recordings exist) |

**Not used:** the Al-Emadi Drone Audio Dataset. Its licence forbids any security, surveillance or defence-related use, and its "unknown" class is ESC-50 cut into pieces (decision 0033). DREGON (microphones on the drone) and UrbanSound8K were not needed.

### 11.6 Outside judge for Module C (Flavius)

- **C1 — Spaceborne YOLO11 Sentinel-1 SAR & H3 Forecaster (`Machine Learning/`):**
  - **YOLO11s Vessel Detector (Verified on 155 held-out test chips / 248 vessels):** `mAP@50 = 0.94`, `mAP@50-95 = 0.64`, box precision / recall `0.917 / 0.931` (local ONNX check), **`100%` vessel chip recall** (`100%` on AIS-dark vessels), **`0%` false alarms on empty sea** (decision 0028).
  - **Gradient-Boosted GNSS Jamming Spike Forecaster (scikit-learn HGB; verified on 8 held-out test weeks):** **`41.9%` precision@20** (vs. `14%` chance and `33.1%` best simple rule).
- **C2/C3 — measured by `python -I module_c/build.py` (`module_c/out/eval/report.md`), against the targets of §15:**

| Check | Result | Target |
|---|---|---|
| Drone recall, real recordings never seen in training (34 frames) | 0.59 | ≥ 0.90: **missed** |
| Drone recall, synthetic test passes | 0.94 | ≥ 0.90 |
| False drone frames on real non-drone audio (ESC-50, 5-fold, 2.8 h) | 28 per hour; 1.1 per hour when 3 frames of one clip must agree | < 1 per node per day: **missed**; needs Module E's multi-node rule |
| Armed or loaded vs decoy or empty (synthetic only) | 0.956 (fixed-wing 0.976, multirotor 0.914) | ≥ 0.85 (on synthetic data) |
| 23-byte frame vs full 1-s audio, head 1 macro-F1 | real 0.579 vs 0.572; synthetic 0.948 vs 0.988 | < 3 % drop: met on real, **missed on synthetic** (4.0 points) |

The payload numbers test the model against the physics that generated its data; no recording of a real Shahed, Gerbera or loaded drone was available to test against.

### 11.7 Deliverables (Flavius)

- **Space Intelligence Package (`Machine Learning/`):** Trained `blacksea_vessel_yolo11s.onnx` detector, `sar_vessel_scan.csv` dark-ship detections, `docs/img/rfi_frequency_map.png` radar-jamming map, and `next_week_watchlist.csv` H3 forecast.
- **Tactical Post-Satellite Acoustic ML Package (`module_c/`):** trained heads (`models/head1.joblib`, `models/head2.joblib`), the reference node DSP and synthesiser that produced their data, and the evaluation (`out/eval/report.md`, charts).
- **Live inference:** `module_c/service.py` turns 23-byte frames (replay file or `AT+TX` lines from the USB serial bridge) into `detection` JSON lines for Module D; `module_c/demo.py` replays a Gerbera-class decoy and a Shahed-class armed pass over node AC-03 for the demo (§17 step 5).
- **TDOA solver** (`module_c/tdoa.py`, with Ciobo): least squares with covariance; not wired into `detection` until open point 2 is settled.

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

### 12.7 As built (first pass, 28 November)

The tracker is the package `dtrack` in `tracker/` (decision 0056). How to run it is in `tracker/README.md`; its messages are in `docs/CONTRACTS.md`. Where it differs from §12.3 to §12.6:

- **Measurements (step 2).** There is no "position from TDOA". A detection gives a bearing and an elevation, and the tracker works from those alone, with the travel time of sound in the measurement model (decision 0057). The angle conventions are assumed (decision 0058).
- **Filter (steps 1 to 4).** A particle filter in which each particle flies straight or turns. The constant-velocity EKF is kept as the baseline, `--filter ekf` (decision 0057).
- **Association and track life (step 5).** A Hungarian assignment per node, on scipy; neither `filterpy` nor `stonesoup`. A track starts from two detections of one node, and a node joins a track the same way. It is published once two nodes have each heard it three times, its speed is flyable (gate 5 of §10.4), and it has been heard over 25 s or 12 times (decision 0071). Two tracks become one when one explains the other (decision 0059).
- **Threat estimation (step 6).** As planned, plus a destination for each sample, dog-legs, and the course made good for drones that weave. `threatened_sites` is ordered by the share of samples that fly to each site (decision 0060).
- **Step 7,** the ML layer, was not attempted.
- **Data (§12.4).** The simulator is `dtrack.sim`. It has two sensors: the one assumed before Module C existed, and Module C as measured through its own synthesiser, node DSP and service (decision 0061). Public flight-path reconstructions were not used.
- **Judge (§12.5).** `python -m dtrack.evaluate` prints the four metrics; there is no notebook (decision 0056). `python -m dtrack.redteam` judges Module A's node plan with the tracker (decision 0062).
- **Deliverables (§12.6).** The tracker and the simulator are built. The visual is a replay file for the dashboard (decision 0055), not a layer on Omar's map.

Numbers so far. All are from simulated flights, and from the flights the values were tuned on (seeds 0 to 191 of the made-up five-site world). The held-out run has not been repeated since the last changes.

| | Assumed sensor, 192 flights | Module C as measured, no false alarms, 96 flights |
|---|---|---|
| Heard drones that get a confirmed track | 165 of 178 | 85 of 87 |
| Confirmation after the first detection, median | 44 s | 45 s |
| Position error while heard, RMSE (median) | 193 m (97 m) | 665 m (247 m) |
| Forecast error at 60 / 300 / 600 s, RMSE | 887 / 4,490 / 8,580 m | 1,889 / 7,500 / 14,355 m |
| The same for a straight line (the baseline) | 985 / 5,446 / 9,928 m | 1,930 / 8,032 / 15,500 m |
| 90 % region holds the truth at 60 / 300 / 600 s | 95 / 89 / 89 % | 87 / 84 / 84 % |
| True target first in `threatened_sites` (straight line) | 69 % (57 %) | 61 % (57 %) |

Against §12.5: the straight line is beaten at every horizon, by 10 % to 18 % with the assumed sensor and by 2 % to 7 % with Module C's. The 90 % cone is close to 90 % with the assumed sensor and too narrow with Module C's.

Not met or not done:
- Small multirotors are not tracked: Module C hears them within about 300 m, never from two nodes for long enough.
- With Module C's full false-alarm rate and no drone, the tracker publishes 2.4 false tracks a day on Module A's 199-node plan. It was 46 a day before decision 0071.
- A sound source that stands still and that Module C calls a drone, such as a chainsaw heard by several nodes, gets a track (decision 0071).
- Several drones at once with Module C's sensor: the right number of tracks in 94 of 132 runs. Two drones abreast within a few kilometres are often one track.
- A quiet drone that one node hears at a time is not confirmed: the decoy in `tracker/out/module_c/`.
- On Module A's node plan a drone is first heard two to three minutes before it hits. All 24 focus sites, 2,592 attacks, with the tracker as it was before decision 0071: 95.8 % tracked at least 60 s before impact, median warning 166 s. Module A's two-node rule on the same detections: 96.7 %, 175 s. Weakest sites: S-091 67.6 %, S-110 75.9 %, S-031 81.5 %. With decision 0071 only 72 attacks were flown: 94.4 % against 95.8 %.
- Target naming on the real 229-site map, 60 s before impact, in the same 2,592 attacks: attacked site first 58 %, a site within 3 km of it first 82 %.

---

## 13. Module E — Fusion, alerting and dashboard

*(Owner: shared; suggest Omar for the map UI since it builds on Module A, Voicu for the server since it hosts the tracker.)*

### 13.1 Fusion logic

1. **Confirmation rule:** a track becomes an **alert** when it has ≥ 2 independent acoustic node confirmations (or consecutive multi-window satellite/node confirmations matched via TDOA/track gating) within a time window.
2. **Confidence:** combine sensor confidences (e.g. naive Bayes / Dempster–Shafer; keep it simple: `1 − Π(1 − cᵢ)` with a penalty for degraded GNSS).
3. **Payload-weighted risk score:**
   ```
   risk(alert, site) = P(threat is real) × W(payload) × P(site reached within T) × tier_weight(site)
   ```
   where `W(payload) = 1.0` for `armed_or_loaded` (explosive payload detected by Flavius's ML model) and `W(payload) = 0.35` for `unloaded_or_decoy` (still tracked and warned, but deprioritised below armed warheads during a swarm attack).
4. **Alert levels:**
   - 🟢 **Watch** — single node, low confidence: log only.
   - 🟡 **Warning** — confirmed track (or unarmed decoy approaching a site): notify operators in the cone.
   - 🔴 **Alert** — confirmed armed/loaded drone track, Tier 1/2 site, ETA < 10 min: notify operator + MApN + ISU, with recommended actions (shelter staff, stop transfers).

### 13.2 Dashboard

- Map: sites by tier, acoustic sensor nodes with health (green/yellow/red GNSS status), live tracks (colour-coded by **Armed Warhead** vs. **Decoy/Unloaded**), cones.
- Alert panel: what (drone class + explosive payload assessment), where, heading to, ETA, confidence, which acoustic nodes confirmed.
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

**The contracts are defined in [`docs/CONTRACTS.md`](docs/CONTRACTS.md), and only there.** This section held the message examples until 28 Nov 2026. They moved to that file so that every interface has one definition (decision [0018](docs/decisions/0018-plan-links-to-contracts.md)); nothing was dropped in the move.

| Was here as | Contract | Defined in |
|---|---|---|
| §14.1a | 23-byte Kinéis frame (B → Kinéis → C) | [`docs/CONTRACTS.md` → 23-byte frame](docs/CONTRACTS.md#23-byte-frame-hop-3) |
| §14.1b | `detection` message (C → D, E) | [`docs/CONTRACTS.md` → `detection`](docs/CONTRACTS.md#detection-hop-4) |
| §14.2 | `track` message (D → E) | [`docs/CONTRACTS.md` → `track`](docs/CONTRACTS.md#track-hop-6) |
| §14.3 | Site record in `sites.geojson` (A → D, E) | [`docs/CONTRACTS.md` → `sites.geojson`](docs/CONTRACTS.md#sitesgeojson-hop-2) |
| Conventions | Time, coordinates, units, IDs | [`docs/CONTRACTS.md` → Conventions](docs/CONTRACTS.md#conventions) |

The same file also defines what this section never held: the files produced by the space layer (`Machine Learning/`), `nodes_plan.geojson`, the velocity feedback from D to C, the shared enums, the transport and fallback of every hop, and the open points that are not settled yet.

**To change an interface** (a field, a type, an enum value, the byte layout, a file column, a transport), edit `docs/CONTRACTS.md` in the same commit as the code or plan text that needs the change, and record the reason in `docs/decisions/` (rules: [`AGENTS.md`](AGENTS.md)). Do not put message examples, field lists or byte layouts back into this plan. If a merge brings one back, move it into `docs/CONTRACTS.md` and delete it here.

---

## 15. Outside judges: how we prove each part works

| Module | Judge (not us) | Pass mark for the hackathon |
|---|---|---|
| A — Tiers (Omar) | Mentor's blind ranking (Spearman ρ); back-test vs. 2026 incidents; Monte Carlo robustness | ρ ≥ 0.7; incident sites in top tier band; robust Tier 1 list |
| B — Edge Hardware & Kinéis Uplink (Ciobo) | 23-byte packet fidelity test; loudspeaker TDOA/DOA field test; PPS vs. NTP sync test | 100% 23-byte utilization (`CRC_OK`); < 30 m error at 300 m; sync < 1 ms |
| C — Acoustic ML & Payload Detection (Flavius) | Held-out drone type recall & 1 h coastal background false-alarm test; Armed vs. Unloaded/Decoy ROC-AUC & 23-byte compression ablation | Drone recall ≥ 0.90; < 1 FP/node/day; Armed vs. Decoy accuracy ≥ 0.85 |
| D — Tracking (Voicu) | Held-out simulated tracks; cone coverage test; vs. straight-line baseline | beats baseline at 2 and 5 min; 90% cone covers 85–95% |
| E — System (Shared) | End-to-end replay of a scripted incursion (armed drone + decoy) | alert raised, armed drone prioritised over decoy, correct site, ETA error < 30% |

**Rule:** report real numbers, even if a target is missed. "We hit 22 m instead of 30 m" and "we missed: 0.62 instead of 0.7, here's why" are both strong. Invented numbers are fatal.

---

## 16. Hackathon timeline

*(Adjust to the actual event length; assumes ~48 h.)*

| Time | Everyone | Omar (A) | Ciobo (B — Hardware & Kinéis) | Flavius (C — Acoustic ML & Payload) | Voicu (D — Tracking) |
|---|---|---|---|---|---|
| **H0–H2** | Lock §10.3 23-byte & §14 contracts, repo, roles, demo story | OSM extract for Dobrogea | Configure Grove Kit + Kinéis KIM1, sensors & PPS timestamps working | Curate drone/engine audio datasets + physics-based payload/Doppler synthesizer | Simulator skeleton |
| **H2–H8** | | Criteria C1–C5 computed; first map | Edge FFT feature extractor + 23-byte binary packer + `ABCL Converter.json` | Train Head 1 (5-class drone type) & Head 2 (Loaded vs. Unloaded/Decoy) on 19-D features | Constant-velocity KF on simulated tracks |
| **H8–H16** | Mid-point integration: 23B packets → ML → tracker → map | AHP weights with mentor; tiers; sensitivity | Kinéis satellite uplink test + USB serial bridge + single-node DOA | Connect ML inference to Ciobo's 23-byte stream; emit §14.1 JSON; run FP test | IMM / particle filter; threatened-site estimate + velocity feedback |
| **H16–H24** | **Integration #1: end-to-end with hardware & recorded data** | Node placement (MCLP) + coverage curve | Loudspeaker TDOA/DOA localisation test (physical node + simulated peers) | De-Dopplerization integration with Voicu's velocity vector; 23B vs. full-audio ablation | Cone calibration, baseline comparison |
| **H24–H32** | Sleep in shifts | Damage-mapping workflow (Sentinel-1 before/after) | GNSS health / OSNMA jamming injection via Grove Potentiometer `A0` | Fine-tune Shahed (4-cyl) vs. Gerbera decoy (2-cyl) & loaded quadcopter thresholds | Dashboard backend |
| **H32–H40** | **Integration #2: scripted incursion replay (armed + decoy)** | Dashboard map polish | Error-budget chart & hardware telemetry verification | Confusion matrix, Armed-vs-Decoy ROC chart & FP/hour chart | Evaluation notebook |
| **H40–H46** | Pitch deck, rehearsal ×3, Q&A drill (§21) | Method slide | Hardware, Galileo sync & 23-byte Kinéis slide + cost | Acoustic ML & Payload/Decoy detection slide | Tracking slide |
| **H46–H48** | Buffer, record backup demo video | | | | |

**Golden rule:** at every integration point, **a working fake beats a broken real**. Keep simulated fallbacks for every sensor and satellite pass.

---

## 17. Demo script

**Total ≈ 5 minutes. Rehearse it.**

1. **(0:00) Hook.** *"20 August 2026: an explosive drone a few hundred metres from Neptun Deep. June: a drone explodes in Constanța port — and our coastal system couldn't see it."* One photo/map.
2. **(0:30) The gap.** Military protects military sites; refineries, ports, substations are blind. Decoys + zig-zags make it worse.
3. **(1:00) The map.** Omar shows Dobrogea: sites coloured by tier, rings, approach corridors from the Danube. *"Built from Copernicus and open data. Robust to how we weight it."*
4. **(1:45) The hardware node & Kinéis uplink.** Ciobo holds up the Grove + Kinéis KIM1 hardware node. Plays a drone sound → the node captures acoustic harmonics + local temperature/pressure, packs them into a **23-byte Kinéis satellite frame**, and triggers live. *"Under €400. Galileo keeps every node on the same microsecond, EGNOS gives its position, OSNMA proves it wasn't spoofed, and Kinéis relays the 23-byte fingerprint from anywhere."*
5. **(2:30) The ML classification & explosive payload analysis.** Flavius shows the cloud ML model decoding the 23-byte satellite packet: first clip is classified as an **unarmed Gerbera decoy / unloaded drone (🟡 Warning)**; second clip is classified from its de-Dopplerized Blade Passing Frequency and harmonic load ratio as an **armed drone carrying an explosive warhead (🔴 Critical Alert)**.
6. **(3:00) The prediction.** Voicu replays a scripted incursion: zig-zag track, cone, *"62% heading to site S-017, ETA 7 min, Armed Warhead prioritized over decoy"* → 🔴 alert to operator + MApN.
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

- **Passive sensing only.** Microphones and environmental sensors receive; nothing is transmitted against the drone (only 23-byte telemetry packets uplinked to Kinéis satellites). No jamming, no spoofing — those are military-only and would endanger ships and aircraft in an area already heavily affected by GNSS interference.
- **Privacy (GDPR).** Audio is processed into a 23-byte spectral feature vector on the hardware node; raw voice/audio never leaves the node.
- **Hand-off, not engagement.** The system recommends; MApN decides.
- **Attribution.** We record; the state attributes. Use "suspected" in all public material.
- **Sensitive data.** Site tiers are sensitive for real deployments — in the hackathon use only public data; in production, tier maps are shared only with authorised users.
- **Drone flights for testing.** Follow AACR (Romanian Civil Aeronautical Authority) rules; prefer loudspeaker playback over real flights near infrastructure.

---

## 20. Risks and mitigations

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Judges say "not enough space data" | Medium | High | §8 table on a slide; demo shows Galileo sync, OSNMA status, Kinéis 23-byte satellite link, Copernicus map and damage workflow explicitly |
| Judges say "this is a military problem" | Medium | High | Civilian user, passive, hand-off to MApN, crime use cases (smuggling drones) |
| Hardware / satellite pass unavailable indoors | High | High | Direct USB Serial / recorded 23-byte packet fallback feeding Flavius's live ML pipeline; backup video |
| No fixed-wing attack-drone or loaded-payload training data | High | Medium | Physics-based Harmonic & Doppler audio synthesizer + small-engine recordings; state the limitation |
| Too many false alarms in demo | Medium | High | Multi-node confirmation rule + Grove accelerometer (`LIS3DHTR`) vibration veto; demo on curated replay |
| GNSS PPS / OSNMA setup takes too long | Medium | Medium | Show PPS sync first (easier); OSNMA status from receiver / Grove Potentiometer `A0` live simulation |
| Integration fails late | Medium | High | §10.3 23-byte & §14 JSON contracts on day one; integration at H8, H16, H24, H32 |
| Numbers in pitch are wrong | Medium | High | Cite sources; verify against official releases; use only Romania/Black Sea numbers |
| Scope creep (sea drones, dark ships, cameras) | High | Medium | Put them in "next steps" slide only |

---

## 21. Questions judges will ask, with answers

1. **"Why not just use satellites to see the drones?"** — Sentinels revisit every few days and drones fly for minutes. Earth-observation satellites map what to protect and document damage; Galileo synchronises the ground sensors; and **Kinéis LEO satellites relay our 23-byte acoustic fingerprints** to the cloud ML engine.
2. **"Ukraine already has acoustic sensors — what's new?"** — Three things: (1) split-compute compression of Fourier & weather features into **23-byte Kinéis satellite packets** for off-grid/jammed zones, (2) **de-Dopplerized ML payload analysis** separating armed warheads from unarmed decoys, and (3) prioritisation by a **Copernicus-based tier map** with **Galileo OSNMA** authentication against spoofing.
3. **"How do you handle decoys and know if a drone carries an explosive payload?"** — Armed Shahed-136 drones use a 4-cylinder 2-stroke MD-550 boxer engine (~6,000 RPM, strong 4th-order firing harmonic at 400 Hz) whereas Gerbera decoys use a 2-cylinder hobby engine (~7,500–8,500 RPM); and on multirotors, adding an explosive warhead shifts the Blade Passing Frequency upward by $\sqrt{1 + M_p/M_0}$ (+20–40%) and elevates the blade-loading harmonic ratio ($A_2/A_1$ and THD). Flavius's cloud ML model de-Dopplerizes the 23-byte Kinéis packet and scores `armed_or_loaded` vs. `unloaded_or_decoy`.
4. **"What if GNSS is jammed at the sensor?"** — The node detects it, flags it in Byte `0` of the Kinéis UHF packet (401 MHz UHF is unaffected by L-band GPS jammers), and keeps time on a local oscillator for holdover; the tracker down-weights that node. The jamming report itself is live intelligence for STS.
5. **"How many false alarms?"** — Show the measured number from §15, the multi-node confirmation rule, and the `LIS3DHTR` mast-vibration veto.
6. **"Who pays?"** — Operators per site; state pilot; EU Black Sea hub and EDF. Show the cost curve.
7. **"Is it legal?"** — Passive sensing only; GDPR by design (only 23-byte spectral features leave the node, never raw audio); no countermeasures.
8. **"Why should STS care?"** — National GNSS interference map from distributed sensors relayed over Kinéis satellites; natural path to Galileo PRS-based time for state deployments.
9. **"What's next?"** — Pilot at one port or terminal; optical/thermal camera confirmation module; sea-drone module (hydrophones); integration with MApN and the EU hub.
10. **"How do you know your tiers are right?"** — AHP with expert input, Monte Carlo sensitivity, back-test on 2026 incidents.

---

## 22. Open decisions (next grilling round)

These are still unsettled — decide them as a team:

1. **Demo pilot site:** which single site is the story (Constanța port? Petromidia? Neptun Deep onshore)?
2. **Number of real hardware nodes** you can build (1, 3, more?) and what is simulated.
3. **Which GNSS receiver** — and does it actually expose OSNMA status? (Check before buying.)
4. **Who owns Module E** (fusion + dashboard)?
5. ~~**Mentor involvement:** will they fill the AHP matrix and do the blind ranking?~~ Closed: no mentor input. The team fills in the AHP matrix (decision [0020](docs/decisions/0020-team-ahp-no-mentor.md)).
6. **Product name** and one-line tagline.
7. **Pitch language:** English, Romanian, or both?
8. **Do we keep a "crime" use case** (smuggling drones across the Danube/Prut) in the pitch to match the theme name?
9. **Which numbers we cite** after verification.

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
- Audio & Payload ML: librosa, pyroomacoustics (DOA, GCC-PHAT), LightGBM, scikit-learn, PyTorch / TensorFlow
- Spaceborne SAR CV (`Mod C1`): Ultralytics YOLO11 (`onnxruntime`), CFAR + Sentinel-2 SCL masking
- Tracking: FilterPy, Stone Soup
- GNSS timing: gpsd, chrony (PPS), u-center / receiver tools
- Dashboard: FastAPI, Leaflet / MapLibre, Streamlit, kepler.gl

### Datasets (check licences)
- Drone audio: Al-Emadi et al. drone audio dataset (GitHub); DREGON
- Negatives: ESC-50, UrbanSound8K
- Spaceborne SAR & EW (`Mod C1`): Global Fishing Watch 4Wings (`public-global-sar-presence`, `public-global-presence`), Sentinel-1 IW GRD, GPSJam H3, GDELT, NAVAREA III
- Population: GHSL (JRC), Eurostat population grid
- Land cover: CORINE Land Cover, Urban Atlas
