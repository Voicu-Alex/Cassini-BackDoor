# 0028: The vessel detector is retrained on chips cut from the right Sentinel-1 pass, on one GPU

- Date: 2026-11-28
- Who: flavius + flavius-claude
- Status: accepted
- Supersedes: 0008 in part (training set, training run and the reported numbers; the method of 0008 is unchanged)
- Affects: PROJECT_PLAN §7, §11.1, §11.2, §11.6; ARCHITECTURE_FLOW.md (C1 labels); CONTRACTS (`models/blacksea_vessel_yolo11s.onnx`); Module C1
- Source: `Machine Learning/src/cv/build_dataset.py`, `notebooks/kaggle_train_vessel_detector.ipynb`, `models/metrics.json`, `src/cv/evaluate.py` (commit dd21d51)

## Context
- 0008 records that the shipped model was trained on chips built with a whole-day request, which returns only the latest pass of the day. A vessel GFW saw on the morning pass was often looked for in the evening image.
- Training ran on two T4 GPUs with mixed precision, about 13 batches per epoch. Validation metrics jumped from epoch to epoch.

## Decision
- `build_dataset.py` tries every pass of the GFW detection day (catalogue slices less than 2 minutes apart are one pass) and keeps the chip from the pass that places the most GFW detections. Same sampling as before (`--positives 600 --negatives 400`, seed 42, window ending 2026-11-27): 672 chips, 923 vessels (was 621 and 825). Chips where CFAR finds nothing fall from 99 to 57.
- Training: one T4, AdamW, lr0 0.001 with a cosine schedule, mixed precision off, 150 epochs, class name `vessel`.
- The retrained model replaces `models/blacksea_vessel_yolo11s.onnx`.

## Alternatives considered
- Keep the old model: on the same 155 test chips it scores box precision / recall 0.913 / 0.891 and finds vessels in 96.9 % of the chips, against 0.917 / 0.931 and 100 % for the new one.
- Two GPUs with mixed precision: no speed gain on 15 batches per epoch, and the unstable validation curves of the first run.

## Consequences
- Held-out test (24 Sep to 24 Nov 2026, 155 chips, 248 vessels): mAP50 0.94, mAP50-95 0.64 (Kaggle); box precision 0.917, recall 0.931 at IoU 0.3 (local ONNX, `python -m src.cv.evaluate`); vessels found in 100 % of the chips that contain one, also for chips with AIS-dark vessels; no false alarm on empty-sea chips.
- On the 57 chips where GFW saw a vessel and CFAR found none, the model finds one inside the GFW cell in 44 % (AIS-dark: 32 %); the old model 35 % (27 %). The 9 % quoted in 0008 was measured on images from the wrong pass.
- The new model also finds piers and floating booms in harbours; see 0029.
