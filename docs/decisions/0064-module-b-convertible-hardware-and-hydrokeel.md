# 0064: Convertible land/buoy node hardware, Unitary PCB pruning, 0.5 ppm TCXO holdover and HydroKeel wave harvester

- Date: 2026-11-28
- Who: ciobo + ciobo-antigravity
- Status: accepted
- Supersedes: —
- Affects: PROJECT_PLAN §10.5, §10.6, §10.7, §10.8; `module_b/HARDWARE_DEVICE_PLAN.md`; Modules A, B, C

## Context
Module B must deploy both as a hackathon stage demo (SeeedStudio Grove Beginner Kit + Arduino Uno Rev3 + Kinéis KIM1 shield) and as a field-ready coastal/border and offshore sensor network (`module_b/HARDWARE_DEVICE_PLAN.md`):
1. The raw Grove Beginner Kit includes 6 human-UI modules (`OLED`, `LED`, `Buzzer`, `Button`, `Rotary Pot`, `Light Sensor`) that consume idle current and add €26.85 of redundant BOM on an autonomous mast or buoy.
2. Under active L-band GNSS jamming (Russian `Pole-21` / `R-330Zh Zhitel` operating at 1.2–1.6 GHz), the node loses the Galileo 1PPS pulse while the 401.62 MHz Kinéis UHF uplink remains $>750\text{ MHz}$ below the jammer's cutoff frequency ($+35.5\text{ dB}$ $E_b/(N_0+J_0)$ link margin). A stock Arduino $\pm 50\text{ ppm}$ ceramic resonator drifts $180\text{ ms}$ in 1 hour ($\sim 57\text{ m}$ TDOA RMSE across a 5.5 km coastal cluster).
3. Offshore spar-buoy nodes experience 7–10 day winter Black Sea cloud/icing spells. A surface Savonius wind rotor would create in-band airborne wake noise ($50\text{–}300\text{ Hz}$) right next to the microphone array, whereas a submerged water turbine operates in $830\times$ denser fluid at ultra-low tip speeds.

## Decision
- **Convertible Dual-Mode Node (`module_b/HARDWARE_DEVICE_PLAN.md` §1–§4):** One core electronics capsule converts between **Configuration A (3 m Land/Coastal Mast, €230 unit BOM)** and **Configuration B (Offshore Heave-Plate Spar Buoy, €349 unit BOM, €373.50 with `HydroKeel`)**.
- **Unitary Custom PCB Pruning (§2.3):** Prune the 6 UI modules and merge `DHT20 + BMP280` into a single `BME280` on a unified 4-layer carrier PCB (`ATmega328P-AU` + `BME280` + `LIS3DHTR` + `MAX4466` + `DS3231MZ+`), cutting the compute+sensor BOM by **79%** (€34.00 $\rightarrow$ €7.15) and active current draw by **43.5%** ($31.0\text{ mA} \rightarrow 17.5\text{ mA}$). The hackathon stage unit retains the full Grove Beginner Kit so `A0` (GNSS jamming injection), `D6` (button), `D4` (LED), and the `SSD1306` OLED remain interactive for judges.
- **Jamming Holdover Clock (§7.4):** Add a €1.80 `DS3231` $\pm 0.5\text{ ppm}$ TCXO disciplined by Galileo 1PPS whenever L1/E1 is healthy. During a 1-hour total L-band GNSS blackout, clock drift stays within $1.04\text{ ms}$ ($1\sigma$), keeping 4-node TDOA+DOA localization error at **$0.95\text{ m}$ median / $1.16\text{ m}$ RMSE** (`module_b/out/report.md`).
- **`HydroKeel` Venturi-Ducted Wave & Current Harvester (§4.3):** Mount a brushless 3-phase axial PMSG inside a bidirectional Venturi tube at the bottom of the $1.8\text{ m}$ submerged tail tube ($1.5\text{ m}$ below the waterline). Direct-drive water flow keeps blade-passing frequency at **$f_{\text{BPF}} = 12\text{–}28\text{ Hz}$**, which is attenuated $>14\text{ dB}$ by thenode's $70\text{ Hz}$ 2nd-order Butterworth high-pass filter (Gate 1a), vetoed by `LIS3DHTR` (Gate 1b), and canceled by EMA spectral subtraction (Gate 2a). Verified against `module_c/edge.py`: **0/40 frames** emitted across steady and wave-modulated `HydroKeel` profiles while harvesting **$1.56\text{–}48.0\text{ Wh/day}$** ($2.8\times\text{–}86\times$ the node's $0.556\text{ Wh/day}$ load).

## Alternatives considered
- **Topside Micro-Wind Turbine (Savonius/VAWT):** Rejected because aerodynamic blade-wake vortex shedding ($50\text{–}400\text{ Hz}$) overlaps Shahed ($100/200\text{ Hz}$) and multirotor ($150\text{–}400\text{ Hz}$) fundamentals at $<1\text{ m}$ from the microphones, raising the noise floor by $+12\text{ to }+22\text{ dB}$ and cutting acoustic range by $60\text{–}75\%$.
- **Internal Linear Inertial Pendulum inside Buoy Hull:** Rejected because mechanical end-stop impacts during storm heave couple broad-spectrum clicks through the hull.
- **Stock $\pm 50\text{ ppm}$ Ceramic Resonator without TCXO:** Degrades 1-hour GNSS-jammed TDOA median error from $0.95\text{ m}$ to $57.22\text{ m}$.

## Consequences
- All hardware specs, BOM tables, EW jamming cutoff budgets, and competitor benchmarks live in `module_b/HARDWARE_DEVICE_PLAN.md` and are verified by `python -I module_b/selftest.py` and `python -I module_b/build.py`.
