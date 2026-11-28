# Module B Outside-Judge Verification Report (written by `module_b/build.py`)

All numbers below are measured by running `python -I module_b/build.py` and `python -I module_b/selftest.py`.
Hardware architecture and BOM are specified in [`module_b/HARDWARE_DEVICE_PLAN.md`](../HARDWARE_DEVICE_PLAN.md).

## Summary against Plan §10.7 and §15 Pass Bars

| Outside Judge Check | Measured Result | Target (`PROJECT_PLAN.md §10.7 / §15`) | Status |
|---|---|---|---|
| **Judge 1: 23-Byte Payload Utilization & Fidelity** | **100.0%** (184/184 bits, 0 padding); $f_0$ RMSE **0.029 Hz** (max 0.05 Hz); Harmonics RMSE **0.1438 dB** (max 0.2499 dB); **100%** C++/Python bit parity & ABCL 23/23 byte coverage | 100% 23-byte utilization (`CRC_OK`); $<0.5$ Hz $f_0$ error; $<0.5$ dB harmonic error | **PASS** |
| **Judge 2: Edge Noise Gates 1–2 & `HydroKeel` Rejection** | Broadband wind: **0/40** frames; Mast shake ($0.48g$): **0/40**; Submerged `HydroKeel` ($22$ Hz & wave-modulated): **0/40**; Shahed-136 comb: **100.0%** (median HPS **89.3 dB**) | Suppress wind, mast shake & onboard harvester without false satellite TX; pass drone comb with $>15$ dB HPS gain | **PASS** |
| **Judge 3: Loudspeaker / Field TDOA Localization (300 m)** | Median error **0.23 m** (90th pct: **0.46 m**) with Galileo 1PPS + `DHT20`/`BME280` vs. **4.13 m** with uncalibrated cellular NTP | Median error **$< 30$ m** at 300 m range | **PASS** |
| **Judge 4: Galileo 1PPS vs. NTP & Jamming Holdover Sync** | Inter-node 1PPS sync jitter **$< 0.0001$ ms ($100$ ns)** vs. **$12.0$ ms** NTP. Across a 5.5 km coastal cluster: Nominal **0.73 m**; 1-hr L-Band Jamming with €1.80 `DS3231` $0.5$ ppm TCXO **0.95 m** (vs. **57.22 m** stock resonator and **32.92 m** without `DHT20`) | Two-node timestamp agreement **$< 1$ ms**; quantify `DHT20` & TCXO error budget | **PASS** |
| **Judge 5: Hardware Serial / Kinéis Stream to `module_c`** | Emits standard `AT+TX=<46_HEX>` lines (`out/serial_demo_stream.txt`) decoded with 0 errors by `module_c/service.py` (Shahed-136, Gerbera decoy, and `A0` GNSS jamming flag `suspected_jamming`) | Live 23-byte stream decoded by Module C | **PASS** |

![Module B Verification Charts](error_budget_and_tdoa.png)

## Coastal 5.5 km Cluster Error-Budget Breakdown (1,000 Monte Carlo Trials per Regime)

| Timing & Environmental Calibration Regime | Median Position Error (m) | RMSE (m) | 90th Percentile Error (m) |
|---|---|---|---|
| **1. Nominal (Galileo 1PPS $<100$ ns + `DHT20`/`BME280` $\pm 0.25^\circ$C)** | **0.73 m** | 0.89 m | 1.37 m |
| **2. 1-Hour Total L-Band GNSS Jamming (`DS3231` $0.5$ ppm TCXO Holdover)** | **0.95 m** | 1.16 m | 1.76 m |
| **3. Cellular NTP Sync ($15$ ms Jitter, No Galileo 1PPS)** | **4.82 m** | 6.07 m | 9.37 m |
| **4. Uncalibrated Temperature ($\Delta T = 15^\circ$C, No `DHT20`/`BME280`)** | **32.92 m** | 33.54 m | 45.48 m |
| **5. 1-Hour Total L-Band GNSS Jamming (Stock $\pm 50$ ppm Ceramic Resonator)** | **57.22 m** | 69.4 m | 107.18 m |

> **Scope of the TDOA Monte Carlo vs. Real-World Continuous-Wave Tracking (`WEAKNESSES W1, W3, W5` & Decision 0061):**
> - The table above isolates the **clock-synchronization ($\sigma_t$) and thermal speed-of-sound ($\Delta T$) error floor** on an **impulsive or phase-matched wavefront ($\sigma_{\text{ToA}} = 1$ ms) in still air** across a 4-node ($5.5$ km) cluster.
> - For a **continuous-wave drone hum without sharp onset landmarks (`W3`) in $8\text{–}15$ m/s coastal wind (`W5`)**, 3-node CPA/TDOA+DOA localization accuracy is **$15\text{–}45$ m**, while Module D's directions-only particle filter (`tracker/dtrack`, `--sensor module_c`, Decision 0061) achieves **$102\text{–}259$ m median track error** across multi-kilometer approaches.
> - **Alert Latency (`W1`):** On-node edge DSP + Kinéis RF burst air-time is **$1.8\text{–}3.2$ s** ($2.0\text{–}3.5$ s end-to-end over primary terrestrial LoRa/4G/serial or when a Kinéis LEO satellite is in pass view; **$5\text{–}15$ min orbital store-and-forward wait** between passes when terrestrial links are jammed).
