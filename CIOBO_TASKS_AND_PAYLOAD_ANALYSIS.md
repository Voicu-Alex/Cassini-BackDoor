# Module B (Ciobo) & Module C (Flavius) — Edge Hardware, 23-Byte Kinéis Uplink & Acoustic Payload ML Specification

> **Updated Ownership Split (28 Nov 2026):**
> - **🟧 Ciobo — Module B (Edge Hardware Node, Sensor Gathering & Kinéis Satellite Uplink):** Configures the physical hardware node (Grove Beginner Kit + Kinéis KIM1 + microphone + Galileo PPS/EGNOS/OSNMA), gathers raw acoustic and environmental sensor data (`DHT20` temp/humidity, `BMP280` pressure, `LIS3DHTR` vibration), extracts the lightweight edge Fourier/DOA features, packs the **optimal 23-byte (184-bit) frame**, and transmits it via the **Kinéis KIM1 module and Kinéis satellites** (+ TDOA/DOA geometry).
> - **🟩 Flavius — Module C (Post-Satellite Acoustic ML: Drone Type & Explosive Payload Detection):** Extracts the 23-byte sensor data from the Kinéis satellite stream (Verhaert Connect MQTT / ABCL) and trains/runs the **Dual-Head Machine Learning model** in the cloud to (1) **classify drone type** (`drone_fixed_wing` Shahed vs. `drone_multirotor` FPV vs. non-drone negatives) and (2) **detect payload status (`armed_or_loaded` with explosive warhead vs. `unloaded_or_decoy`)** using Part 2 below.
> - **Source Context:** Synchronized with [PROJECT_PLAN.md](file:///e:/Side%20Projects/Cassini/Cassini-BackDoor/PROJECT_PLAN.md) and [ARCHITECTURE_FLOW.md](file:///e:/Side%20Projects/Cassini/info/ARCHITECTURE_FLOW.md).

---

## Part 1: Ciobo's Extracted Tasks from `PROJECT_PLAN.md`

### 1.1 Core Objective ([§10.1](file:///e:/Side%20Projects/Cassini/Cassini-BackDoor/PROJECT_PLAN.md#L337-L340))
Build a low-cost (< €500) passive acoustic sensor node that:
1. **Hears** an approaching drone at night or in fog,
2. **Classifies** what type of drone it is (and whether it carries an explosive payload vs. decoy/unloaded),
3. **Estimates Direction of Arrival (DOA)** from a single node and **3D/2D position (TDOA)** across $\ge 3$ nodes,
4. **Synchronizes time to microseconds** via **Galileo PPS**, validates node position via **EGNOS**, and detects **GNSS jamming/spoofing** via **Galileo OSNMA** and $C/N_0$ monitoring.

---

### 1.2 Detailed Task Checklist by Phase ([§10](file:///e:/Side%20Projects/Cassini/Cassini-BackDoor/PROJECT_PLAN.md#L335-L419), [§14.1](file:///e:/Side%20Projects/Cassini/Cassini-BackDoor/PROJECT_PLAN.md#L566-L588), [§15](file:///e:/Side%20Projects/Cassini/Cassini-BackDoor/PROJECT_PLAN.md#L635), [§16](file:///e:/Side%20Projects/Cassini/Cassini-BackDoor/PROJECT_PLAN.md#L648-L658), [§17](file:///e:/Side%20Projects/Cassini/Cassini-BackDoor/PROJECT_PLAN.md#L670))

#### A. Hardware & EU Space Setup (H0–H8) — *Adapted to Available Hackathon Hardware*
> **Locked Hardware Stack:** Laptop (internal microphone + Python DSP/ML) + **SeeedStudio Grove Beginner Kit** + **Kinéis KIM1 Shield** (+ Arduino Uno Rev3 spare).
> - **No Raspberry Pi needed for the demo:** Your laptop's internal microphone + Python handles the 16 kHz audio capture, log-mel CNN classification, and Fourier payload analysis live on stage, while multi-mic DOA and 3-node TDOA are simulated/replayed in Python from synthetic multi-channel arrays.
> - **Do we need to use the Grove + Kinéis kit?** In `Presentation Technical Guide.pdf` (Slide 13), organizers note: *"PLEASE ENCOURAGE TEAMS TO WORK WITH THE KIT AND TAKE PICTURE OF THEM WORKING WITH IT DURING THE WEEKEND!"* Plugging the Grove + Kinéis kit into your laptop via USB lets you (1) take the required weekend photo with a working satellite IoT node, (2) read real live `DHT20` Temperature & `BMP280` Pressure over Serial to compute the speed of sound $c(T) = 331.3 + 0.606 \cdot T$, and (3) optionally trigger the Grove Buzzer/OLED & 23-byte Kinéis uplink when your laptop mic detects an armed drone!

- [ ] **Assemble Edge Node Hardware ([§10.4](file:///e:/Side%20Projects/Cassini/Cassini-BackDoor/PROJECT_PLAN.md#L353-L366)):**
  - Laptop internal mic (16+ kHz live capture) + USB Serial connection to **SeeedStudio Grove Beginner Kit + Kinéis KIM1 Shield** for live weather readings (`DHT20`/`BMP280`), hardware acoustic trigger/buzzer (`A2`/`D5`), GNSS jamming simulation (`Potentiometer A0`), and 23-byte Kinéis satellite backhaul demo.
- [ ] **Galileo PPS Time Sync & EGNOS/OSNMA Status ([§8](file:///e:/Side%20Projects/Cassini/Cassini-BackDoor/PROJECT_PLAN.md#L218-L220), [§10.5](file:///e:/Side%20Projects/Cassini/Cassini-BackDoor/PROJECT_PLAN.md#L369-L373)):**
  - Stamp audio buffers with GNSS PPS-disciplined UTC timestamps (`t_utc`, `time_source: "gnss_pps"`).
  - Read or simulate GNSS health indicators: fix type (`3d`), `sbas_egnos: true`, `galileo_sats`, `osnma` (`authenticated | not_available | failed`), and `health` (`ok | degraded | suspected_jamming | suspected_spoofing`).
- [ ] **Speed-of-Sound Environmental Calibration ([§10.3](file:///e:/Side%20Projects/Cassini/Cassini-BackDoor/PROJECT_PLAN.md#L351), [§10.6](file:///e:/Side%20Projects/Cassini/Cassini-BackDoor/PROJECT_PLAN.md#L394)):**
  - Compute real-time speed of sound from node temperature $T$ (°C) and relative humidity:
    $$c(T) \approx 331.3 + 0.606 \cdot T \text{ (m/s)}$$
  - Feed $c(T)$ directly into the DOA and TDOA solvers to eliminate the ~1.8% temperature-induced distance error.

#### B. Acoustic Signal Processing & ML Classification (H2–H16)
- [ ] **Audio Capture & Feature Extraction ([§10.5](file:///e:/Side%20Projects/Cassini/Cassini-BackDoor/PROJECT_PLAN.md#L369-L371)):**
  - Capture $\ge 16\text{ kHz}$ audio streams.
  - Extract **log-mel spectrograms** (64 mel bands, 25 ms window, 10 ms hop) + **STFT fundamental frequency ($f_0$) and harmonic tracks**.
- [ ] **Train / Fine-Tune 5-Class Acoustic Classifier ([§10.5](file:///e:/Side%20Projects/Cassini/Cassini-BackDoor/PROJECT_PLAN.md#L371), [§10.7](file:///e:/Side%20Projects/Cassini/Cassini-BackDoor/PROJECT_PLAN.md#L399-L405)):**
  - Classes: `drone_fixed_wing` (Shahed/Geran piston engine), `drone_multirotor` (FPV/quadcopter), `aircraft_helicopter`, `vehicle_road`, `background_wind`.
  - Datasets: Al-Emadi Drone Audio Dataset, DREGON, ESC-50 / UrbanSound8K negatives, plus piston-engine / synthetic samples.
- [ ] **Single-Node Direction of Arrival — DOA ([§10.5](file:///e:/Side%20Projects/Cassini/Cassini-BackDoor/PROJECT_PLAN.md#L372)):**
  - Implement **GCC-PHAT** or **SRP-PHAT / MUSIC** (via `pyroomacoustics`) across microphone pairs to output `bearing_deg`, `bearing_sigma_deg`, and `elevation_deg`.

#### C. Multi-Node Localization & Data Contract Integration (H8–H24)
- [ ] **Multi-Node TDOA Solver ([§10.6](file:///e:/Side%20Projects/Cassini/Cassini-BackDoor/PROJECT_PLAN.md#L376-L385)):**
  - For $\ge 3$ nodes hearing event `tdoa_ref`, solve hyperbolic intersection:
    $$c(T) \cdot (t_i - t_j) = \|\mathbf{x} - \mathbf{p}_i\|_2 - \|\mathbf{x} - \mathbf{p}_j\|_2$$
    using non-linear least squares (`scipy.optimize.least_squares`) combined with DOA bearings.
- [ ] **Emit `§14.1` Detection JSON Messages to Voicu's Tracker ([§14.1](file:///e:/Side%20Projects/Cassini/Cassini-BackDoor/PROJECT_PLAN.md#L566-L588)):**
  - Stream real-time detections to Module D (Voicu) and Module E (Dashboard), plus pack the 23-byte Kinéis satellite alert when running over the KIM1 hardware shield.

#### D. Verification Benchmarks ("Outside Judge") & Stage Demo (H16–H46)
- [ ] **Classifier Benchmark ([§10.8](file:///e:/Side%20Projects/Cassini/Cassini-BackDoor/PROJECT_PLAN.md#L408), [§15](file:///e:/Side%20Projects/Cassini/Cassini-BackDoor/PROJECT_PLAN.md#L635)):** Recall $\ge 0.90$ on drone class on held-out audio; projected false-alarm rate $< 1$ false alarm per node per day.
- [ ] **Loudspeaker Field/Room Localization Test ([§10.8](file:///e:/Side%20Projects/Cassini/Cassini-BackDoor/PROJECT_PLAN.md#L409)):** Play drone audio from a speaker at known coordinates $\rightarrow$ measure median localization error (target $< 30\text{ m}$ at $300\text{ m}$ equivalent scale).
- [ ] **PPS vs. NTP Clock Sync Proof ([§10.8](file:///e:/Side%20Projects/Cassini/Cassini-BackDoor/PROJECT_PLAN.md#L410)):** Show two PPS-disciplined timestamps agree within $< 1\text{ ms}$ on an acoustic impulse (clap) vs. $1\text{–}20\text{ ms}$ NTP drift, and generate the **Error-Budget Chart** ([§10.6 table](file:///e:/Side%20Projects/Cassini/Cassini-BackDoor/PROJECT_PLAN.md#L389-L395)).
- [ ] **Live Stage Demo at Minute 1:45 ([§17](file:///e:/Side%20Projects/Cassini/Cassini-BackDoor/PROJECT_PLAN.md#L670)):** Hold up the physical node, play a drone sound from a phone/speaker, and show the live detection, Galileo/OSNMA authentication status, and payload classification appear on the dashboard.

---

## Part 2: NEW FEATURE — Acoustic Drone Payload & Warhead Analysis (Explosive Payload vs. Unloaded / Decoy)

### 2.1 Why This Feature Is a Game-Changer for *Dobrogea Shield*
In [PROJECT_PLAN.md §3.2](file:///e:/Side%20Projects/Cassini/Cassini-BackDoor/PROJECT_PLAN.md#L76) and [§21 Q3](file:///e:/Side%20Projects/Cassini/Cassini-BackDoor/PROJECT_PLAN.md#L743), one of the biggest operational problems in the Black Sea and Danube Delta is **decoys and payload ambiguity**:
- Russia launches cheap, unarmed **Gerbera decoys** alongside armed **Shahed-136 (Geran-2)** attack drones (carry a **40–50 kg explosive warhead**) so defenders waste €500k+ missiles on €2k foam decoys.
- Along the Danube/Prut border, small **multirotor/FPV drones** may be flying **unloaded** (reconnaissance/scouting) or **heavily loaded** (carrying an explosive warhead or smuggled contraband).

Currently, [§21 Q3](file:///e:/Side%20Projects/Cassini/Cassini-BackDoor/PROJECT_PLAN.md#L743) treats decoy separation as "an open research question." **With physics-based Fourier harmonic analysis and de-Dopplerized motor/propeller acoustics, Module B can estimate whether an incoming drone carries a heavy/explosive payload (`armed_loaded`) vs. no payload (`unloaded_or_decoy`).**

---

### 2.2 The Physics & Aerodynamics: How Payload Mass Changes Drone Sound

A drone's acoustic emission comes from two physical mechanisms: **propeller aerodynamics** (Blade Passing Frequency $f_{\text{BPF}}$ + loading/vortex harmonics) and **motor/engine mechanics** (electric brushless commutation or internal-combustion cylinder firing $f_{\text{fire}}$). Adding an explosive payload alters both:

#### Case A: Multirotor / FPV Quadcopters (Loaded with Explosive/Cargo vs. Unloaded)
1. **Thrust-to-RPM Scaling Law:**
   To stay aloft at steady altitude (or forward pitch angle $\theta$), total propeller thrust $T$ must balance total weight:
   $$T = \frac{(M_{\text{empty}} + M_{\text{payload}}) \cdot g}{\cos\theta}$$
   Because propeller thrust scales quadratically with rotational speed ($T = C_T \rho n^2 D^4$, where $n = \text{RPM}/60$ and $D$ is propeller diameter), adding a payload of mass $M_{\text{payload}}$ forces the Electronic Speed Controllers (ESCs) to increase motor RPM by:
   $$\frac{\text{RPM}_{\text{loaded}}}{\text{RPM}_{\text{unloaded}}} \approx \sqrt{1 + \frac{M_{\text{payload}}}{M_{\text{empty}}}}$$
2. **Upward Shift in Blade Passing Frequency ($f_{\text{BPF}}$):**
   For a rotor with $N_b$ blades (typically $N_b = 2$ or $3$), the fundamental Blade Passing Frequency is:
   $$f_{\text{BPF}} = \frac{N_b \cdot \text{RPM}}{60}$$
   - **Concrete Example:** A tactical quadcopter ($M_{\text{empty}} = 2.0\text{ kg}$, $N_b = 2$ blades) hovers unloaded at $\text{RPM}_{\text{unloaded}} = 5,400\text{ RPM} \implies f_{\text{BPF}} = 180\text{ Hz}$.
   - When loaded with a **$1.5\text{ kg}$ explosive warhead** ($M_{\text{payload}} / M_{\text{empty}} = 0.75$), required RPM rises by $\sqrt{1.75} \approx 1.323 \times \implies \text{RPM}_{\text{loaded}} \approx 7,144\text{ RPM}$, shifting $f_{\text{BPF}}$ from **$180\text{ Hz} \rightarrow 238\text{ Hz}$ (+32.3% frequency shift)**, with all harmonics $k \cdot f_{\text{BPF}}$ ($2f_{\text{BPF}}, 3f_{\text{BPF}}, \dots$) expanding proportionally!
3. **Harmonic Distortion & Blade-Loading Noise (Gutin / Dipole Noise):**
   Propeller tonal noise consists of **thickness noise** (monopole, volume displacement of air) and **loading noise** (dipole, pressure differential across the blade surface creating lift). When carrying a heavy payload, blade loading increases dramatically, causing the **higher-order harmonic amplitudes ($k = 2, 3, 4, 5$) to grow relative to the fundamental ($k = 1$)**—measurable via **Total Harmonic Distortion (THD)** and **Harmonic Energy Ratio (HER)**.
4. **Control-Loop Jitter & Inter-Rotor Spread ($\sigma_{\text{BPF}}$):**
   An unloaded drone has high thrust margin and agile PID response (rapid, light RPM micro-adjustments). A drone carrying a heavy explosive payload has high rotational inertia and operates near motor saturation: its four motors run at slightly different sustained RPMs to balance an off-center warhead, widening the **spectral bandwidth ($\Delta B_{-3\text{dB}}$)** around each BPF peak and raising low-frequency turbulence noise ($500\text{–}2000\text{ Hz}$).

---

#### Case B: Fixed-Wing Loitering Munitions (Armed `Shahed-136 / Geran-2` vs. Unarmed `Gerbera` Decoy)
In the Black Sea theater, fixed-wing one-way attack drones and their decoys have distinct propulsion architectures and wing-loading physics:

| Acoustic & Mechanical Parameter | **Armed Attack Drone (`Shahed-136 / Geran-2`)** | **Unarmed Decoy (`Gerbera`)** | **Same Fixed-Wing Airframe: Loaded vs. Empty** |
| :--- | :--- | :--- | :--- |
| **Payload / Total Mass** | **40–50 kg high-explosive warhead** (~200 kg MTOW) | **0 kg warhead** (or light radar reflector; ~18 kg MTOW) | $+50\text{ kg}$ warhead increases total mass by ~33% |
| **Engine Architecture** | **Mado MD-550** (or L550E): **4-cylinder**, 2-stroke horizontally opposed boxer engine (~550 cc, 50 HP) | **DLE-60** (or Stinger 70): **2-cylinder**, 2-stroke hobby model engine (~60 cc, 7 HP) | Identical engine, but loaded drone requires higher throttle & angle of attack ($\alpha$) |
| **Cruise RPM & Shaft Freq ($f_{\text{rot}}$)** | **5,500–6,000 RPM** $\implies f_{\text{rot}} = \frac{\text{RPM}}{60} \approx \mathbf{91\text{–}100\text{ Hz}}$ | **7,000–8,500 RPM** $\implies f_{\text{rot}} = \frac{\text{RPM}}{60} \approx \mathbf{117\text{–}142\text{ Hz}}$ | Loaded airframe has higher induced drag $D_i \propto W^2 / (\rho v^2 b^2) \implies$ higher cruise RPM or slower speed $v$ at max throttle |
| **Cylinder Firing Cadence ($f_{\text{fire}}$) & BPF ($N_b = 2$)** | 4 cylinders (2-stroke) + 2-blade prop: dominant tonal peaks at **$100\text{ Hz}$ ($f_{\text{rot}}$), $200\text{ Hz}$ ($f_{\text{BPF}}$), and strong 4th-order cylinder-firing harmonic at $400\text{ Hz}$** ($4 f_{\text{rot}}$) | 2 cylinders (2-stroke) + smaller 2-blade prop: higher fundamental **$235\text{–}285\text{ Hz}$ ($f_{\text{BPF}}$)**, weaker 4th-order engine-to-BPF ratio, faster high-frequency roll-off | Higher blade loading under warhead weight elevates **$A_{2\cdot\text{BPF}} / A_{1\cdot\text{BPF}}$** and exhaust pulse crest factor |

---

### 2.3 Solving the Doppler Effect Trap (Why Single-Mic Raw Frequency Fails & How We Fix It)

#### The Trap
When a drone flies at speed $v_{\text{drone}}$ (e.g., $50\text{ m/s}$ for a Shahed, or $20\text{ m/s}$ for a quadcopter), the frequency recorded by a stationary microphone is shifted by the **acoustic Doppler effect**:
$$f_{\text{obs}}(t) = f_{\text{source}} \cdot \frac{c(T)}{c(T) - v_r(t)}, \quad \text{where } v_r(t) = \mathbf{v}_{\text{drone}} \cdot \hat{\mathbf{u}}_{\text{node}}(t) = \|\mathbf{v}_{\text{drone}}\| \cos\psi(t)$$
At $c = 340\text{ m/s}$, a drone approaching at $v_r = +50\text{ m/s}$ shifts all frequencies upward by **$\frac{340}{340 - 50} = +17.2\%$**!
- Without Doppler correction, an **approaching unloaded drone** ($+17\%$ Doppler shift) looks identical in raw frequency to a **hovering/slow loaded drone** ($+20\%$ payload RPM shift).

#### Our 3-Stage De-Dopplerization Solution (Unique to *Dobrogea Shield*)

1. **Stage 1 — Closed-Loop Velocity Feedback from Voicu's Tracker / Multi-Node TDOA (Exact De-Dopplerization):**
   - Because our network uses $\ge 3$ Galileo-PPS-synchronized nodes ([§10.6](file:///e:/Side%20Projects/Cassini/Cassini-BackDoor/PROJECT_PLAN.md#L376)) and Voicu's Kalman filter ([§12.3](file:///e:/Side%20Projects/Cassini/Cassini-BackDoor/PROJECT_PLAN.md#L483)), we know the drone's 3D position $\mathbf{x}(t)$ and velocity vector $\mathbf{v}_{\text{drone}}(t)$.
   - For each acoustic node $i$ at position $\mathbf{p}_i$, we compute the radial velocity $v_{r,i}(t) = \mathbf{v}_{\text{drone}}(t) \cdot \frac{\mathbf{p}_i - \mathbf{x}(t)}{\|\mathbf{p}_i - \mathbf{x}(t)\|}$ and use the node's `BME280`/`DHT20` speed of sound $c(T)$ to recover the **exact rest-frame source frequency**:
     $$f_{\text{source}} = f_{\text{obs},i}(t) \cdot \left(1 - \frac{v_{r,i}(t)}{c(T)}\right)$$
   - **Bonus physics cross-check:** An unloaded fixed-wing drone flying at high RPM travels *faster* ($v_{\text{drone}} \uparrow$), whereas a heavily loaded drone at high RPM travels *slower* ($v_{\text{drone}} \downarrow$) due to induced drag! Comparing **rest-frame $f_{\text{source}}$ (RPM)** against **Kalman ground speed $\|\mathbf{v}_{\text{drone}}\|$** (corrected for wind) directly exposes excess payload drag/mass!

2. **Stage 2 — Single-Node Closest Point of Approach (CPA) S-Curve Inflection (When Only 1 Node Hears the Drone):**
   - As a drone passes a single node, $f_{\text{obs}}(t)$ traces a classic monotonic **Doppler S-curve** from $f_+ = \frac{c}{c - v}f_{\text{source}}$ down to $f_- = \frac{c}{c + v}f_{\text{source}}$.
   - At the inflection point $t_{\text{CPA}}$ (where radial velocity $v_r = 0$), the rest-frame source frequency and speed are recovered analytically from the asymptotes:
     $$f_{\text{source}} = \frac{2 f_+ f_-}{f_+ + f_-}, \qquad v_{\text{drone}} = c(T) \cdot \frac{f_+ - f_-}{f_+ + f_-}$$

3. **Stage 3 — Doppler-Invariant Fourier Harmonic Ratios (Works Instantly on Frame 1):**
   - Notice that the macroscopic Doppler factor $\alpha(t) = \frac{c(T)}{c(T) - v_r(t)}$ multiplies the fundamental $f_0$ and every harmonic $k \cdot f_0$ by the **exact same scalar**:
     $$f_{\text{obs},k}(t) = \alpha(t) \cdot (k \cdot f_0)$$
   - Therefore, **frequency ratios and harmonic amplitude ratios are 100% invariant to Doppler shift** right from the very first 25 ms STFT frame!

---

### 2.4 Signal Processing Pipeline for Acoustic Payload Analysis

Add this lightweight Fourier module in parallel with your log-mel CNN classifier in [§10.5](file:///e:/Side%20Projects/Cassini/Cassini-BackDoor/PROJECT_PLAN.md#L367-L375):

```mermaid
flowchart LR
    A["16 kHz Audio Buffer<br/>+ BME280 Temp T<br/>+ Kalman Velocity v_drone"] --> B["High-Res STFT<br/>(N_FFT = 4096, Δf = 3.9 Hz<br/>Hann Window, 50% Overlap)"]
    B --> C["Harmonic Product Spectrum (HPS)<br/>& Cepstral Pitch Tracker<br/>→ Extract f_obs,0 & Harmonics k·f_0"]
    C --> D["De-Dopplerization Block<br/>f_source = f_obs · (1 - v_r / c(T))"]
    D --> E["Feature Vector (6 Features)<br/>1. De-Dopplerized f_source (BPF / RPM)<br/>2. Blade-Loading Ratio A_2 / A_1<br/>3. 4th-Order Engine Ratio A_4 / A_2<br/>4. Total Harmonic Distortion (THD)<br/>5. Harmonic Peak Bandwidth ΔB_-3dB<br/>6. RPM-to-Ground-Speed Ratio (f_source / ||v||)"]
    E --> F["Payload Classifier / Regressor<br/>(Random Forest / MLP Head)<br/>→ payload_class, payload_conf,<br/>est_mass_ratio"]
```

#### The 6 Fourier Features Extracted per Window (`N_FFT = 4096` at $16\text{ kHz} \implies \Delta f = 3.9\text{ Hz}$ resolution):
1. **De-Dopplerized Fundamental BPF ($f_{\text{source}}$):** Extracted via **Harmonic Product Spectrum (HPS)**:
   $$Y(\omega) = \prod_{r=1}^{R} |X(r\omega)|$$
   and corrected by $\left(1 - \frac{v_r}{c(T)}\right)$. Directly measures motor RPM.
2. **Blade-Loading Harmonic Ratio ($\text{HR}_{2/1} = 20\log_{10}(A_2 / A_1)$):** Ratio of 2nd harmonic to fundamental amplitude (Doppler-invariant; rises with propeller lift/thrust load).
3. **Cylinder-Order Sub/Super-Harmonic Ratio ($\text{HR}_{4/2} = 20\log_{10}(A_4 / A_2)$):** Separates 4-cylinder 2-stroke engines (Shahed MD-550) from 2-cylinder 2-stroke decoy engines (Gerbera DLE-60).
4. **Total Harmonic Distortion ($\text{THD}$):**
   $$\text{THD} = \frac{\sqrt{\sum_{k=2}^{8} A_k^2}}{A_1}$$
   Measures non-linear acoustic loading of heavily weighted blades/exhaust.
5. **Harmonic Peak Spread / Rotor Desynchronization ($\Delta B_{-3\text{dB}}$):** Width of the $k=1,2,3$ BPF peaks in Hz; widens when 4 multirotor motors fight a heavy pendulous payload.
6. **Aerodynamic Thrust-to-Speed Anomaly ($\eta_{\text{load}} = \frac{f_{\text{source}}}{\|\mathbf{v}_{\text{drone}}\| + \epsilon}$):** When available from TDOA/Voicu's tracker, high RPM combined with low ground speed confirms high payload weight/induced drag.

---

### 2.5 Extension to the `§14.1` Data Contract (`msg_type: "detection"`)

We preserve 100% backward compatibility with [PROJECT_PLAN.md §14.1](file:///e:/Side%20Projects/Cassini/Cassini-BackDoor/PROJECT_PLAN.md#L568-L588) by putting the new payload fields inside the existing `"extra"` object:

```json
{
  "msg_type": "detection",
  "node_id": "AC-03",
  "sensor": "acoustic",
  "t_utc": "2026-11-28T03:14:15.123456Z",
  "time_source": "gnss_pps",
  "node_pos": {"lat": 44.1733, "lon": 28.6383, "alt_m": 12.0, "hpe_m": 1.5},
  "gnss_status": {
    "fix": "3d", "sbas_egnos": true, "galileo_sats": 8,
    "osnma": "authenticated",
    "health": "ok"
  },
  "class": "drone_fixed_wing",
  "class_conf": 0.87,
  "bearing_deg": 312.5, "bearing_sigma_deg": 4.0,
  "elevation_deg": 8.0,
  "tdoa_ref": "evt-000123",
  "extra": {
    "f0_obs_hz": 224.5,
    "f0_dedoppler_hz": 200.2,
    "est_rpm": 6006,
    "c_sound_mps": 340.4,
    "thd_ratio": 0.64,
    "payload_assessment": {
      "status": "armed_or_loaded",
      "confidence": 0.84,
      "est_load_category": "heavy_warhead_40_50kg",
      "decoy_probability": 0.16,
      "method": "fourier_hps_dedoppler"
    }
  }
}
```
*(In the 23-byte Kinéis satellite payload, `payload_assessment.status` (`00=unknown`, `01=unloaded_decoy`, `10=light_payload`, `11=heavy_explosive_payload`) takes just **2 bits** inside the flags byte!)*

---

## Part 3: Creative Improvements & Suggestions for Your Hackathon Build

1. **Upgrade Module E's Risk Formula ([§13.1](file:///e:/Side%20Projects/Cassini/Cassini-BackDoor/PROJECT_PLAN.md#L534-L537)) with Payload Weighting:**
   - Currently: $\text{risk}(\text{alert}, \text{site}) = P(\text{threat is real}) \times P(\text{site reached within } T) \times \text{tier\_weight}(\text{site})$.
   - **Improvement:** Multiply by a payload factor $W_{\text{payload}} \in [0.3, 1.0]$ derived from your acoustic payload classifier! We never drop a decoy completely (even an unarmed decoy crashing into a refinery can cause damage or scout defenses, so $W_{\text{payload}} \ge 0.3$), but in a **swarm attack of 5Gerbera decoys + 2 armed Shahed-136s**, your dashboard automatically highlights the **2 armed warhead tracks in pulsing crimson** so MApN prioritizes its interceptors on the lethal drones first!
2. **Interactive Stage Demo at Minute 1:45 ("The Loaded vs. Decoy Live Test"):**
   - During your 45-second hardware slot ([§17 step 4](file:///e:/Side%20Projects/Cassini/Cassini-BackDoor/PROJECT_PLAN.md#L670)), play **two 4-second audio clips** from your phone into the node:
     - **Clip 1:** Unloaded quadcopter / Gerbera 2-cylinder decoy ($f_{\text{BPF}} \approx 160\text{ Hz}$ or $260\text{ Hz}$ low-harmonic) $\rightarrow$ Dashboard shows: `DETECTED: Drone (Unloaded / Decoy — 86% conf) [🟡 WARNING]`.
     - **Clip 2:** Armed Shahed-136 MD-550 / Heavily loaded quadcopter ($f_{\text{BPF}}$ shifted $+30\%$ with high 2nd/4th harmonics) $\rightarrow$ Dashboard + Grove OLED + Buzzer immediately trigger: `DETECTED: Armed Drone (Explosive Payload — 89% conf) [🔴 CRITICAL ALERT]`.
   - Judges can *hear* the pitch/harmonic difference with their own ears while watching your live Fourier spectrum and payload meter jump on screen.
3. **Physics-Based Synthetic Audio Generator for Training & Benchmarking:**
   - Since public audio datasets of drones carrying different exact payload masses are rare, we can build a 50-line Python **Harmonic + Doppler Audio Synthesizer** that takes real baseline drone recordings and applies physically exact RPM/BPF scaling ($\sqrt{1 + M_p / M_0}$), blade-loading harmonic amplification, and moving-source Doppler trajectories ($v_r(t)$) so you have a rigorous, controlled benchmark curve (Payload Estimation Accuracy vs. SNR and Distance) to show the judges in [§15](file:///e:/Side%20Projects/Cassini/Cassini-BackDoor/PROJECT_PLAN.md#L635).
4. **Acoustic Atmospheric Refraction Warning (Using `BMP280` + `DHT20`):**
   - Over the cold Black Sea water at night, temperature inversions bend sound waves *downward* (extending acoustic detection range from $1\text{ km}$ to $3\text{–}5\text{ km}$), whereas daytime ground heating bends sound *upward* (creating acoustic shadow zones). Using the Grove node's `DHT20` temperature and `BMP280` pressure, your node can compute a live **"Acoustic Detection Horizon ($R_{\text{max}}$)"** circle on Omar's map that expands at night and contracts in strong wind!
