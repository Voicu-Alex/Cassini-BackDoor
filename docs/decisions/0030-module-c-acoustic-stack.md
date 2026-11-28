# 0030: Module C2/C3 lives in module_c/, uses gradient-boosted trees and writes JSON lines

- Date: 2026-11-28
- Who: flavius + flavius-claude
- Status: accepted
- Supersedes: —
- Affects: PROJECT_PLAN §11.4, §11.7; CONTRACTS (modules table, entry points, hop 4); Modules C, D and E

## Context
- C2/C3 was planned with no code. Module A sits in `module_a/` with its own venv (0025); C1 in `Machine Learning/` has a heavy environment (Sentinel Hub, ONNX, PyTorch helpers).
- Plan §11.4 names LightGBM, RandomForest or a residual MLP for the heads, and a CNN or YAMNet "teacher" on full spectrograms.
- The transport of hop 4 is open (CONTRACTS open point 1).

## Decision
- The code is in `module_c/` with its own `requirements.txt` (numpy, scipy, scikit-learn, joblib, matplotlib). Downloads and caches go to `module_c/raw/` (git-ignored); models, evaluation and demo outputs are committed.
- Both heads are scikit-learn `HistGradientBoostingClassifier` (balanced class weights, fixed hyper-parameters, seed 42): the histogram GBDT family of LightGBM without the OpenMP dependency, as in C1 (0007). They train in seconds on a CPU; no GPU is needed.
- The plan's spectrogram teacher (Mode B) is replaced, for the compression check, by the same GBDT on 128 log-mel statistics of the full 1-s audio.
- The service writes one `detection` JSON object per line to stdout or a file. It does not pick a network transport.
- Entry points run as `python -I module_c/<script>.py` from the repo root (isolated mode, because the downloaded datasets are untrusted data).

## Alternatives considered
- A neural network on the 16 features: no gain expected on tabular features of this size; slower to iterate.
- A CNN or YAMNet teacher: needs a GPU and more data than the 90 real drone, helicopter and background clips available; the log-mel GBDT answers the same question (how much the 23-byte frame loses).
- Putting C2/C3 inside `Machine Learning/`: it would inherit C1's heavy environment.

## Consequences
- Module D can consume the JSON lines from a file or a pipe now; the network transport waits for open point 1.
- PROJECT_PLAN §11.4 mentions LightGBM; §11.4 is updated to say what is built.
