# Module C2/C3: acoustic ML after the satellite (Flavius)

Turns the 23-byte frames that Ciobo's nodes send over Kinéis (hop 3) into `detection` messages for Voicu's tracker (hop 4), exactly as defined in `docs/CONTRACTS.md`. Head 1 says what made the sound (`DroneClass`); head 2 says whether a drone is armed or loaded, or a decoy or empty (`PayloadStatus`). C1, the space layer, is in `Machine Learning/`.

## Run
```
python3 -m venv module_c/.venv
module_c/.venv/bin/python -m pip install -r module_c/requirements.txt      # Windows: module_c\.venv\Scripts\python
module_c/.venv/bin/python -I module_c/selftest.py                          # from the repo root
module_c/.venv/bin/python -I module_c/demo.py                              # the demo replay (plan §17 step 5)
module_c/.venv/bin/python -I module_c/service.py --replay module_c/demo/frames_shahed.jsonl
cat /dev/cu.usbmodemXXXX | module_c/.venv/bin/python -I module_c/service.py --stdin    # a node on USB serial
```
The service reads JSON lines `{"hex": "<46 hex>", "received_utc": "..."}` or any line with `AT+TX=<46 hex>`, writes one `detection` per line to stdout (and `--out`), and a readable summary to stderr. `--feedback tracks.jsonl` applies Module D's velocity feedback (hop 5).

To retrain (about a minute and a half on a laptop, no GPU), download the recordings into `raw/` (git-ignored), each in its own folder:
- ESC-50: `https://github.com/karolpiczak/ESC-50/archive/refs/heads/master.zip`, unzipped into `raw/esc50/`
- Svanström et al., audio only: the 90 files of `Data/Audio` from `https://github.com/DroneDetectionThesis/Drone-detection-dataset` into `raw/svanstrom/`

then `python -I module_c/build.py`. It writes `models/` and `out/eval/` (report, metrics, charts).

## How it works
```
audio -> node DSP (edge.py: 70 Hz HPF, vibration veto, EMA background, flatness, harmonic product spectrum)
      -> 23-byte frame (frame.py) -> decode -> event state per node and tdoa_ref (features.py)
      -> 16 features -> head 1 -> gates 3-4 (gates.py) -> head 2 for drones -> detection (service.py)
```
- **Training data** (decision 0033): ESC-50 and the Svanström outdoor recordings (drone, helicopter, background), plus a physics synthesiser (`synth.py`) for what no public recording has: Shahed-class 4-cylinder and Gerbera-class 2-cylinder engines overhead, loaded and empty multirotors. Passes are rendered with real pass-by Doppler, 1/r spreading and ISO 9613-1 absorption over a coastal background.
- **The node in Python** (decision 0032): `edge.py` produces the frames the heads learn from, so training matches what a node sends. Ciobo's firmware has the last word; if it differs, retrain on its frames.
- **Features** (decision 0034): harmonic ratios, THD, harmonic slope, band shape, tonality, peak width, crest factor, f0 and its slope. No loudness and no angles: the public recordings have none, and a model allowed to see them learns the dataset, not the engine.
- **Doppler**: ratios between harmonics don't move; after the closest approach a straight-flight pass-by curve is fitted to the f0 track (on the demo Shahed pass: 193.8 Hz and 47.7 m/s against 193.3 Hz and 47 m/s true); velocity feedback from the tracker works from the first frame.
- **Gates 3-4**: RPM jitter (mopeds, chainsaws), stationary engines (fixed-wing only: a multirotor may hover), elevation under 5° (nodes with a microphone array), ISO compensation when the distance is known.

## Results (`out/eval/report.md`, measured by `build.py`)
| Check | Result | Target (plan §15) |
|---|---|---|
| Drone recall, real recordings never seen in training | 0.53 (18 of 34 frames) | ≥ 0.90: missed |
| Drone recall, synthetic test passes | 0.949 | ≥ 0.90 |
| False drone frames, real non-drone audio (ESC-50, 2.8 h, 5-fold) | 32.8 per hour; 7.2 if 2 frames of a clip must agree, 2.5 if 3 | < 1 per node per day: missed |
| Armed or loaded vs decoy or empty, synthetic only | 0.942 (AUC 0.99); fixed-wing 0.960, multirotor 0.905 | ≥ 0.85 |
| 23-byte frame vs full 1-s audio (head 1 macro-F1) | real 0.592 vs 0.589; synthetic 0.951 vs 0.990 | < 3 % drop: met on real, missed on synthetic |
| Detection, Shahed-class pass (synthetic, end to end) | 100 % of 1-s windows at ~170 m, 94 % at ~550 m, 84 % at ~1.7 km | — |

What these numbers do not say: fixed-wing drones and payloads exist only in synthetic data, so head 2 is tested against the physics that generated it, not against a real Shahed or Gerbera. Real drone recordings are 30 clips, mostly faint: the node reference sends only a quarter of their 1-s windows. The false-alarm rate comes from ESC-50, a library of loud sound events, so it is pessimistic for a quiet coast, and single frames will never meet the per-day target: Module E's rule of two confirming nodes has to.

## Placeholders (decision 0031)
What the contract leaves open is assumed in one place each, so it can be changed without touching the rest:
- frame byte and bit order, 2-bit codes, scales: `frame.py: SPEC` (open point 6, Ciobo);
- node position, time source, GNSS details, direction finding: `nodes.json`, demo positions at the Port of Constanța (open point 5);
- absolute time from `toa_ms_offset`: UTC milliseconds modulo 65,536, valid for deliveries under 65.5 s (open point 4);
- id strings `AC-nn`, `evt-nnnnnn` (open point 7).

## Files
| File | What |
|---|---|
| `frame.py` | 23-byte codec, placeholders in `SPEC` |
| `edge.py` | Reference node DSP (gates 1-2 and the frame fields) |
| `synth.py`, `physics.py` | Synthesiser; speed of sound, air density, ISO 9613-1, Doppler |
| `datasets.py` | ESC-50 and Svanström loaders, label mapping, splits |
| `features.py`, `gates.py` | Event state, pass-by fit, 16 features; gates 3-4 |
| `build.py` | Training and evaluation -> `models/`, `out/eval/` |
| `service.py`, `nodes.json` | Live inference, node registry |
| `demo.py`, `demo/` | Demo frames and replay -> `out/detections_demo.jsonl`, `out/demo_summary.md` |
| `tdoa.py` | Multi-node TDOA solver (not wired: CONTRACTS open point 2) |
| `selftest.py` | Checks of every piece |

Data: ESC-50 © K. J. Piczak, CC BY-NC 3.0 (non-commercial; a product needs other recordings); drone-detection audio © Svanström et al., CC0. The Al-Emadi dataset is not used: its licence forbids security and defence-related use.
