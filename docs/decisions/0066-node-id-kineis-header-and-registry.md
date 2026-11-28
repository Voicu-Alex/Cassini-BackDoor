# 0066: Address 199 nodes via the 28-bit Kinéis hardware ID header + sector slot and read node metadata from the registry (open points 5 and 7)

- Date: 2026-11-28
- Who: ciobo + ciobo-antigravity
- Status: accepted
- Supersedes: —
- Affects: CONTRACTS (`23-byte frame`, `detection`, open points 5 and 7); `module_b/Cassini_Drone_Node/Cassini_Drone_Node.ino`; Modules A, B, C

## Context
- **Open Point 7 (`node_id` capacity):** Byte 0 of the 23-byte payload allocates 4 bits (`0..15`) to `node_id`, while Module A's red-team-verified placement plan (`module_a/out/nodes_plan.geojson`, decision 0053) contains **199 nodes** (`AC-01`..`AC-199`). Expanding `node_id` inside the 23-byte payload to 8 bits would steal 4 bits from other fields and break `module_c/frame.py`.
- **Open Point 5 (Node metadata not in the 23-byte frame):** `detection` requires `node_pos` (`lat, lon, alt_m, hpe_m`), `time_source`, and `gnss_status` (`fix, sbas_egnos, galileo_sats`), none of which fit inside the 184-bit acoustic payload.

## Decision
- **Settle Open Point 7 (Zero-bit-cost addressing of 199+ nodes):**
  1. **Keep the 4-bit `node_id` (`0..15`) in Byte 0 bits `7..4` untouched** as the **local cluster/sector slot** (`node_num % 16`, or `1..15` on a USB serial demo bus). This preserves 100% backward compatibility with `module_c/frame.py`.
  2. **Over Kinéis Satellite (Production):** Every Kinéis KIM1 `AT+TX` uplink automatically prepends a **32-bit Kinéis physical-layer frame header containing the unique 28-bit hardware `DEVICE_ID` (`AT+ID`)** outside the 23-byte user payload, and Verhaert Connect / AllThingsTalk delivers this `device_id` in the MQTT envelope metadata alongside `RAW_DATA`. The cloud unpacker resolves `device_id` (and cross-checks the 4-bit sector slot `node_id & 0x0F`) directly to `AC-01`..`AC-199` in the node registry.
  3. **Over USB Serial / Demo Replay:** When no MQTT envelope is present (`module_c/service.py --stdin`), the 4-bit `node_id` (`0..15`) maps directly to `AC-00`..`AC-15` (`f"AC-{n:02d}"`), or uses an optional sector prefix on the serial bridge.
  4. **`tdoa_ref` (Byte 22 bits `5..0`):** Maps integer `n` (`0..63`) to `f"evt-{n:06d}"` (`evt-000000`..`evt-000063`).
- **Settle Open Point 5 (Source of `node_pos`, `time_source`, and static `gnss_status` fields):**
  - Because our acoustic nodes are stationary (fixed 3 m coastal/land masts or moored spar buoys surveyed at installation with EGNOS to $\text{HPE} \approx 1.5\text{ m}$), their coordinates do not need to be re-transmitted on every 23-byte acoustic event.
  - The cloud unpacker looks up `node_pos` (`lat`, `lon`, `alt_m`, `hpe_m`) and nominal receiver capability (`fix: "3d"`, `sbas_egnos: true`, `galileo_sats: 8`, `has_doa: true`) from the **Static Node Registry** seeded from `module_a/out/nodes_plan.geojson` (and `module_c/nodes.json` for the Constanța demo cluster).
  - **Dynamic Override from Byte 0:** The per-frame `osnma_status` and `gnss_health` bits in Byte 0 dynamically override the registry's nominal timing/positioning health on every frame:
    - When `gnss_health == "ok"` and `osnma == "authenticated"`, `time_source = "gnss_pps"` and `hpe_m = 1.5`.
    - When `gnss_health` reports `suspected_jamming` or `suspected_spoofing` (e.g. triggered by OSNMA failure or `A0` jamming injection), the node runs on its PPS-disciplined `DS3231` $0.5\text{ ppm}$ TCXO holdover (`time_source = "free_running"`) while keeping its surveyed mast coordinates from the registry, and Module D inflates bearing/position measurement noise $R$ accordingly.

## Alternatives considered
- **Widen `node_id` in Byte 0 to 8 bits:** Rejected because it removes `osnma_status` and `gnss_health` from Byte 0 and breaks `module_c/frame.py`, even though the Kinéis hardware header already carries a 28-bit unique device ID for free.
- **Send GPS coordinates inside the 23-byte acoustic frame:** Would consume 6–8 bytes (26–35% of the frame) on every second of audio for a mast that never moves.

## Consequences
- All 199 nodes in `module_a/out/nodes_plan.geojson` can be addressed in production via `device_id -> AC-001..AC-199` while keeping the 23-byte payload and `module_c` unchanged.
