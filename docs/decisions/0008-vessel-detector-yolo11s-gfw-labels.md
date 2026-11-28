# 0008: The vessel detector is YOLO11s fine-tuned on Sentinel-1 chips labelled from Global Fishing Watch detections

- Date: 2026-11-28
- Who: flavius
- Status: accepted, extended by 0028
- Supersedes: —
- Affects: CONTRACTS (`sar_vessel_scan.csv`, the ONNX model), PROJECT_PLAN §11.2
- Source: `Machine Learning/docs/TECHNICAL.md` §3, `src/cv/build_dataset.py`, `src/cv/detect.py`, `runs_plots/blacksea_s1/args.yaml` (commits 44895a9 to 338d0fa)

## Context
Finding ships that do not broadcast AIS needs a detector that works on radar, at night and through cloud. There was no labelled radar set for the Black Sea. Global Fishing Watch (GFW) publishes Sentinel-1 vessel detections with a position good to about 1 km: 68,584 of them in the one-year window.

## Decision
- Labels are GFW detections, placed on a pixel by a calibrated CFAR on a 2.56 km Sentinel-1 chip at 10 m per pixel. The result is 621 chips with 825 vessels.
- The split is by time: train up to August 2026, validation August to September, test 24 September to 24 November.
- The input has three channels built from the radar bands: VV dB, VH dB and VV − VH dB.
- The model is Ultralytics YOLO11s with one class (`vessel`) and image size 512, trained on Kaggle. Hue and saturation augmentation are off, to keep the ratio between the two polarisations (plan §11.2). Rotation up to 180° and flips are on.
- The model ships as ONNX (`models/blacksea_vessel_yolo11s.onnx`) and runs with onnxruntime on CPU.

## Alternatives considered
- CFAR alone (`--detector cfar`): it needs no training. It stays as the fallback when the ONNX file is missing.

## Consequences
- On the held-out test set (141 chips, 217 vessels): mAP50 0.88 and mAP50-95 0.51. The model finds the vessels in 96.6 % of the chips that contain one and raises no false alarm on empty-sea chips.
- The 96.6 % is a chip-level figure. Box recall on the local ONNX check is 0.880. PROJECT_PLAN.md quotes 96.6 % as "recall".
- Where GFW saw a vessel but CFAR found nothing, the model recovers 9 %. Small and faint boats are mostly missed.
- The shipped model was trained on a dataset built before the pass fix, when the evening pass was sometimes used for a morning detection. Rebuilding the dataset and retraining is the stated next step.
