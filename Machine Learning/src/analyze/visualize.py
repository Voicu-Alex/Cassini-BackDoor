"""Static quick-look maps (matplotlib, no server).

`black_sea_hotspots.png` = two small-multiple panels on the same H3 res-4 grid:
  left  - severity-weighted unique incidents per cell (blue sequential ramp)
  right - GNSS chronic interference score per cell (orange sequential ramp); cells without enough
          flights are hatched grey so "no coverage" never reads as "no jamming".
Zone outlines and the top-10 hotspots are labelled on both. Categories are not colour-coded on the
map (9 classes exceed what a map can separate); they live in the CSVs.
"""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap, Normalize
from matplotlib.patches import Polygon as MplPolygon

from src import geo

SURFACE, INK, INK_2, GRID, BASE = "#ffffff", "#191919", "#666666", "#e7e7e7", "#c2c2c2"
BLUE = LinearSegmentedColormap.from_list("blue_seq", ["#cce3fd", "#84b9f3", "#338ced", "#1b64be", "#0e3d7e"])
ORANGE = LinearSegmentedColormap.from_list("orange_seq", ["#fde3d4", "#f9b48d", "#f47230", "#c4521b", "#8a3610"])
NO_COVERAGE = "#efefef"


def _draw_base(ax) -> None:
    ax.set_facecolor(SURFACE)
    sea = np.asarray(geo.SEA.exterior.coords)
    ax.add_patch(MplPolygon(sea, closed=True, facecolor="#f4f8fd", edgecolor=BASE, linewidth=0.6, zorder=0))
    for zone, poly in geo.ZONE_POLYS.items():
        part = poly.intersection(geo.MASK)
        for g in getattr(part, "geoms", [part]):
            if g.geom_type == "Polygon":
                ax.plot(*g.exterior.xy, color=INK_2, linewidth=0.7, linestyle=(0, (3, 2)), zorder=3)
        lat, lon = geo.zone_anchor(zone)
        ax.text(lon, lat, zone.replace("_", " "), fontsize=6.5, color=INK_2, ha="center", va="center", zorder=5,
                bbox={"boxstyle": "round,pad=0.15", "facecolor": SURFACE, "edgecolor": "none", "alpha": 0.7})
    lon_min, lat_min, lon_max, lat_max = geo.BBOX_POLY.bounds
    ax.set_xlim(lon_min, lon_max)
    ax.set_ylim(lat_min, lat_max)
    ax.set_aspect(1 / np.cos(np.radians(44)))
    ax.tick_params(labelsize=7, colors=INK_2)
    ax.grid(color=GRID, linewidth=0.5, zorder=-1)
    for spine in ax.spines.values():
        spine.set_color(BASE)


def _hexes(ax, cells: pd.DataFrame, value: str, cmap, label: str, fig, hatch_missing: bool,
           vmax_quantile: float = 0.98) -> None:
    """vmax_quantile < 1 clips the colour scale (robust to outliers, colorbar marked 'extend=max');
    1.0 uses the true maximum so the scale matches values quoted in the text."""
    vals = cells[value].astype(float)
    finite = vals[np.isfinite(vals) & (vals > 0)]
    vmax = float(finite.quantile(vmax_quantile)) if len(finite) else 1.0
    norm = Normalize(vmin=0, vmax=vmax)
    clipped = len(finite) and float(finite.max()) > vmax
    for cell, v in zip(cells["h3_res4"], vals):
        ring = np.asarray(geo.cell_polygon(cell).exterior.coords)
        if not np.isfinite(v):
            if hatch_missing:
                ax.add_patch(MplPolygon(ring, closed=True, facecolor=NO_COVERAGE, edgecolor=SURFACE, linewidth=0.4,
                                        hatch="////", zorder=1))
            continue
        if v <= 0:
            continue
        ax.add_patch(MplPolygon(ring, closed=True, facecolor=cmap(norm(v)), edgecolor=SURFACE, linewidth=0.5, zorder=2))
    sm = plt.cm.ScalarMappable(norm=norm, cmap=cmap)
    cb = fig.colorbar(sm, ax=ax, fraction=0.035, pad=0.02, extend="max" if clipped else "neither")
    cb.set_label(label, fontsize=7.5, color=INK_2)
    cb.ax.tick_params(labelsize=7, colors=INK_2)
    cb.outline.set_edgecolor(BASE)


def _label_hotspots(ax, hotspots: pd.DataFrame, n: int = 10) -> None:
    for r in hotspots.head(n).itertuples(index=False):
        ax.scatter(r.centroid_lon, r.centroid_lat, s=36, facecolor="none", edgecolor=INK, linewidth=1.0, zorder=6)
        ax.annotate(f"{r.rank}", (r.centroid_lon, r.centroid_lat), xytext=(4, 4), textcoords="offset points",
                    fontsize=7, color=INK, zorder=7)


def hotspot_map(cells: pd.DataFrame, hotspots: pd.DataFrame, path: Path, window_label: str) -> Path:
    plt.rcParams["font.family"] = ["Helvetica", "Arial", "DejaVu Sans"]
    fig, axes = plt.subplots(1, 2, figsize=(15, 5.4), facecolor=SURFACE, layout="constrained")
    _draw_base(axes[0])
    _hexes(axes[0], cells, "weighted_incidents", BLUE, "severity-weighted unique incidents per cell", fig, False)
    axes[0].set_title("Incident density (all sources except GPSJam)", fontsize=10, color=INK, loc="left")
    gnss = cells.assign(chronic_plot=cells["chronic_score"].where(cells["coverage_class"] == "covered"))
    _draw_base(axes[1])
    _hexes(axes[1], gnss, "chronic_plot", ORANGE, "GNSS chronic interference score (0-100)", fig, True)
    axes[1].set_title("GNSS interference (GPSJam) - hatched = insufficient flight coverage", fontsize=10,
                      color=INK, loc="left")
    for ax in axes:
        _label_hotspots(ax, hotspots)
    fig.suptitle(f"Black Sea hotspots, H3 res-4 - {window_label} - circled numbers = top-10 combined hotspots",
                 fontsize=11, color=INK, x=0.01, ha="left")
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=130, facecolor=SURFACE)
    plt.close(fig)
    return path


def quicklook_sheet(manifest: pd.DataFrame | None, root: Path, path: Path, n: int = 6) -> Path | None:
    if manifest is None or manifest.empty or "quicklook_png" not in manifest:
        return None
    pngs = [root / p for p in manifest.dropna(subset=["quicklook_png"]).sort_values("label", ascending=False)
            ["quicklook_png"].head(n)]
    pngs = [p for p in pngs if p.exists()]
    if not pngs:
        return None
    fig, axes = plt.subplots(len(pngs), 1, figsize=(10.5, 3.7 * len(pngs)), facecolor=SURFACE, squeeze=False)
    for ax, p in zip(axes[:, 0], pngs):
        ax.imshow(plt.imread(p))
        ax.axis("off")
    fig.tight_layout()
    fig.savefig(path, dpi=100, facecolor=SURFACE)
    plt.close(fig)
    return path


VIOLET = LinearSegmentedColormap.from_list("violet_seq", ["#ece8fc", "#b9acf4", "#7d63e6", "#5338c9", "#2e1a7a"])


def rfi_map(cells: pd.DataFrame, path: Path, window_label: str, min_days: int = 20) -> Path:
    """H3 cells coloured by the share of observed days with Sentinel-1 radio interference (RFI)."""
    plt.rcParams["font.family"] = ["Helvetica", "Arial", "DejaVu Sans"]
    fig, ax = plt.subplots(figsize=(11, 6.2), facecolor=SURFACE, layout="constrained")
    _draw_base(ax)
    shown = cells.assign(rate_plot=cells["rfi_rate"].where(cells["rfi_observed_days"] >= min_days))
    _hexes(ax, shown, "rate_plot", VIOLET, "share of observed days with Sentinel-1 interference", fig, True,
           vmax_quantile=1.0)
    ax.set_title(f"Where Sentinel-1 radar is blinded by radio interference (electronic warfare) - {window_label}\n"
                 f"daily VH mosaics at ~1 km; cell-day affected when >= 5 % of sea pixels (Sentinel-2 water mask) exceed -15 dB; "
                 f"hatched = fewer than {min_days} observed days", fontsize=10, color=INK, loc="left")
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=130, facecolor=SURFACE)
    plt.close(fig)
    return path
