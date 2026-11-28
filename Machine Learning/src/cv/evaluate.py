"""Evaluate one or more ONNX vessel detectors locally on a dataset split (same chips for every model).

    python -m src.cv.evaluate --model models/blacksea_vessel_yolo11s.onnx --model models/new.onnx --split test

Box metrics match predictions to labels greedily by score at IoU >= 0.3 (vessels are 3-30 px, where a few pixels
of offset already cost a lot of IoU). Chip metrics: share of chips with labels where >= 1 vessel is found, and share
of empty-sea chips with any detection (false alarm).
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image

from src import config as C
from src.cv.detect import YoloOnnx

DATASET = C.ROOT / "data" / "cv" / "blacksea_s1_vessels"


def _iou(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """IoU between boxes a (n, 4) and b (m, 4), xyxy."""
    x0, y0 = np.maximum(a[:, None, 0], b[None, :, 0]), np.maximum(a[:, None, 1], b[None, :, 1])
    x1, y1 = np.minimum(a[:, None, 2], b[None, :, 2]), np.minimum(a[:, None, 3], b[None, :, 3])
    inter = np.clip(x1 - x0, 0, None) * np.clip(y1 - y0, 0, None)
    area = lambda z: (z[:, 2] - z[:, 0]) * (z[:, 3] - z[:, 1])  # noqa: E731
    return inter / (area(a)[:, None] + area(b)[None, :] - inter + 1e-9)


def _labels(path: Path, size: int = 256) -> np.ndarray:
    rows = [list(map(float, line.split()[1:])) for line in path.read_text().splitlines() if line.strip()]
    if not rows:
        return np.zeros((0, 4), np.float32)
    cx, cy, w, h = np.array(rows, np.float32).T * size
    return np.stack([cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2], axis=1)


def evaluate(model: Path, dataset: Path = DATASET, split: str = "test", conf: float = 0.25, iou: float = 0.3) -> dict:
    det = YoloOnnx(model, conf=conf)
    md = pd.read_csv(dataset / "metadata.csv")
    md = md[(md.status == "ok") & (md.split == split)]
    tp = fp = fn = 0
    found, false_alarm = [], []
    for r in md.itertuples():
        rgb = np.asarray(Image.open(dataset / "images" / split / f"{r.sample_id}.png").convert("RGB"))
        pred = det(rgb)
        gt = _labels(dataset / "labels" / split / f"{r.sample_id}.txt")
        if len(gt):
            found.append(len(pred) > 0)
        else:
            false_alarm.append(len(pred) > 0)
        used = np.zeros(len(gt), bool)
        if len(pred) and len(gt):
            m = _iou(pred[np.argsort(-pred[:, 4]), :4], gt)
            for row in m:
                j = int(np.argmax(np.where(used, -1, row)))
                if not used[j] and row[j] >= iou:
                    used[j] = True
                    tp += 1
                else:
                    fp += 1
        else:
            fp += len(pred)
        fn += int((~used).sum())
    return {"model": model.name, "split": split, "chips": len(md), "vessels": tp + fn,
            "box_precision": round(tp / max(tp + fp, 1), 3), "box_recall": round(tp / max(tp + fn, 1), 3),
            "chip_recall": round(float(np.mean(found)), 3) if found else np.nan,
            "empty_false_alarm": round(float(np.mean(false_alarm)), 3) if false_alarm else np.nan}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--model", action="append", required=True, type=Path)
    ap.add_argument("--dataset", type=Path, default=DATASET)
    ap.add_argument("--split", default="test")
    ap.add_argument("--conf", type=float, default=0.25)
    args = ap.parse_args()
    rows = [evaluate(m, args.dataset, args.split, args.conf) for m in args.model]
    print(pd.DataFrame(rows).to_string(index=False))


if __name__ == "__main__":
    main()
