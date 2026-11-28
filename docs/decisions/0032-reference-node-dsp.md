# 0032: Module C trains on frames from a Python reference of the node DSP, with gates 1-2 calibrated on training recordings

- Date: 2026-11-28
- Who: flavius + flavius-claude
- Status: accepted, extended by 0035
- Supersedes: —
- Affects: PROJECT_PLAN §10.4, §11.4; Modules B and C

## Context
- The heads must learn from exactly what nodes send (plan §11.4), but the firmware `Cassini_Drone_Node.ino` is not in the repo.
- Plan §10.4 gives gate 2b as spectral flatness above 0.40 -> drop, for a plain spectrum where noise reads 0.5-1.0.

## Decision
- `module_c/edge.py` implements the node as plan §10.4 describes it: 70 Hz Butterworth high-pass, accelerometer veto, EMA background (tau 60 s), spectral flatness, harmonic product spectrum, then the frame fields. All training and test frames come from it.
- Gates 2b and 2c read a spectrum from which the EMA background is subtracted and which is then whitened by its median across frequency (41 Hz). Without the whitening, the tilt of wind noise passes the flatness test.
- On that spectrum pure noise reads 0.83-0.87, so 0.40 would make the node deaf below about +3 dB SNR, and it let through 0 of 200 one-second windows of real drone recordings. The threshold is set by a rule fixed before looking at test data: the largest value that lets at most 3 % of pure-background training windows through. That is 0.78 (3.0 % of background, 24 % of the drone windows of the training clips).
- Gate 2c needs an HPS peak 30 dB over its median (noise tops out near 27 dB) and at least 2 of H1..H4 at 6 dB over the local floor, so a lone whistle does not pass.

## Alternatives considered
- Flatness 0.40 on this spectrum: deaf to real drones (above).
- No whitening: wind passes gate 2b.
- Thresholds tuned on the test recordings: rejected, it would leak the test set.

## Consequences
- These are Module C's assumptions about Module B. If the firmware computes the features differently, the heads must be retrained on its frames (`python -I module_c/build.py`).
- Even at 0.78 the node sends only 24 % of the 1-s windows of the real drone clips: most of those drones are faint. Real-drone recall in the report is counted on frames the node sent.
- Finding for Ciobo: the flatness threshold, not the HPS, sets the node's sensitivity.
