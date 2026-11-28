# 0067: Settle toa_ms_offset epoch reconstruction and true-north clockwise array bearing conventions (open points 3 and 4)

- Date: 2026-11-28
- Who: ciobo + ciobo-antigravity
- Status: accepted
- Supersedes: —
- Affects: CONTRACTS (`23-byte frame`, `detection`, open points 3 and 4); WEAKNESSES W1; Modules B, C, D

## Context
- **Open Point 3 (`bearing_deg`, `doa_az_el` convention):** Module D (decision 0058) and Module C (decision 0031) both assumed compass angles clockwise from True North pointing from the node to the sound source, and elevation above the horizontal, waiting for Ciobo to confirm the physical microphone array convention.
- **Open Point 4 (`toa_ms_offset` $\rightarrow$ `detection.t_utc`):** Bytes 1–2 store a 16-bit millisecond counter (`toa_ms_offset`, wrapping every $65.536\text{ s}$). For TDOA across nodes, only sub-millisecond relative differences ($t_i - t_j$, typically $<15\text{ s}$ across a 5 km cluster) are needed, which never wrap within a single sound wave propagation. For absolute `detection.t_utc`, we must define the reference epoch across both terrestrial/demo links ($<65.5\text{ s}$ latency) and delayed Kinéis LEO satellite passes.

## Decision
- **Settle Open Point 3 (Physical Array Angle Conventions):**
  - Every Module B 4-microphone tetrahedron/cross array (`90 mm` baseline) is installed and surveyed with **Microphone 0 (`+Y` axis) aligned to True North ($0^\circ$)** (corrected for the local $+6.5^\circ$ East magnetic declination in Dobrogea at installation).
  - `doa_az_el` (Bytes 18–19) and `detection.bearing_deg` represent the **azimuth in degrees clockwise from True North ($0^\circ = \text{North}, 90^\circ = \text{East}, 180^\circ = \text{South}, 270^\circ = \text{West}$), pointing from the node toward the acoustic source**.
  - `elevation_deg` is **degrees above the local horizontal plane ($0^\circ = \text{horizon}, 90^\circ = \text{zenith}$)**.
  - When a single-microphone node (such as the baseline Grove Beginner Kit without the 4-mic I2S expansion) sends a frame, it writes the sentinel `(azimuth=511, elevation=127)`, which unpacks to `bearing_deg: null, elevation_deg: null, bearing_sigma_deg: null`.
- **Settle Open Point 4 (`toa_ms_offset` Reference Epoch & `t_utc` Reconstruction):**
  - On the node (`Cassini_Drone_Node.ino`), `toa_ms_offset` (Bytes 1–2, `uint16` big-endian) is defined as:
    $$\text{toa\_ms\_offset} = \text{uint16}\left(\text{UTC\_epoch\_ms} \bmod 65536\right)$$
    disciplined to $<100\text{ ns}$ by the rising edge of the Galileo 1PPS hardware interrupt (`D2`) (or by the `DS3231` $0.5\text{ ppm}$ TCXO holdover counter during L-band GNSS jamming).
  - **Absolute `t_utc` Reconstruction in the Cloud (`module_c/frame.py: resolve_t_utc`):**
    1. **Terrestrial / USB Serial / LoRa Demo (`latency < 65.5 s`):** Given reception timestamp $t_{\text{rx}}$, the cloud selects the latest 65.536-second epoch cycle $k = \lfloor t_{\text{rx,ms}} / 65536 \rfloor$ at or before $t_{\text{rx}}$ such that $t_{\text{utc,ms}} = 65536\,k + \text{toa\_ms\_offset} \le t_{\text{rx,ms}}$.
    2. **Kinéis Satellite Store-and-Forward Relay:** The Kinéis physical-layer transmission and Verhaert Connect MQTT message carry the satellite reception timestamp $t_{\text{sat\_rx}}$ (time of arrival at the LEO satellite during the pass, accurate to $<10\text{ ms}$, which resolves which 65.536-second cycle the `AT+TX` burst belonged to). When multiple events share the same 6-bit `tdoa_ref` (`evt-000000`..`evt-000063`) across nodes in a cluster, their inter-node time differences $\Delta t_{ij} = \text{signed\_mod}_{65536}(\text{toa}_i - \text{toa}_j)$ remain exact to $1\text{ ms}$ ($<0.34\text{ m}$ range equivalent) regardless of satellite delivery delay.

## Alternatives considered
- **Widen `toa_ms_offset` to 32 bits inside the 23-byte frame:** Would consume 2 extra bytes (16 bits), forcing removal of environmental or harmonic fields needed by Module C's payload head.
- **Mathematical counter-clockwise angles from East:** Rejected; all modules (A, B, C, D) now use compass bearings clockwise from True North.

## Consequences
- Confirms Module D's decision 0058 assumptions (`Status: accepted`), so zero angle conversion changes are needed in `module_c` or `tracker/dtrack`.
