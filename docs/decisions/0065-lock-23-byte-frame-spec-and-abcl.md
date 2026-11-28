# 0065: Lock the 23-byte Kinéis frame encoding to Module C's SPEC and update ABCL Converter.json (open points 6 and 8)

- Date: 2026-11-28
- Who: ciobo + ciobo-antigravity
- Status: accepted
- Supersedes: —
- Affects: CONTRACTS (23-byte frame, open points 6 and 8); `module_b/Cassini_Drone_Node/Cassini_Drone_Node.ino`; `module_b/ABCL Converter.json`; Modules B and C

## Context
`docs/CONTRACTS.md` Open Point 6 left the exact bit/byte endianness, 2-bit enum codes, quantization offsets/steps, and `f0` harmonic rule of the 23-byte (184-bit) Kinéis frame waiting for Ciobo, and Open Point 8 asked whether the 19 physical measurements unpacked from the frame are the exact interface between Module B and Module C. Meanwhile, Flavius implemented `module_c/frame.py: SPEC` (decisions 0031, 0034, 0035) and trained both acoustic ML heads (`head1.joblib`, `head2.joblib`) on that exact encoding. In addition, the starter `ABCL Converter.json` only decoded the legacy 20-byte hackathon template (`temperature`, `pressure`, `sound`, `gnss_jamming`), leaving Bytes 18–22 undecoded on Verhaert Connect.

## Decision
- **Settle Open Point 6 by locking `module_c/frame.py: SPEC` as the official wire specification** in both `module_b/Cassini_Drone_Node/Cassini_Drone_Node.ino` and `docs/CONTRACTS.md`:
  - **Endianness & Bit Order:** All `uint16` fields (`toa_ms_offset` Bytes 1–2, `pressure_mbar` Bytes 5–6, `f0_tenths_hz` Bytes 7–8, `doa_az_el` Bytes 18–19) are **big-endian** (`msb_first = True`). Inside packed bit-field bytes (Bytes `0`, `17`, `18–19`, `20`, `22`), the first-listed field occupies the **most-significant bits (MSB-first)**.
  - **2-Bit Enum Codes:**
    - `osnma_status` (Byte 0 bits `3..2`): `0 = authenticated`, `1 = not_available`, `2 = failed`, `3 = reserved (maps to failed)`.
    - `gnss_health` (Byte 0 bits `1..0`): `0 = ok`, `1 = degraded`, `2 = suspected_jamming`, `3 = suspected_spoofing`.
    - `FrameMode` (Byte 22 bits `7..6`): `0 = Snapshot`, `1 = Pass-By S-Curve`, `2 = Swarm Batch`, `3 = reserved`.
  - **Scales, Units & Reference Levels:**
    - `temp_half_deg` (Byte 3, `uint8`): $\text{round}((T_{\text{C}} + 40.0) \times 2)$, range $-40.0\text{ to }+87.5^\circ\text{C}$ ($0.5^\circ\text{C}$ steps).
    - `humidity_pct` (Byte 4, `uint8`): $\text{round}(\text{RH}_{\%})$, range $0\text{–}100\%$.
    - `pressure_mbar` (Bytes 5–6, `uint16` BE): $\text{round}(P_{\text{hPa}})$, range $0\text{–}2000\text{ mbar}$.
    - `f0_tenths_hz` (Bytes 7–8, `uint16` BE): $\text{round}(f_0 \times 10)$, in $0.1\text{ Hz}$ steps, where **$f_0$ is the lowest fundamental of the harmonic comb** (after HPS peak selection, sub-octave check at $f/2$ and $3f/2$, decision 0035) so $H_1..H_4$ represent consistent shaft/blade orders.
    - `doppler_slope` (Byte 9, `int8` two's complement): $\text{round}(\frac{\mathrm{d}f_0}{\mathrm{d}t} / 0.5)$, in $0.5\text{ Hz/s}$ steps ($-64.0\text{ to }+63.5\text{ Hz/s}$).
    - `harmonics_db[4]` (Bytes 10–13, $4 \times \text{uint8}$) and `band_energy[3]` (Bytes 14–16, $3 \times \text{uint8}$): $\text{round}((\text{level}_{\text{dBFS}} + 120.0) / 0.5)$, in $0.5\text{ dB}$ steps relative to a $-120.0\text{ dBFS}$ floor ($0\text{ dBFS} = 120\text{ dB SPL}$ reference).
    - `bw_and_crest` (Byte 17): high 4 bits = $-3\text{ dB}$ peak width of the strongest harmonic in $1\text{ Hz}$ steps ($0\text{–}15\text{ Hz}$); low 4 bits = crest factor in $1\text{ dB}$ steps ($0\text{–}15\text{ dB}$).
    - `doa_az_el` (Bytes 18–19, `uint16` BE): high 9 bits = `azimuth_deg` in $1^\circ$ steps ($0\text{–}359^\circ$; **`511` (`0x1FF`) sentinel = node has no microphone array / no DOA**); low 7 bits = `elevation_deg` in $1^\circ$ steps ($0\text{–}90^\circ$; **`127` (`0x7F`) sentinel = no DOA**).
    - `spl_and_sigma` (Byte 20): high 4 bits = peak SPL code where $\text{SPL}_{\text{dBA}} = 30.0 + 6.0 \times \text{code}$ ($30\text{–}120\text{ dBA}$ in $6\text{ dB}$ steps); low 4 bits = `bearing_sigma_deg` in $1^\circ$ steps ($0\text{–}15^\circ$).
    - `imu_vibration` (Byte 21, `uint8`): peak/RMS `LIS3DHTR` mast dynamic acceleration in $0.01\,g$ steps ($0.00\text{–}2.55\,g$).
    - `mode_and_ref` (Byte 22): high 2 bits = `FrameMode`; low 6 bits = `tdoa_ref` ($0\text{–}63$, formatted as `evt-000000`..`evt-000063`).
- **Settle Open Point 8:** The 19 physical measurements unpacked from the 23-byte frame (`f0`, `df0/dt`, `H1..H4`, 3 band energies, `-3 dB` width, crest factor, azimuth, elevation, SPL, bearing sigma, IMU vibration, `T`, `RH`, `P`) are the complete Hop 3 feature contract; Module C derives its 16 scale-invariant ML features internally from them (decision 0034).
- **Deliver updated `module_b/ABCL Converter.json`:** Maps all 184 bits (`byte 0` to `byte 22`) for the Verhaert Connect / AllThingsTalk MQTT decoder, verified by `python -I module_b/selftest.py`.

## Alternatives considered
- **Inventing a different firmware byte layout or scale:** Would break compatibility with `module_c/models/head1.joblib` and `head2.joblib` and require retraining Module C with zero technical benefit.

## Consequences
- `Cassini_Drone_Node.ino`, `ABCL Converter.json`, and `module_c/frame.py` share 100% bit-level parity across all 184 bits (verified on 200 randomized test frames with 0 discrepancies in `module_b/selftest.py`).
