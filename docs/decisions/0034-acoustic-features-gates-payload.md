# 0034: Module C features, cloud gates 3-4 and payload output as built

- Date: 2026-11-28
- Who: flavius + flavius-claude
- Status: accepted, est_rpm rule superseded by 0035
- Supersedes: —
- Affects: PROJECT_PLAN §10.4, §11.3, §11.4; CONTRACTS (`detection.extra`, new enum LoadCategory, open point 8); WEAKNESSES W4; Modules C, D and E

## Context
Plan §11.3 describes a "19-dimensional" vector and three ways to remove Doppler; §10.4 gives gates 3-4; CONTRACTS does not list the `est_load_category` values, nor what `payload_assessment` holds for a non-drone.

## Decision
- Unpacked from each frame (proposal for open point 8): f0, df0/dt, H1..H4, 3 band energies, -3 dB width, crest factor, azimuth, elevation, SPL, bearing sigma, vibration, T, humidity, P = 19 measurements.
- The heads read 16 derived features that depend neither on loudness nor on geometry: f0 observed, f0 at the source, f0 at the source scaled by sqrt(rho/rho0), df0/dt and df0/dt / f0, H2-H1, H3-H1, H4-H1, H4-H2, log THD, harmonic slope, two band-energy differences, tonality, -3 dB width, crest factor. Levels and angles are left out because the public recordings have none and a model would learn the dataset instead of the engine.
- Doppler: harmonic ratios are invariant; once a pass is past its closest approach, a straight-flight Doppler curve is fitted to the event's f0 track (three starts, accepted when the residual and the standard error of the source frequency are under 1 % and 4 s of frames follow the closest approach); velocity feedback from D gives f_src = f_obs (1 - v_r/c). Octave jumps of the HPS are undone against the event's median before fitting.
- Gate 3a: change of df0/dt above 15 Hz/s^2 (std over the last 8 frames) -> `vehicle_road` (plan value). Gate 3b: >= 5 s steady (|median df0/dt| < 0.1 Hz/s, f0 within 0.5 %, bearing sweep < 0.2 deg/s) -> `vehicle_road`, applied to fixed-wing only, because a hovering multirotor near a site must not be vetoed. Gate 4b: every frame of the event (>= 3) below 5 degrees -> `vehicle_road`, only for nodes with direction finding; the OSM road and waterway mask needs Module A's map and is not built. Gate 4a (ISO 9613-1 on H2..H4) only when the distance is known.
- Head 2 runs only for drone classes; below 0.60 confidence it says `unknown`. For non-drones: status `unknown`, confidence 0, decoy_probability 0.5, est_load_category `unknown`.
- `est_load_category` values: `heavy_warhead_40_50kg` (fixed-wing armed), `none_decoy` (fixed-wing decoy), `light_payload_0_3_3kg` (multirotor loaded), `none` (multirotor empty), `unknown`.
- `est_rpm`: a multirotor's f0 is the blade rate of 2-blade props (rpm = 30 f0); a fixed-wing f0 under 160 Hz is the shaft rate (rpm = 60 f0), above it the blade rate.

## Alternatives considered
- Feed SPL and angles to the heads: leaks the data source (above).
- Gate 3b for every drone: vetoes hovering multirotors.
- S-curve from the steepest slope: wrong by 10 % on the demo pass (noisy slopes); replaced by the fit.

## Consequences
- With the true distance, gate 4a would raise fixed-wing payload accuracy from 0.931 to 0.962 at 800-3,000 m (synthetic test): the cost of WEAKNESSES W4 is measured, not solved.
- The est_load_category bands and the 160 Hz rule are assumptions from the plan's engine figures.
