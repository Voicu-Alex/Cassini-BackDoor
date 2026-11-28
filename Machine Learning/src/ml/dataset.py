"""Minimal training-side loaders.

`ChipPairDataset` reads `data/ml/cv_chips_manifest.parquet` and returns bi-temporal float32 tensors
for Siamese / change-detection / SAR-anomaly models (ResNet, ConvNeXt, DINOv2 backbones...).
Works as a `torch.utils.data.Dataset` when PyTorch is installed (tensors), else returns numpy.

    from src.ml.dataset import ChipPairDataset
    ds = ChipPairDataset("data/ml/cv_chips_manifest.parquet", split="train", sensor="s1")
    sample = ds[0]          # {"before": (3,256,256), "after": (3,256,256), "label": 0|1, ...}

`load_panel_xy` returns (X, y) for LightGBM / scikit-learn from `data/ml/h3_weekly_panel.parquet`.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Callable

import numpy as np
import pandas as pd

try:  # optional dependency
    import torch
    from torch.utils.data import Dataset as _Base
except ImportError:  # pragma: no cover - numpy fallback
    torch = None
    _Base = object

ROOT = Path(__file__).resolve().parents[2]

# Robust defaults for 10 m Black Sea chips; recompute on your train split with `channel_stats`.
NORM = {
    "s1": {"mean": np.array([-17.0, -24.0, 7.0], np.float32), "std": np.array([5.0, 5.0, 3.5], np.float32)},
    "s2": {"mean": np.array([0.06, 0.07, 0.06, 0.12, 0.10, 0.07], np.float32),
           "std": np.array([0.04, 0.04, 0.05, 0.09, 0.08, 0.06], np.float32)},
}
SCL_INVALID = (0, 1, 3, 8, 9, 10)


class ChipPairDataset(_Base):  # type: ignore[misc]
    def __init__(self, manifest: str | Path, split: str | None = None, sensor: str = "s1",
                 task_type: str | None = None, normalize: bool = True,
                 transform: Callable[[dict[str, Any]], dict[str, Any]] | None = None) -> None:
        df = pd.read_parquet(manifest)
        df = df[df["status"].eq("ok")] if "status" in df else df
        if split:
            df = df[df["split"] == split]
        if task_type:
            df = df[df["task_type"] == task_type]
        cols = [f"{sensor}_before_npy", f"{sensor}_after_npy"]
        self.df = df.dropna(subset=cols).reset_index(drop=True)
        self.sensor, self.normalize, self.transform = sensor, normalize, transform

    def __len__(self) -> int:
        return len(self.df)

    def _load(self, rel: str) -> tuple[np.ndarray, np.ndarray]:
        arr = np.load(ROOT / rel).astype(np.float32)
        if self.sensor == "s2":
            scl = np.nan_to_num(arr[6]).round().astype(int)
            valid = ~np.isin(scl, SCL_INVALID) & np.isfinite(arr[:6]).all(0)
            arr = arr[:6]
        else:
            valid = np.isfinite(arr).all(0)
        if self.normalize:
            n = NORM[self.sensor]
            arr = (arr - n["mean"][:, None, None]) / n["std"][:, None, None]
        return np.nan_to_num(arr, nan=0.0), valid

    def __getitem__(self, idx: int) -> dict[str, Any]:
        row = self.df.iloc[idx]
        before, vb = self._load(row[f"{self.sensor}_before_npy"])
        after, va = self._load(row[f"{self.sensor}_after_npy"])
        item: dict[str, Any] = {"before": before, "after": after, "valid_mask": vb & va,
                                "label": int(row["label"]), "sample_id": row["sample_id"],
                                "negative_type": row["negative_type"], "threat_category": row["threat_category"]}
        if torch is not None:
            for k in ("before", "after", "valid_mask"):
                item[k] = torch.from_numpy(np.ascontiguousarray(item[k]))
            item["label"] = torch.tensor(item["label"], dtype=torch.float32)
        return self.transform(item) if self.transform else item


def channel_stats(manifest: str | Path, sensor: str = "s1", split: str = "train") -> dict[str, np.ndarray]:
    """Per-channel mean/std over valid pixels of the train split (use to replace NORM defaults)."""
    ds = ChipPairDataset(manifest, split=split, sensor=sensor, normalize=False)
    stacks = []
    for i in range(len(ds)):
        item = ds[i]
        for key in ("before", "after"):
            arr = np.asarray(item[key])
            stacks.append(arr[:, np.asarray(item["valid_mask"])])
    if not stacks:
        return {}
    allpix = np.concatenate(stacks, axis=1)
    return {"mean": allpix.mean(axis=1), "std": allpix.std(axis=1)}


def load_panel_xy(panel: str | Path = ROOT / "data/ml/h3_weekly_panel.parquet",
                  target: str = "target_any_incident_next_week", split: str = "train") -> tuple[pd.DataFrame, pd.Series]:
    """Feature matrix + target for one split (rows with undefined target are dropped)."""
    from src.transform.build_panel import PANEL_FEATURES

    df = pd.read_parquet(panel)
    df = df[(df["split"] == split) & df[target].notna()]
    return df[PANEL_FEATURES].astype(float), df[target].astype(float)
