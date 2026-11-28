# 0031: Placeholders Module C uses until the open points of the frame and of `detection` are settled

- Date: 2026-11-28
- Who: flavius + flavius-claude
- Status: accepted
- Supersedes: —
- Affects: CONTRACTS (23-byte frame, `detection`, open points 3, 4, 5, 6, 7); Modules B, C and D

## Context
The service has to decode real frames and fill every field of `detection`, but CONTRACTS leaves open the byte and bit order, the 2-bit codes and four scales of the frame (open point 6, Ciobo), the absolute time (4), the node position and GNSS details (5), the id strings (7) and the angle convention (3). AGENTS.md forbids settling them alone.

## Decision
Every value below is a placeholder. The frame values sit in one object, `module_c/frame.py: SPEC`, so a change from Ciobo is one edit.
- Frame: uint16 fields big-endian; inside bytes 0, 17, 18-19, 20 and 22 the first-listed sub-field takes the high bits; 2-bit codes in the order of the shared enums (OsnmaStatus 0 authenticated, 1 not_available, 2 failed; GnssHealth 0 ok ... 3 suspected_spoofing; FrameMode 00 Snapshot, 01 Pass-By S-Curve, 10 Swarm Batch, which agrees with the one code the contract states).
- Scales: `harmonics_db` and `band_energy` byte = 2 x (level in dBFS + 120); -3 dB width in 1 Hz steps (0-15 Hz) of the strongest of H1..H4; crest factor in 1 dB steps; SPL = 30 + 6 x code dB; bearing sigma 1 degree per step; `imu_vibration` 0.01 g per step; SPL calibration: a full-scale sine is 120 dB SPL.
- Ids: node n -> `AC-nn`; tdoa_ref n -> `evt-nnnnnn`.
- Time (open point 4): proposal that `toa_ms_offset` = UTC milliseconds modulo 65,536 on the PPS-disciplined clock. The service takes the latest instant at or before the time the frame was received whose milliseconds modulo 65,536 match. Valid when the frame arrives within 65.5 s (serial bridge, LoRa); not after a Kinéis gap of minutes (WEAKNESSES W1).
- Node details (open point 5): read from `module_c/nodes.json`, demo positions around the Port of Constanța. A node without a microphone array has `has_doa: false`: its detections carry `null` bearing, bearing sigma and elevation, and gate 4b is skipped for it (written into CONTRACTS, since C produces `detection`).
- Angles (open point 3): true north, clockwise, from the node towards the source, only inside the TDOA solver.

## Alternatives considered
- Wait for the answers before writing the decoder: the integration at H8/H16 (plan §16) would have nothing to test against.
- Little-endian, LSB-first: no reason either way; Ciobo's firmware decides.

## Consequences
- If Ciobo's firmware differs, decoded values are wrong until `SPEC` is edited; `python -I module_c/selftest.py` and a known test frame show it at once.
- The time rule breaks for frames relayed after a satellite gap: the frame needs an absolute time or a larger counter (open point 4 stays open).
