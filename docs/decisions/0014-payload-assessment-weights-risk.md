# 0014: Each detection carries a payload assessment, and the risk score is weighted by it

- Date: 2026-11-28
- Who: ciobo (commit author; the model belongs to Flavius's Module C3)
- Status: accepted
- Supersedes: —
- Affects: PROJECT_PLAN §2 (Q3), §11.3, §13.1, §14; CONTRACTS (`detection`, `track`); Modules C, D and E
- Source: PROJECT_PLAN.md at 0183c60

## Context
Attack drones fly alongside cheap decoys built to look and sound the same, and defenders waste interceptors on the decoys (§3.2).

## Decision
- Module C gets a second head that labels each detection `armed_or_loaded` or `unloaded_or_decoy`, with a confidence.
- The evidence is acoustic: the engine type (the four-cylinder engine of a Shahed-136 against the two-cylinder engine of a Gerbera decoy), the blade passing frequency after Doppler removal, and the harmonic ratios (§11.3).
- `detection` gains `extra.payload_assessment`. `track` gains `payload_status` and `payload_conf`.
- The risk score is multiplied by `W(payload)`: 1.0 for `armed_or_loaded`, 0.35 for `unloaded_or_decoy`.
- A decoy approaching a site raises a Warning. Only a confirmed armed or loaded track can raise an Alert.

## Alternatives considered
None recorded. The first plan had no payload term in the risk score.

## Consequences
- There is no recorded audio of loaded attack drones. Training relies on a physics-based synthesiser and on small-engine recordings, and the plan says to state this limit (§20).
- A distant armed drone can look like a close unarmed one once the air has absorbed its upper harmonics (WEAKNESSES W4, open). Wind distorts the check of engine speed against ground speed (W5, open).
- `W(payload)` for `unknown` is not defined (CONTRACTS, open point 11).
