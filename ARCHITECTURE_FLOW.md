# Dobrogea Shield — System Architecture & Data Flow (UML Reference)

> [!IMPORTANT]
> **Mandatory Context File:** This document represents the fundamental architectural perspective of **Dobrogea Shield** (correlated with [PROJECT_PLAN.md](file:///e:/Side%20Projects/Cassini/Cassini-BackDoor/PROJECT_PLAN.md)). Analyze this file before each prompt to keep all design, hardware, and software decisions aligned with the team's module boundaries and data contracts.

---

## 1. Team Responsibility Markers

Throughout all diagrams and data-flow specifications in this document, each team member's ownership is marked with a unique badge and color code:

| Marker | Owner | Module | Core Responsibility |
| :--- | :--- | :--- | :--- |
| 🟦 **`[OMAR :: MOD-A]`** | **Omar** | **Module A** (+ Map UI & Post-Impact EO) | Copernicus Sentinel-2/CLMS/DEM + OSM critical-site mapping, AHP/MCDA importance scoring (Tiers 1–3, ingesting H3 forecast & dark-vessel exposure), Monte Carlo sensitivity, MCLP sensor placement (`sites.geojson`, `nodes_plan.geojson`). |
| 🟧 **`[CIOBO :: MOD-B]`** | **Ciobo** | **Module B** (Edge Hardware Node, Sensor Gathering & Kinéis Satellite Uplink) | Hardware node configuration (Grove Beginner Kit + Kinéis KIM1 + mic/sensors), Galileo PPS microsecond sync, EGNOS position & OSNMA spoofing/jamming detection, environmental gathering (`DHT20` temp/humidity, `BMP280` pressure, `LIS3DHTR` vibration), 5-Gate Edge Noise Filtering (Gates 1–2) + FFT feature extraction + DOA/ToA, and **23-byte (184-bit) compression & uplink via Kinéis KIM1 to Kinéis LEO satellites**. |
| 🟩 **`[FLAVIUS :: MOD-C]`** | **Flavius** | **Module C** (YOLO11 Vision [Sentinel-1 SAR & Optical] + Post-Satellite Acoustic Payload ML) | **C1 (Space Intelligence — `Machine Learning/`):** Ultralytics `YOLO11s` Sentinel-1 SAR Dark-Vessel Detector (`mAP50=0.88`, `96.6%` recall, `0%` FP), C-Band Radar RFI Jamming Map, and LightGBM H3 GNSS Jamming/Drone Hotspot Forecaster (`next_week_watchlist.csv`).<br/>**C2 & C3 (Post-Satellite Acoustic ML):** Unpacks 23-byte Kinéis packets, applies Cloud Noise Gates 3–4, classifies **drone type** (fixed-wing Shahed vs. multirotor vs. non-drone) and **payload status (`armed_or_loaded` with explosive warhead vs. `unloaded_or_decoy`)** using de-Dopplerized BPF & harmonic ratios.<br/>**C4 (Visual YOLO Confirmation):** Optical/IR YOLO + SAHI + ByteTrack detector (drone vs. gull/aircraft). |
| 🟪 **`[VOICU :: MOD-D]`** | **Voicu** | **Module D** (Trajectory Prediction) | EKF/UKF/IMM & Particle Filter state estimation from acoustic + visual detections (with offshore dark-ship launch priors), zig-zag/loiter handling, GNN/JPDA data association, Monte Carlo 1–10 min probability cones, Bayesian tier-weighted target-site & ETA prediction, velocity vector feedback for Doppler correction. |
| 🟥 **`[SHARED :: MOD-E]`** | **Shared** *(Omar UI / Voicu Backend)* | **Module E** (Fusion, Alerting & Damage) | Multi-sensor confirmation rule ($\ge 2$ acoustic/camera nodes), payload-weighted risk scoring (`P(threat) × W(payload) × P(reach) × tier`), Watch/Warning/Alert dispatch (Operator, MApN, STS, ISU), unified Aircraft (`GPSJam`) + Ground (`Galileo OSNMA`) interference map, Sentinel-1/2 post-impact damage report. |
| 🛰️ **`[EU-SPACE]`** | **External** | **EU Space & Satellite Backbone** | Copernicus (Sentinel-1 SAR, Sentinel-2 L2A/SCL, CLMS, DEM, EMS), Galileo (PPS Timing, OSNMA Authentication, PRS roadmap), EGNOS (1–3 m accuracy & integrity), **Kinéis LEO Satellite Constellation** (23-byte UHF 401 MHz sensor uplink to Verhaert Connect MQTT). |

---

## 2. Master UML Component & Data-Flow Diagram

```mermaid
flowchart TB
    %% Styling per owner
    classDef space fill:#0b1d3a,stroke:#4da6ff,stroke-width:2px,color:#ffffff
    classDef omar fill:#10345c,stroke:#3399ff,stroke-width:2px,color:#ffffff
    classDef ciobo fill:#5c2d0c,stroke:#ff8c1a,stroke-width:2px,color:#ffffff
    classDef flavius fill:#124d2c,stroke:#2eb872,stroke-width:2px,color:#ffffff
    classDef voicu fill:#3b1b54,stroke:#a64dff,stroke-width:2px,color:#ffffff
    classDef shared fill:#5c1424,stroke:#ff4d6d,stroke-width:2px,color:#ffffff
    classDef user fill:#2b2b2b,stroke:#cccccc,stroke-width:1px,color:#ffffff

    %% ================= EU SPACE LAYER =================
    subgraph SPACE["🛰️ [EU-SPACE] EU Space & Satellite Backbone"]
        COP_SAR_S1["🛰️ Copernicus Sentinel-1 SAR (VV/VH) + GFW AIS<br/>(All-Weather Radar Vessel & RFI Jamming Scans)"]:::space
        COP_EO["🛰️ Copernicus Sentinel-2 (L2A & SCL Water Mask)<br/>+ CLMS + GLO-30 DEM"]:::space
        GAL_EGN["🛰️ Galileo (PPS + OSNMA) & EGNOS (SBAS)<br/>(Microsecond Sync, Spoofing Auth, 1–3m Integrity)"]:::space
        KINEIS["🛰️ Kinéis LEO Satellite Constellation (401 MHz UHF)<br/>& Verhaert Connect (AllThingsTalk MQTT)<br/>(Relays 23-Byte / 184-Bit Sensor Frames)"]:::space
    end

    %% ================= LAYER 1: MACRO SPACE ML (FLAVIUS) =================
    subgraph MOD_C_SPACE["🟩 [FLAVIUS :: MOD-C1] Macro Space Intelligence (Machine Learning/)"]
        C_S1_YOLO["🟩 [FLAVIUS] Ultralytics YOLO11s Sentinel-1 SAR Detector<br/>(blacksea_vessel_yolo11s.onnx: mAP50=0.88, 96.6% Recall, 0% FP)<br/>→ Flags AIS-Dark Vessels & C-Band Radar RFI Blind Spots"]:::flavius
        C_H3_FCST["🟩 [FLAVIUS] H3 Hexagonal LightGBM Next-Week Forecaster<br/>(GDELT 179 Drone Incidents + GPSJam + NAVAREA)<br/>→ next_week_watchlist.csv (#2 Neptun Deep, #4 Danube Delta)"]:::flavius
    end

    %% ================= MODULE A (OMAR) =================
    subgraph MOD_A["🟦 [OMAR :: MOD-A] Critical-Site Mapping & Sensor Placement"]
        A_INGEST["🟦 [OMAR] OSM Overpass + Copernicus Data Ingestion"]:::omar
        A_MCDA["🟦 [OMAR] AHP / MCDA Scoring (Criteria C1–C7)<br/>+ 10,000-Run Monte Carlo Sensitivity"]:::omar
        A_MCLP["🟦 [OMAR] DEM Viewshed & Acoustic Horizon<br/>+ MCLP Optimal Node Placement in Satellite Blind Spots"]:::omar
    end

    %% ================= MODULE B (CIOBO) =================
    subgraph MOD_B["🟧 [CIOBO :: MOD-B] Hardware Node Configuration, Sensor Gathering & Kinéis Uplink"]
        B_HW["🟧 [CIOBO] Physical Edge Node Hardware<br/>• Acoustic Sensor / Mic + Grove Beginner Kit<br/>• DHT20 (Temp/Hum), BMP280 (Pressure), LIS3DHTR (IMU)<br/>• Kinéis KIM1 Shield (401 MHz UHF) + Galileo/EGNOS PPS"]:::ciobo
        B_SYNC["🟧 [CIOBO] Galileo Timing & Environmental Capture<br/>• PPS-Disciplined ToA Timestamp (<100 ns)<br/>• OSNMA Auth & GNSS Jamming Flag<br/>• Temp T, Humidity H, Pressure P, Mast Vibration"]:::ciobo
        B_EDGE_DSP["🟧 [CIOBO] Edge Noise Gate (Gates 1–2) & 23-Byte Encoder<br/>• Gate 1: 70Hz Wind HPF + LIS3DHTR Mast-Vibration Veto<br/>• Gate 2: EMA Background Whitening + SFM + HPS Comb<br/>• Fixed-Point FFT (f0, H1..H4, Δf/Δt, DOA) → 184-Bit Pack"]:::ciobo
    end

    %% ================= MODULE C TACTICAL (FLAVIUS) =================
    subgraph MOD_C_TAC["🟩 [FLAVIUS :: MOD-C2/C3/C4] Post-Satellite Acoustic ML & Visual YOLO Confirmation"]
        C_DECODE["🟩 [FLAVIUS] Kinéis 23-Byte Unpacker & Cloud Noise Gates 3–4<br/>• Reconstructs 19-D Vector + c(T) & Air Density ρ(P,T,H)<br/>• Gate 3: RPM Stability & Monotonic Doppler S-Curve (vetoes mopeds/mowers)<br/>• Gate 4: ISO 9613-1 Attenuation Comp + 3D Elev (φ>5°) & OSM Road Mask"]:::flavius
        C_ML_TYPE["🟩 [FLAVIUS] Acoustic ML Head 1: Drone Type Classifier<br/>• Classifies: drone_fixed_wing (Shahed) | drone_multirotor (FPV)<br/>  vs. aircraft_helicopter | vehicle_road | background_wind"]:::flavius
        C_ML_PAYLOAD["🟩 [FLAVIUS] Acoustic ML Head 2: Payload & Warhead Analyzer<br/>• Evaluates De-Dopplerized BPF, Blade-Loading (A2/A1),<br/>  Cylinder-Order (A4/A2: 4-cyl Shahed vs 2-cyl Gerbera), THD<br/>• Outputs: armed_or_loaded (Explosive) vs. unloaded_or_decoy"]:::flavius
        C_CAM_YOLO["🟩 [FLAVIUS] Visual YOLOv8/11 + SAHI + ByteTrack<br/>• Short-Range Camera Confirmation (Drone vs. Gull/Aircraft)"]:::flavius
        C_TDOA["🟩/🟧 [FLAVIUS & CIOBO] Multi-Node TDOA Solver (≥3 Nodes)<br/>• Intersects Galileo-PPS ToA Hyperbolas with c(T) + DOA"]:::flavius
    end

    %% ================= MODULE D (VOICU) =================
    subgraph MOD_D["🟪 [VOICU :: MOD-D] Trajectory Prediction & Threat Estimation"]
        D_ASSOC["🟪 [VOICU] GNN / JPDA Data Association + Gate 5 Airspeed/ADS-B Veto<br/>(Multi-Target & Decoy Track Assignment)"]:::voicu
        D_FILTER["🟪 [VOICU] EKF / UKF / IMM & Particle Filter<br/>(Cruise, Coordinated Turn, Zig-Zag, Loiter)<br/>• Noise R scaled by GNSS Health & Confidence"]:::voicu
        D_CONE["🟪 [VOICU] Monte Carlo Forward Propagation (1–10 min)<br/>• Bayesian Tier-Weighted Destination Prior<br/>• P(site reached) & Median ETA"]:::voicu
    end

    %% ================= MODULE E (SHARED) =================
    subgraph MOD_E["🟥 [SHARED :: MOD-E] Fusion, Alerting, Dashboard & Post-Impact"]
        E_FUSE["🟥 [SHARED] Multi-Sensor Confirmation & Risk Engine<br/>• Rule: ≥2 Independent Nodes (Acoustic + Visual/Acoustic)<br/>• Risk = P(real) × W(payload) × P(reach) × Tier"]:::shared
        E_DASH["🟥 [SHARED] Live Operator & Command Dashboard<br/>• Watch 🟢 / Warning 🟡 / Alert 🔴 (Armed vs. Decoy Tag)<br/>• Unified GPSJam + Galileo OSNMA Interference Map"]:::shared
        E_DAMAGE["🟥 [SHARED / OMAR] Post-Impact Sentinel-1/2 Workflow<br/>• SAR Backscatter Log-Ratio & NBR Change Map<br/>• PDF/GeoJSON Forensic & Insurance Report"]:::shared
    end

    %% ================= STAKEHOLDERS =================
    subgraph USERS["🎯 End Users & Institutional Stakeholders"]
        U_OP["🏭 Critical-Infrastructure Operators<br/>(Constanța Port, Petromidia, Neptun Deep, Cernavodă)"]:::user
        U_MIL["🛡️ MApN (Air Defence) & ISU (Emergency)"]:::user
        U_STS["📡 STS (GNSS Interference & Galileo PRS) & DIICOT / Insurers"]:::user
    end

    %% ================= DATA FLOWS =================
    COP_SAR_S1 -->|"Sentinel-1 VV/VH Tiles + GFW AIS"| C_S1_YOLO
    COP_EO -->|"Sentinel-2 SCL Water Mask"| C_S1_YOLO
    C_S1_YOLO -->|"sar_vessel_scan.csv & s1_rfi_map.png"| C_H3_FCST
    C_H3_FCST -->|"next_week_watchlist.csv & h3_hotspots.csv (Threat Exposure C5)"| A_MCDA
    C_S1_YOLO -->|"Offshore Dark-Ship Launch Priors"| D_ASSOC

    COP_EO -->|"Sentinel-2 L2A, CORINE, GHSL, DEM"| A_INGEST
    A_INGEST --> A_MCDA
    A_MCDA -->|"sites.geojson (Score 0–100, Tiers 1–3)"| A_MCLP
    A_MCLP -->|"nodes_plan.geojson (Deploy in RFI/Jamming Blind Spots)"| B_HW
    A_MCLP -->|"nodes_plan.geojson (Camera Viewsheds)"| C_CAM_YOLO
    A_MCDA -->|"sites.geojson (Protection Rings & Tiers)"| D_CONE
    A_MCDA -->|"sites.geojson (Map Layer & Tier Weights)"| E_FUSE

    GAL_EGN -->|"PPS Timing, EGNOS Corrections, OSNMA Bits"| B_HW
    GAL_EGN -->|"Authenticated Time & Position"| C_CAM_YOLO

    B_HW -->|"Raw Audio + DHT20/BMP280/IMU + PPS"| B_SYNC
    B_SYNC -->|"PPS ToA + Weather (T,H,P) + gnss_status"| B_EDGE_DSP
    B_EDGE_DSP ==>|"AT+TX: 23-Byte (184-Bit) Feature Frame"| KINEIS
    KINEIS ==>|"MQTT RAW_DATA + ABCL JSON"| C_DECODE
    B_EDGE_DSP -.->|"Direct USB Serial / Local Replay Fallback (Indoor Demo)"| C_DECODE

    C_DECODE --> C_ML_TYPE
    C_DECODE --> C_ML_PAYLOAD
    C_ML_TYPE --> C_TDOA
    C_ML_PAYLOAD --> C_TDOA
    C_TDOA -->|"Acoustic Detection JSON (§14.1: class, payload_assessment, bearing/TDOA)"| D_ASSOC
    C_CAM_YOLO -->|"Visual Detection JSON (§14.1: sensor=camera_rgb/ir, class, bearing)"| D_ASSOC

    D_ASSOC --> D_FILTER
    D_FILTER -.->|"Velocity Vector v_drone Feedback (De-Dopplerization)"| C_DECODE
    D_FILTER --> D_CONE
    D_CONE -->|"Track JSON (§14.2: state, cov, cone, ETA)"| E_FUSE

    B_SYNC -->|"Ground OSNMA Jamming Flags"| E_DASH
    C_H3_FCST -->|"Macro H3 Jamming Forecast Layer"| E_DASH
    E_FUSE --> E_DASH
    COP_SAR_S1 -->|"Before/After SAR Scenes"| E_DAMAGE

    E_DASH -->|"🟡/🔴 Early Warning + Recommended Action"| U_OP
    E_DASH -->|"🔴 Verified Track + Armed/Decoy Status + ETA"| U_MIL
    E_DASH -->|"Unified GNSS & Radar Jamming Map"| U_STS
    E_DAMAGE -->|"Forensic Damage Polygon & Evidence Log"| U_STS
```

---

## 3. End-to-End UML Sequence Diagram (Runtime Data Flow & Contracts)

```mermaid
sequenceDiagram
    autonumber
    participant EO as 🛰️ Copernicus / Galileo / Kinéis
    participant C1 as 🟩 [FLAVIUS] Mod C1<br/>(Space YOLO11 & H3 Forecast)
    participant A as 🟦 [OMAR] Module A<br/>(Sites & Placement)
    participant B as 🟧 [CIOBO] Module B<br/>(Hardware & Kinéis Uplink)
    participant C2 as 🟩 [FLAVIUS] Mod C2–C4<br/>(Acoustic Payload ML & Cam YOLO)
    participant D as 🟪 [VOICU] Module D<br/>(Kalman/IMM Tracker)
    participant E as 🟥 [SHARED] Module E<br/>(Fusion & Dashboard)
    participant OPS as 🎯 Operator / MApN / STS

    Note over EO,A: PHASE 1 — Macro Space Intelligence & Sensor Placement
    EO->>C1: Sentinel-1 VV/VH SAR + Sentinel-2 SCL + GFW AIS + GPSJam + GDELT
    C1->>C1: Run YOLO11s ONNX (dark vessels + C-band RFI) & LightGBM H3 Forecaster
    C1->>A: Publish next_week_watchlist.csv (#2 Neptun Deep, #4 Danube Delta) & sar_vessel_scan.csv
    EO->>A: Sentinel-2 L2A, CLMS, GHSL population, GLO-30 DEM, OSM
    A->>A: Compute C1–C7, AHP weights, 10k Monte Carlo sensitivity, MCLP placement
    A->>D: Publish sites.geojson (§14.3: site_id, score, tier, ring_m)
    A->>E: Publish sites.geojson + nodes_plan.geojson

    Note over EO,B: PHASE 2 — Edge Hardware Sensing, Noise Gates 1–2 & 23-Byte Kinéis Uplink (Ciobo)
    EO->>B: Galileo PPS pulse (<100 ns) + EGNOS position + OSNMA auth bits
    B->>B: Gather Grove sensors: Audio + DHT20 (T, H) + BMP280 (P) + LIS3DHTR (Vibration)
    B->>B: Gate 1 (70Hz HPF + IMU Veto) & Gate 2 (EMA Whitening + SFM + HPS Comb)
    B->>B: Extract f0, Δf/Δt, Harmonics H1..H4, Band Energies, DOA → Pack 23-Byte (184-Bit) frame
    B->>EO: Transmit 23-byte hex payload via Kinéis KIM1 shield (401 MHz UHF)

    Note over EO,C2: PHASE 3 — Satellite Extraction, Acoustic Payload ML & Visual YOLO Confirmation (Flavius)
    EO->>C2: Deliver 23-byte payload via Kinéis Ground Station → Verhaert Connect MQTT (ABCL)
    C2->>C2: Unpack 19-D vector; compute c(T) & ρ(P,T,H); apply Noise Gates 3–4 (RPM stability, Doppler S-curve, ISO 9613-1)
    C2->>C2: Acoustic ML Head 1 (Drone Type) & Head 2 (Payload: Armed Warhead vs. Unloaded/Gerbera Decoy)
    C2->>C2: Visual YOLOv8/11 + SAHI + ByteTrack camera confirmation (drone vs. gull/aircraft)
    C2->>D: Emit Detection JSON (§14.1: class, class_conf, payload_assessment, bearing, tdoa_ref)

    Note over C2,D: PHASE 4 — Trajectory Filtering, De-Doppler Feedback & Threat Cone (Voicu)
    D->>D: GNN/JPDA Association + Gate 5 (Airspeed & ADS-B Veto) + IMM/EKF/Particle Filter Update
    D-->>C2: Feedback estimated velocity vector v_drone for multi-frame Doppler refinement
    D->>D: Monte Carlo propagation (1, 5, 10 min) × Bayesian Tier Prior → P(reach), ETA
    D->>E: Emit Track JSON (§14.2: state, cov_m, p_real, payload_status, prediction[], threatened_sites[])

    Note over E,OPS: PHASE 5 — Multi-Sensor Fusion, Alerting & Post-Impact EO (Shared / Omar)
    E->>E: Confirm (≥2 nodes/modalities) + Compute Risk = P(real) × W(payload) × P(reach) × Tier
    E->>OPS: 🔴 ALERT (Operator + MApN + ISU): Threatened Site, ETA, Armed vs. Decoy, Action
    E->>OPS: 📡 Unified Aircraft (GPSJam) + Ground (Galileo OSNMA) + Radar (S1 RFI) EW Map to STS
    EO->>E: Post-Incident Sentinel-1 SAR / Sentinel-2 before & after scenes
    E->>OPS: Export Change-Detection Damage Polygon & Forensic Report (Insurers, DIICOT)
```

---

## 4. Module-by-Module Data Flow & Interface Matrix

| Hop | Producer | Consumer | Format / Protocol | Key Fields Transferred | Failure / Fallback Mode |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **0** | 🟩 **Flavius (Mod C1 — `Machine Learning/`)** | 🟦 **Omar (Mod A)**, 🟪 **Voicu (Mod D)**, 🟥 **Mod E** | `next_week_watchlist.csv`, `sar_vessel_scan.csv`, `s1_rfi_map.png` | H3 cell rank, `risk_score`, `expected_hit_rate`, YOLO11 dark-vessel coords (`ais_matched=False`), C-band RFI blind spots | Pre-computed 1-year artifacts already committed in `Machine Learning/data/outputs/`. |
| **1** | 🟦 **Omar (Mod A)** | 🟧 **Ciobo (Mod B)** & 🟩 **Flavius (Mod C4)** | `nodes_plan.geojson` (Static file) | `node_id`, `lat`, `lon`, `alt_m`, `acoustic_horizon_m`, `viewshed_polygon`, `covered_sites[]` | Manual coordinates around demo pilot site (e.g., Constanța Port / Petromidia / Neptun Deep). |
| **2** | 🟦 **Omar (Mod A)** | 🟪 **Voicu (Mod D)** & 🟥 **Module E** | `sites.geojson` (§14.3 GeoJSON) | `site_id`, `name`, `category`, `C1..C7`, `score` (0–100), `tier` (1–3), `p_tier1`, `ring_m`, `geometry` | Pre-baked `sites.geojson` committed to repo at H8. |
| **3** | 🟧 **Ciobo (Mod B)** | 🛰️ **Kinéis Satellite** $\rightarrow$ 🟩 **Flavius (Mod C2/C3)** | **23-Byte (184-Bit) Binary Frame** (`AT+TX` $\rightarrow$ Verhaert Connect MQTT + `ABCL Converter.json`) | `node_id`, `osnma`, `gnss_health`, `toa_ms_offset`, `temp_half_deg`, `humidity_pct`, `pressure_mbar`, `f0_tenths_hz`, `doppler_slope`, `harmonics_db[4]`, `band_energy[3]`, `bw_and_crest`, `doa_az_el`, `spl_and_sigma`, `imu_vibration`, `mode_and_ref` | Direct USB Serial / local JSON bridge from Arduino/laptop to Flavius's ML service during indoor stage demo. |
| **4** | 🟩 **Flavius (Mod C2/C3/C4)** | 🟪 **Voicu (Mod D)** & 🟥 **Module E** | `detection` JSON (§14.1 over WebSocket/HTTP) | `node_id`, `sensor` (`"acoustic"` \| `"camera_rgb"` \| `"camera_ir"`), `t_utc`, `node_pos`, `gnss_status`, `class`, `class_conf`, `bearing_deg`, `bearing_sigma_deg`, `tdoa_ref`, `extra.payload_assessment` | Pre-recorded 23-byte satellite packet + video replay feeding live ML/YOLO inference. |
| **5** | 🟪 **Voicu (Mod D)** | 🟩 **Flavius (Mod C2/C3)** | Velocity Feedback JSON (Internal pub/sub) | `track_id`, `lat`, `lon`, `speed_mps`, `heading_deg` | Flavius's ML model uses single-node `doppler_slope` (Byte 9) + Doppler-invariant harmonic ratios ($H_2-H_1$, $H_4-H_2$). |
| **6** | 🟪 **Voicu (Mod D)** | 🟥 **Module E** | `track` JSON (§14.2 over WebSocket/HTTP) | `track_id`, `state`, `cov_m`, `class`, `p_real`, `payload_status`, `confirmations[]`, `prediction[]` (60s, 300s, 600s cones), `threatened_sites[]` | Constant-velocity Kalman baseline if IMM/Particle filter diverges. |
| **7** | 🟥 **Module E** | 🎯 **Operators, MApN, STS, ISU, Insurers** | FastAPI + Leaflet/Streamlit UI + PDF/GeoJSON Report | Live map (H3 forecast + dark ships + sites + tracks), 🟢/🟡/🔴 alert cards, unified EW jamming heatmap, Sentinel-1/2 damage polygon | Recorded backup video of full scripted incursion replay (§17). |
