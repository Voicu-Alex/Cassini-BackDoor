"""Classical EO baselines on chip tensors: SAR CFAR bright targets, log-ratio / spectral change scores,
S2 SCL validity, and before | after | diff quick-look PNGs.

These are deliberately simple, physically interpretable baselines (and handy engineered features);
they are not detectors of record. At 10 m/px a vessel of >= ~20-30 m spans a few pixels, so CFAR
counts are meaningful for medium/large ships only.
"""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import LinearSegmentedColormap
from scipy import ndimage

from src import config as C

INK, INK_2, SURFACE = "#191919", "#666666", "#ffffff"
DETECTION = "#f47230"                    # categorical slot 2 (orange) - visible on grey SAR
DIVERGING = LinearSegmentedColormap.from_list("blue_gray_red", ["#1757ac", "#84b9f3", "#efefef", "#f08a8b", "#c8302f"])


def s1_valid(s1: np.ndarray) -> np.ndarray:
    return np.isfinite(s1[0]) & np.isfinite(s1[1])


def s2_valid(s2: np.ndarray) -> np.ndarray:
    scl = np.nan_to_num(s2[6], nan=0).round().astype(int)
    return np.isfinite(s2[:6]).all(axis=0) & ~np.isin(scl, C.SCL_INVALID)


def valid_ratio(mask: np.ndarray) -> float:
    return float(mask.mean()) if mask.size else 0.0


def cfar_bright_targets(s1: np.ndarray, k: float = 6.0, guard: int = 15, background: int = 51,
                        min_pixels: int = 3, min_db: float = -12.0, sea_bg_db: float = -13.0) -> tuple[int, np.ndarray]:
    """Two-parameter cell-averaging CFAR on VV intensity (linear). Returns (n_targets, mask).

    Only pixels whose local background is sea-dark (mean VV < `sea_bg_db`) are tested, so quays,
    buildings and other bright land in coastal chips are not counted as vessels. A target must also be
    absolutely bright (VV >= `min_db`) and span >= `min_pixels` connected pixels: on calm sea (~ -25 dB)
    single-look speckle peaks otherwise pass a relative test (calibrated on real Black Sea chips, 2026-11)."""
    valid = s1_valid(s1)
    if valid.mean() < 0.2:
        return 0, np.zeros(valid.shape, dtype=bool)
    lin = np.where(valid, 10.0 ** (np.nan_to_num(s1[0]) / 10.0), np.nan)
    x = np.where(valid, lin, np.nanmedian(lin))

    def box_sum(a: np.ndarray, size: int) -> np.ndarray:
        return ndimage.uniform_filter(a, size=size, mode="reflect") * size * size

    n = background ** 2 - guard ** 2
    mu = (box_sum(x, background) - box_sum(x, guard)) / n
    var = np.maximum((box_sum(x * x, background) - box_sum(x * x, guard)) / n - mu ** 2, 1e-12)
    sea_like = 10.0 * np.log10(np.maximum(mu, 1e-12)) < sea_bg_db
    det = valid & sea_like & ((x - mu) / np.sqrt(var) > k) & (np.nan_to_num(s1[0], nan=-99) > min_db)
    labels, n_obj = ndimage.label(det)
    if n_obj == 0:
        return 0, det
    sizes = ndimage.sum(det, labels, index=np.arange(1, n_obj + 1))
    keep = np.flatnonzero(sizes >= min_pixels) + 1
    return int(keep.size), np.isin(labels, keep)


def multilook_db(db: np.ndarray, size: int = 5) -> np.ndarray:
    """Boxcar multilook in the linear domain (NaN-aware) -> dB. Suppresses speckle before differencing."""
    valid = np.isfinite(db)
    lin = np.where(valid, 10.0 ** (np.nan_to_num(db) / 10.0), 0.0)
    num = ndimage.uniform_filter(lin, size=size, mode="reflect")
    den = ndimage.uniform_filter(valid.astype(float), size=size, mode="reflect")
    out = 10.0 * np.log10(np.maximum(num / np.maximum(den, 1e-6), 1e-6))
    return np.where(valid, out, np.nan)


def s1_change_score(before: np.ndarray, after: np.ndarray, db_threshold: float = 3.0) -> float:
    """Share of jointly valid pixels whose 5x5-multilooked VV changed by > 3 dB *relative to each chip's
    median*. Normalising removes whole-scene shifts from wind / sea state (often > 6 dB between passes),
    so the score reflects local change (vessels, slicks, new structures) rather than weather."""
    both = s1_valid(before) & s1_valid(after)
    if both.mean() < 0.2:
        return float("nan")
    lb, la = multilook_db(before[0]), multilook_db(after[0])
    diff = (la - np.nanmedian(la[both])) - (lb - np.nanmedian(lb[both]))
    return float((np.abs(diff)[both] > db_threshold).mean())


def s2_change_score(before: np.ndarray, after: np.ndarray, threshold: float = 0.08) -> float:
    """Share of jointly cloud-free pixels with a 6-band reflectance change vector norm > 0.08."""
    both = s2_valid(before) & s2_valid(after)
    if both.mean() < 0.2:
        return float("nan")
    norm = np.sqrt(((after[:6] - before[:6]) ** 2).sum(axis=0))
    return float((norm[both] > threshold).mean())


def _sar_gray(ax, s1: np.ndarray, title: str) -> None:
    ax.imshow(s1[0], cmap="gray", vmin=-25, vmax=0, interpolation="nearest")
    ax.set_title(title, fontsize=9, color=INK, loc="left")


def _rgb(s2: np.ndarray) -> np.ndarray:
    rgb = np.stack([s2[2], s2[1], s2[0]], axis=-1)
    return np.clip(np.nan_to_num(rgb) / 0.3, 0, 1)


def quicklook(path: Path, title: str, s1_before: np.ndarray | None, s1_after: np.ndarray | None,
              masks: tuple[np.ndarray, np.ndarray] | None = None, s2_before: np.ndarray | None = None,
              s2_after: np.ndarray | None = None) -> Path:
    rows = 1 + int(s2_before is not None and s2_after is not None)
    fig, axes = plt.subplots(rows, 3, figsize=(10.5, 3.6 * rows), squeeze=False, facecolor=SURFACE)
    if s1_before is not None and s1_after is not None:
        _sar_gray(axes[0, 0], s1_before, "S1 VV before (dB)")
        _sar_gray(axes[0, 1], s1_after, "S1 VV after (dB) + CFAR targets")
        if masks is not None:
            ys, xs = np.nonzero(masks[1])
            axes[0, 1].scatter(xs, ys, s=10, c=DETECTION, edgecolors=SURFACE, linewidths=0.6)
        im = axes[0, 2].imshow(s1_after[0] - s1_before[0], cmap=DIVERGING, vmin=-6, vmax=6, interpolation="nearest")
        axes[0, 2].set_title("VV after - before (dB)", fontsize=9, color=INK, loc="left")
        cb = fig.colorbar(im, ax=axes[0, 2], fraction=0.046, pad=0.02)
        cb.ax.tick_params(labelsize=7, colors=INK_2)
    if rows == 2:
        axes[1, 0].imshow(_rgb(s2_before))
        axes[1, 0].set_title("S2 RGB before", fontsize=9, color=INK, loc="left")
        axes[1, 1].imshow(_rgb(s2_after))
        axes[1, 1].set_title("S2 RGB after", fontsize=9, color=INK, loc="left")
        diff = np.sqrt(((s2_after[:6] - s2_before[:6]) ** 2).sum(axis=0))
        im = axes[1, 2].imshow(diff, cmap="Blues", vmin=0, vmax=0.2, interpolation="nearest")
        axes[1, 2].set_title("|Δ reflectance| (6 bands)", fontsize=9, color=INK, loc="left")
        cb = fig.colorbar(im, ax=axes[1, 2], fraction=0.046, pad=0.02)
        cb.ax.tick_params(labelsize=7, colors=INK_2)
    for ax in axes.flat:
        ax.set_xticks([])
        ax.set_yticks([])
        for spine in ax.spines.values():
            spine.set_color("#c2c2c2")
    fig.suptitle(title, fontsize=10, color=INK, x=0.01, ha="left")
    fig.text(0.01, 0.005, "2.56 km x 2.56 km chip, 256 x 256 px at 10 m/px", fontsize=7, color=INK_2)
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=110, facecolor=SURFACE)
    plt.close(fig)
    return path
