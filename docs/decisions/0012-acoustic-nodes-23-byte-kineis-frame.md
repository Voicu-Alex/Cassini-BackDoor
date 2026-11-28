# 0012: Ground nodes are acoustic and environmental only; they send a 23-byte feature frame over Kinéis and classification runs in the cloud

- Date: 2026-11-28
- Who: ciobo
- Status: accepted
- Supersedes: 0005 in part (adds Kinéis to the backbone list)
- Affects: PROJECT_PLAN §2 (Q5, Q7), §7, §10; CONTRACTS (23-byte frame, `detection`); Modules B and C
- Source: PROJECT_PLAN.md at 0183c60

## Context
- In the first plan each node was a Raspberry Pi with a microphone array. It classified the sound itself and sent a detection message over Wi-Fi, 4G or LoRa (§10.4 and §10.5 at f5765a3).
- The hackathon hardware is a Grove Beginner Kit (Seeeduino Lotus or Arduino Uno Rev3, ATmega328P, 2 KB of SRAM) with a Kinéis KIM1 shield. The microcontroller cannot run a deep model, and KIM1 sends exactly 23 bytes (184 bits, 46 hex characters) per uplink frame (§10.3).

## Decision
- The node carries a microphone and environmental sensors only: DHT20 (temperature, humidity), BMP280 (pressure), LIS3DHTR (accelerometer).
- The node runs a fixed-point FFT or Goertzel extractor, packs the result into one 23-byte frame and sends it with `AT+TX`. The layout is in CONTRACTS.
- Kinéis satellites relay the frame to Verhaert Connect (AllThingsTalk MQTT). Classification runs in the cloud, in Module C.
- Kinéis joins Copernicus, Galileo and EGNOS on the backbone list.
- Ciobo owns the node, the edge filtering and the uplink. Flavius owns the cloud ML (Q7).
- Indoor demos use a USB serial or local JSON bridge in place of the satellite pass.

## Alternatives considered
- A classifier on the node: the microcontroller has no memory for it (§10.3).

## Consequences
- Only the 23-byte feature vector leaves the node, never raw audio. The plan uses this as its GDPR argument (§19).
- Kinéis passes leave gaps of 5 to 15+ minutes, which conflicts with alerts for an ETA under 10 minutes (WEAKNESSES W1, open).
- Without raw waveforms the cloud cannot cross-correlate two nodes, so the time difference of arrival has to come from the frame fields (W3, open).
- The 23-byte vector is allowed to cost less than 3 % of accuracy against full 16 kHz audio (target in §11.6).
