# Dobrogea Shield — Active Architectural & Operational Weaknesses

> **Target Document:** [PROJECT_PLAN.md](./PROJECT_PLAN.md)
> **Status:** Active Backlog of Unresolved Weaknesses (remove each entry once mitigated in `PROJECT_PLAN.md`).

---

## 🤖 Agent Execution & Conflict-Free Resolution Protocol (READ FIRST)

Whenever an AI agent or team member is tasked with solving any weakness listed in this file, it **MUST** execute the following **6-step workflow** in exact order:

### Step 1 — Deep Root-Cause Analysis of the Weakness
- Read the target weakness entry below and inspect the corresponding sections of [`PROJECT_PLAN.md`](./PROJECT_PLAN.md).
- Quantify **where and why** the current design fails (physical equations, latency bounds, 23-byte payload limits, Signal-to-Noise Ratio thresholds, or geometric constraints). Do not jump to a fix before stating the failure boundary.

### Step 2 — Formulate $\ge 3$ Candidate Solutions
- Propose at least **three distinct technical solutions** ($S_1, S_2, S_3$) spanning hardware, edge DSP, satellite protocol, cloud ML, or tracker math.
- Explicitly list each candidate's pros, cons, and resource footprint (RAM/Flash on MCU, bits in the 23-byte Kinéis frame, compute latency, or hardware cost in €).

### Step 3 — Evaluate & Select the Winner Using the Performance Index ($J$)
- Score every candidate solution $S_i$ on a $0\text{–}10$ scale across five engineering criteria and compute the weighted **Performance Index $J(S_i) \in [0, 100]$**:
  $$J(S_i) = 10 \times \Big( 0.30 \cdot \text{Reliability\_Gain}_i + 0.20 \cdot \text{Latency\_Score}_i + 0.20 \cdot \text{Bandwidth\_Fit}_i + 0.20 \cdot \text{Hackathon\_Feasibility}_i + 0.10 \cdot \text{Cost\_Efficiency}_i \Big)$$
  where:
  - $\text{Reliability\_Gain} \in [0,10]$: Reduction in error, false alarms, or failure probability.
  - $\text{Latency\_Score} \in [0,10]$: Speed of warning ($10 = \text{sub-second/real-time}$, $0 = \text{>15 min delay}$).
  - $\text{Bandwidth\_Fit} \in [0,10]$: Compatibility with the strict 23-byte (184-bit) Kinéis frame and 2 KB MCU SRAM ($10 = 0\text{ extra bytes needed}$).
  - $\text{Hackathon\_Feasibility} \in [0,10]$: Ability to implement, test, and demo within the 48-hour hackathon using available hardware/datasets.
  - $\text{Cost\_Efficiency} \in [0,10]$: Preserves the `< €500` per-node target budget ($10 = €0\text{ added cost}$).
- Present the comparison table and select the highest-scoring solution:
  $$S^* = \arg\max_{S_i} J(S_i)$$

### Step 4 — Mitigate the Weakness in `PROJECT_PLAN.md`
- Edit [`PROJECT_PLAN.md`](./PROJECT_PLAN.md) directly to integrate $S^*$ into the relevant module sections (`§7`, `§8`, `§10–§16`, `§20–§21`).
- **Data contracts are not in the plan any more: they are defined only in [`docs/CONTRACTS.md`](./docs/CONTRACTS.md)** (`§14` and the byte layout in `§10.3` link to it). If $S^*$ adds or changes a message field, the 23-byte frame layout, a shared enum, a file column or a transport, edit `docs/CONTRACTS.md` in the same commit. Never write a contract back into `PROJECT_PLAN.md`.
- Record $S^*$, its $J$ scores and the rejected candidates as a decision file (`docs/decisions/NNNN-slug.md`, plus one line in [`docs/DECISIONS.md`](./docs/DECISIONS.md)). Step 5 deletes the weakness entry, so that file is where the reasoning survives. Rules: [`AGENTS.md`](./AGENTS.md).

### Step 5 — Remove the Resolved Weakness from `WEAKNESSES.md`
- Once $S^*$ is written into `PROJECT_PLAN.md`, **delete the resolved weakness section (`W#`) from this file** so `WEAKNESSES.md` only tracks open, unmitigated issues.

### Step 6 — Same-Branch (`main`) Merge-Conflict Mitigation Protocol (No Pull Requests)
Because all 4 team members and their agents commit and push directly to `origin/main` without Pull Requests, follow this atomic Git sequence to prevent and auto-resolve merge conflicts:
1. **Stage Only Your Target File(s):** Never run `git add .` or `git add -A` (which can pick up teammates' binary datasets or uncommitted experiments). Always stage explicit paths:
   ```bash
   git add WEAKNESSES.md PROJECT_PLAN.md
   # plus, when Step 4 touched them:
   git add docs/CONTRACTS.md docs/DECISIONS.md docs/decisions/<NNNN-slug>.md
   ```
2. **Keep Markdown Edits Section-Scoped:** When editing `PROJECT_PLAN.md`, modify only the specific `###` subsection block affected by the weakness so Git's 3-way line merge cleanly combines concurrent edits made to other sections.
3. **Commit Locally, Then Pull-Rebase with Autostash & Patience Diff Before Pushing:**
   ```bash
   git commit -m "fix(plan): mitigate W# <short description>"
   git fetch origin main
   git pull --rebase --autostash -X patience origin main
   git push origin main
   ```
4. **If a Line Conflict Occurs During Rebase on `PROJECT_PLAN.md` or `WEAKNESSES.md`:**
   - Open the conflicted block, **preserve both teammates' newly added sections/fixes** alongside your edit (never blindly overwrite with `--ours` or `--theirs` on shared markdown), remove conflict markers (`<<<<<<<`, `=======`, `>>>>>>>`), then run:
     ```bash
     git add WEAKNESSES.md PROJECT_PLAN.md
     git rebase --continue
     git push origin main
     ```

---

## ⚠️ Active Weaknesses Catalog

### W1 — Kinéis LEO Satellite Pass Latency vs. Real-Time Tactical Warning (`ETA < 10 min`)
- **Affected Modules:** `Module B (Ciobo)` · `Module C (Flavius)` · `Module E (Alerting)` ([`PROJECT_PLAN.md §1, §8, §10.3`](./PROJECT_PLAN.md))
- **Problem Statement:**
  The system promises early warning *"seconds to minutes earlier than today"* (`ETA < 10 min`). However, the Kinéis constellation consists of **25 LEO nanosatellites**, which do not provide continuous 100% real-time coverage over Dobrogea. Between satellite passes, there are coverage gaps of **5 to 15+ minutes**. At a Shahed-136 cruise speed of $185\text{ km/h}$ ($\approx 3.1\text{ km/min}$), a 10-minute wait for a satellite pass means the drone travels **$31\text{ km}$** before the 23-byte packet even reaches the cloud ML model—potentially striking a coastal or Danube target before the alert arrives.
- **Key Questions to Resolve:**
  - How should the node combine fast terrestrial/mesh comms (LoRa / 4G / local IP) for instant `< 2 s` tactical alerts with Kinéis 401 MHz UHF as the jam-resistant / off-grid survival layer or out-of-band GNSS-jamming beacon?

---

### W2 — TDOA Geometric Dilution of Precision (GDOP) & 3-Node Overlap vs. Node Spacing
- **Affected Modules:** `Module A (Omar — MCLP Placement)` · `Module B (Ciobo — TDOA Solver)` ([`PROJECT_PLAN.md §9.6, §10.6, §18.2`](./PROJECT_PLAN.md))
- **Problem Statement:**
  Hyperbolic TDOA localization ($c(T)\cdot(t_i - t_j) = \|\mathbf{x} - \mathbf{p}_i\| - \|\mathbf{x} - \mathbf{p}_j\|$) mathematically requires **at least 3 acoustic nodes to detect the exact same drone simultaneously**. If a single node's reliable acoustic detection radius is $R_{\text{max}} \approx 1.5\text{–}2.0\text{ km}$, guaranteeing 3-node overlap requires a dense triangular grid with inter-node spacing $d \le 1.5\text{ km}$. If nodes are placed $4\text{–}5\text{ km}$ apart along a perimeter to keep total network cost low, only **1 node** hears the drone at a time—causing 3-node TDOA to fail completely and leaving only single-node Direction of Arrival (DOA) bearings.
- **Key Questions to Resolve:**
  - How do we transition smoothly between **Single-Node Bearing + Doppler CPA Ranging** (when $N=1$ node hears the drone), **2-Node Bearing Triangulation** ($N=2$), and **Full 3-Node TDOA + DOA Fusion** ($N \ge 3$)?

---

### W3 — Continuous-Wave "Same-Event" Time Matching Across Nodes (`tdoa_ref`)
- **Affected Modules:** `Module B (Ciobo)` · `Module C (Flavius)` ([`PROJECT_PLAN.md §10.3, §10.6, §14.1`](./PROJECT_PLAN.md))
- **Problem Statement:**
  TDOA assumes two nodes $i$ and $j$ measure the arrival times $t_i, t_j$ of the **same acoustic wavefront** (`tdoa_ref`). That works easily for an impulsive sound (gunshot or clap). However, a cruising drone emits a **continuous, quasi-stationary periodic hum** ($f_0 \approx 200\text{ Hz}$, period $T_0 = 5\text{ ms}$) for 30–60 seconds with no sharp onset, and nodes do not stream raw waveforms to the cloud (only 23-byte feature summaries). Without raw waveform cross-correlation across nodes, how do we compute sub-second time-difference-of-arrival $(t_i - t_j)$ from 23-byte packets?
- **Key Questions to Resolve:**
  - Can we match continuous drone tracks across nodes using **RPM micro-modulation landmarks**, **Closest Point of Approach ($t_{\text{CPA}}$) peak-SPL/zero-Doppler timestamps**, or **DOA bearing intersection + EKF sequential updating** instead of raw wavefront TDOA?

---

### W4 — Distance vs. Payload Harmonic Attenuation Degeneracy (ISO 9613-1 Air Absorption)
- **Affected Modules:** `Module B (Ciobo)` · `Module C (Flavius — Payload ML Head 2)` ([`PROJECT_PLAN.md §10.4, §11.3`](./PROJECT_PLAN.md))
- **Problem Statement:**
  Flavius's payload classifier uses harmonic amplitude ratios ($A_2/A_1$, $A_4/A_2$, and Total Harmonic Distortion $\text{THD}$) across frequencies from $100\text{ Hz}$ up to $1,200+\text{ Hz}$ to distinguish an **armed drone (`armed_or_loaded`)** from an **unloaded drone or decoy (`unloaded_or_decoy`)**. Under ISO 9613-1 atmospheric acoustics, air absorbs higher frequencies ($800\text{–}2,000\text{ Hz}$) significantly faster per kilometer than low fundamentals ($100\text{–}200\text{ Hz}$). Without knowing the target's distance $d$ from the microphone first, a **distant armed drone at $d = 2\text{ km}$** loses its upper harmonics to air absorption and can look spectrally identical to a **close unarmed drone at $d = 300\text{ m}$**.
- **Key Questions to Resolve:**
  - How does Flavius's ML model estimate source distance $d$ (via multi-node geometry, CPA Doppler slope $v^2/d_{\text{CPA}}$, or SPL decay) to apply the exact ISO 9613-1 $\alpha_{\text{atm}}(f, T, H, P)\cdot d$ correction before scoring payload weight?

---

### W5 — Ambient Wind Vector Blindness ($\mathbf{v}_{\text{wind}}$) on TDOA & Payload RPM-to-Speed Ratios
- **Affected Modules:** `Module B (Ciobo)` · `Module C (Flavius)` · `Module D (Voicu)` ([`PROJECT_PLAN.md §10.6, §11.3`](./PROJECT_PLAN.md))
- **Problem Statement:**
  The Grove hardware node measures temperature ($T$), humidity ($H$), and barometric pressure ($P$), which determine the still-air speed of sound $c(T) = 331.3 + 0.606\cdot T$. However, it does **not** measure wind speed and direction $\mathbf{v}_{\text{wind}}$. In Dobrogea's coastal environment, winds of $8\text{–}15\text{ m/s}$ ($30\text{–}55\text{ km/h}$) are routine:
  1. Wind adds a directional velocity component $c_{\text{eff}}(\hat{\mathbf{u}}) = c(T) + \mathbf{v}_{\text{wind}}\cdot\hat{\mathbf{u}}$, introducing up to $\pm 3\text{–}4\%$ anisotropic speed-of-sound error.
  2. A lightly loaded drone flying into a $12\text{ m/s}$ headwind must run at high motor RPM (high airspeed) while making slow ground progress $\|\mathbf{v}_{\text{ground}}\|$—which can fool an uncalibrated RPM-to-ground-speed payload drag check.
- **Key Questions to Resolve:**
  - Can the cloud pipeline ingest real-time local wind vectors $\mathbf{v}_{\text{wind}}$ (e.g., from Copernicus ERA5 / Open-Meteo API at each node's coordinates) to correct both TDOA sound propagation and true airspeed $\mathbf{v}_{\text{air}} = \mathbf{v}_{\text{ground}} - \mathbf{v}_{\text{wind}}$?

---

### W6 — Single-Modality False-Confirmation Risk (Low-Flying Non-Drone Aircraft)
- **Affected Modules:** `Module C (Flavius)` · `Module D (Voicu)` · `Module E (Fusion)` ([`PROJECT_PLAN.md §6, §11, §13.1`](./PROJECT_PLAN.md))
- **Problem Statement:**
  Because ground optical/thermal cameras (`Mod C4`) are excluded and ground nodes are purely passive acoustic + environmental sensors (`Mod B` $\rightarrow$ `Mod C2/C3`), the `§13.1` confirmation rule relies on $\ge 2$ acoustic nodes confirming a track. If a loud low-flying piston aircraft (e.g., agricultural crop-duster, general-aviation Cessna/ultralight, or military helicopter operating without public ADS-B) flies past two neighboring acoustic nodes, both nodes will detect a real airborne moving piston-engine track and confirm a high-priority alert unless acoustic/kinematic signatures separate manned aircraft from Shahed/FPV drones reliably.
- **Key Questions to Resolve:**
  - What combination of **4-stroke vs. 2-stroke engine order analysis** ($f_{\text{rot}}/2$ half-order harmonics present only in 4-stroke manned aircraft engines!), **kinematic speed/altitude envelopes**, and **ADS-B / flight-corridor filtering** guarantees manned aircraft are not misclassified as attack drones?

---

### W7 — Geographic & Atmospheric Scalability Beyond Dobrogea (NATO Eastern Flank & Middle East / Iraq / Iran)
- **Affected Modules:** `Module A (Omar)` · `Module B (Ciobo)` · `Module C (Flavius)` ([`PROJECT_PLAN.md §2, §8, §9`](./PROJECT_PLAN.md))
- **Problem Statement:**
  Scaling *Dobrogea Shield* to other high-threat theaters exposes three regional constraints:
  1. **NATO Eastern Flank (Baltics, Poland, Finland, Carpathians):** Dense forest canopies and winter snow packs absorb mid/high-frequency acoustics ($5\text{–}15\text{ dB/100 m}$) and rugged terrain creates acoustic shadow zones, shrinking per-node radius $R_{\text{max}}$ from $2\text{ km}$ down to $0.5\text{–}1.0\text{ km}$.
  2. **Middle East (Iraq, Iran, Gulf):** Hot, arid desert air ($40\text{–}55^\circ\text{C}$, $10\text{–}20\%$ RH) increases ISO 9613-1 molecular absorption of $1\text{–}4\text{ kHz}$ frequencies by $3\times\text{–}5\times$, and daytime ground heating creates upward thermal refraction ($c_{\text{ground}} > c_{\text{air}}$) that bends sound waves over the heads of ground microphones beyond $500\text{ m}$.
  3. **EU Space Regional Boundary:** While Copernicus Sentinel-1/2, Galileo (PPS + OSNMA + HAS), and Kinéis LEO satellites provide **global coverage** (working in Iraq/Iran), **EGNOS (SBAS)** covers only Europe/North Africa and **CORINE Land Cover** is Europe-only.
- **Key Questions to Resolve:**
  - How should the architecture document its global plug-and-play fallbacks (**Galileo HAS 20 cm** replacing EGNOS outside Europe, **ESA WorldCover 10 m** replacing CORINE, and **weather-adaptive acoustic horizon $R_{\text{max}}(T, H, \text{DEM})$** in Module A's MCLP placement)?

---

### W8 — Multi-Source Overlapping Noise Saturation (Drone Flying Over Active Port / Highway)
- **Affected Modules:** `Module B (Ciobo — Edge FFT)` · `Module C (Flavius — Cloud ML)` ([`PROJECT_PLAN.md §10.4, §11.4`](./PROJECT_PLAN.md))
- **Problem Statement:**
  The 5-Gate Noise Filtering pipeline (`§10.4`) cancels *stationary* industrial hum (via EMA spectral subtraction) and vetoes *isolated* transient look-alikes (mopeds, wind gusts). However, if a drone flies directly over a busy port terminal or highway **at the exact same second** a loud truck or ship horn sounds (`SNR < 0 dB`), a simple global FFT peak picker (`argmax`) on the edge node may lock onto the louder truck/horn fundamental $f_{\text{noise}}$ instead of the drone's $f_0$, packing the wrong fundamental into Bytes `7–13` of the 23-byte Kinéis packet.
- **Key Questions to Resolve:**
  - How can Ciobo's edge DSP track **top-$K$ candidate harmonic combs** or restrict fundamental search to the **airborne elevation/azimuth beam** (beamformed DOA pre-filtering before FFT peak selection) so a louder ground noise source at elevation $\phi \approx 0^\circ$ doesn't mask a quieter drone at $\phi > 10^\circ$?
