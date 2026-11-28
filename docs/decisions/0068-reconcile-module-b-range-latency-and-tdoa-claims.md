# 0068: Reconcile Module B hardware plan specs with Module A/C/D measurements and WEAKNESSES W1/W3/W5

- Date: 2026-11-28
- Who: ciobo + ciobo-antigravity
- Status: accepted
- Supersedes: —
- Affects: `module_b/HARDWARE_DEVICE_PLAN.md` (§2.3, §6.2, §7.2, §8.1–§8.4); `module_b/build.py`; `module_b/out/report.md`; PROJECT_PLAN §10.6

## Context
A cross-repo consistency audit compared `module_b/HARDWARE_DEVICE_PLAN.md` (drafted before Module A's decisions 0052–0053, Module C's decision 0065, and Module D's decision 0061 landed) against the rest of the repository and flagged four discrepancies:
1. **Hearing range:** `HARDWARE_DEVICE_PLAN.md` §8.2 & §8.4 stated a theoretical quiet-air ($30\text{ dBA}$) limit of $6.5\text{ km}$ ($4.2\text{ km}$ prototype), whereas Module A and Module C measured $P_{\text{frame}} \ge 50\%$ at **$2,320\text{ m}$ horizontal ($2,375\text{ m}$ slant)** on a normal $35\text{–}55\text{ dB}$ coast, **$1,125\text{ m}$** on a $+10\text{ dB}$ rough coast (or at $P \ge 80\%$), and tail detections out to $4.75\text{–}5.5\text{ km}$ (decisions 0052, 0061).
2. **Node and Tier-1 site count:** `HARDWARE_DEVICE_PLAN.md` §6.2 quoted an early `"35-node network protecting 38 Tier-1 targets"`, whereas `module_a/out/sites.geojson` now has **47 Tier-1 sites** (229 total) and `module_a/out/nodes_plan.geojson` has **199 land nodes** in three layers (`21 detect + 144 confirm + 34 locate`, decision 0053).
3. **Alert latency vs. `WEAKNESSES W1`:** `HARDWARE_DEVICE_PLAN.md` §8.4 listed `"Max alert latency: 1.8–3.2 s (Edge FFT + Kinéis TX)"` without separating on-node/terrestrial latency from the **$5\text{–}15\text{ min}$ Kinéis LEO orbital pass wait** (`WEAKNESSES W1`).
4. **TDOA sub-meter floor, autonomy wording, and §8.1 byte indices:** The $0.73\text{–}0.95\text{ m}$ Monte Carlo TDOA numbers in `module_b/build.py` needed explicit framing as the **clock-and-thermal floor on an impulsive/matched wavefront ($\sigma_{\text{ToA}} = 1\text{ ms}$) in still air** versus continuous-wave drone hum in wind ($15\text{–}45\text{ m}$, `WEAKNESSES W3 & W5`) and directions-only tracking ($102\text{–}259\text{ m}$, decision 0061); `"infinite 365-day autonomy"` needed engineering phrasing; and Table §8.1 needed the locked `docs/CONTRACTS.md` byte indices from decision 0065.

## Decision
- **Hearing range (§2.3, §8.2, §8.4):** Replace $6.5\text{ km} / 4.2\text{ km}$ in `module_b/HARDWARE_DEVICE_PLAN.md` with the empirical `module_c` / `module_a` curve (decisions 0052, 0061):
  - **Shahed-136:** $1,125\text{ m}$ ($P \ge 80\%$), **$2,320\text{ m}$ horizontal / $2,375\text{ m}$ slant** ($P \ge 50\%$, `acoustic_horizon_m = 2320.0`), $1,125\text{ m}$ on $+10\text{ dB}$ loud coast, $4.75\text{–}5.5\text{ km}$ max tail ($P = 14\text{–}26\%$).
  - **Gerbera decoy:** $125\text{ m}$ ($P \ge 80\%$), $625\text{ m}$ slant / $380\text{ m}$ horizontal ($P \ge 50\%$).
  - **Loaded multirotor:** $220\text{–}330\text{ m}$ ($P = 25\text{–}43\%$, cutoff $750\text{ m}$).
- **Network size and CAPEX (§6.2, §8.4):** Cite Module A's exact **199-node land plan (`nodes_plan.geojson`) protecting 47 Tier-1 sites** (21-node Layer 1 pilot = **€4,014**; full 199-node land network = **€38,039** at €191.15/node or **€32,636** at 100+ OEM volume; plus optional 15-buoy `HydroKeel` offshore picket = **€3,685**).
- **Alert latency regimes (§8.2, §8.4, `PROJECT_PLAN.md §10.6`, `module_b/out/report.md`):** Explicitly separate:
  1. **On-node edge DSP + RF burst air-time:** **$1.8\text{–}3.2\text{ s}$** ($2.0\text{–}3.5\text{ s}$ end-to-end over primary terrestrial LoRa/4G/serial or when a Kinéis LEO satellite is overhead in active pass view).
  2. **Jammed / Off-Grid Kinéis Store-and-Forward Pass Wait (`WEAKNESSES W1`):** **$5\text{–}15\text{ min}$** between LEO passes when terrestrial links are blacked out by EW jamming.
- **TDOA error bounds, autonomy phrasing, and §8.1 byte slots:**
  - Frame $0.73\text{ m}$ (nominal) and $0.95\text{ m}$ (1-hr TCXO holdover) as the **impulsive/matched-wavefront clock-and-thermal TDOA floor**, alongside **$15\text{–}45\text{ m}$** for continuous-wave TDOA in $8\text{–}15\text{ m/s}$ coastal wind (`W3/W5`) and **$102\text{–}259\text{ m}$** for Module D's directions-only particle filter (decision 0061).
  - Replace `"infinite 365-day autonomy"` with **"net-positive year-round energy balance ($>12\text{-month}$ continuous autonomy between annual biofouling maintenance)"**.
  - Update Table §8.1 and §8.4 byte indices in `HARDWARE_DEVICE_PLAN.md` to match `docs/CONTRACTS.md` and decision 0065 (`Bytes 7–8 f0`, `Byte 9 doppler_slope`, `Bytes 10–16 harmonics & bands`, `Byte 22 mode_and_ref`).

## Alternatives considered
- Leave `HARDWARE_DEVICE_PLAN.md` as an early historical design doc: rejected because teammates and judges read it alongside `PROJECT_PLAN.md` and `module_a/out/nodes_report.md`, and conflicting numbers undermine credibility.

## Consequences
- `module_b/HARDWARE_DEVICE_PLAN.md`, `module_b/out/report.md`, `PROJECT_PLAN.md §10`, `docs/CONTRACTS.md`, `module_a`, `module_c`, and `tracker` now report identical hearing ranges, node counts, byte indices, latency regimes, and localization error bounds.
