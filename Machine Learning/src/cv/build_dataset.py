"""Black Sea Sentinel-1 vessel-detection dataset (YOLO format) labelled by GFW SAR detections.

Labels: GFW's Sentinel-1 vessel detections (4Wings `public-global-sar-presence`, 0.01 deg ~1 km grid, daily,
AIS-matched or not). For each sampled detection a 256 x 256 px chip (2.56 km, 10 m/px, UTM) is cut from the
Sentinel-1 IW GRD pass of the *same day* that best localises the GFW vessels (each pass is tried). Inside the chip every GFW grid cell of that
day is mapped to pixels and the vessel is localised with the calibrated CFAR detector (bright, compact,
sea-background target inside the GFW cell, peak >= 9 dB above the local sea). Boxes: CFAR seeds grown over pixels >= 4 dB above the
local background (hysteresis), 10-64 px. Chips with median VV outside [-35, 0] dB (zero-filled) are dropped.
GFW cells with no CFAR target inside are kept in the metadata as `unlocalized` (not drawn as boxes). Very strong
targets (peak >= 15 dB above the sea) are boxed anywhere, also in negative chips, so no obvious vessel is left
unlabelled (an unlabelled ship teaches the detector to ignore ships).
Negatives: open-water chips on the same dates with no GFW detection inside the chip footprint.

Images: 8-bit pseudo-RGB PNG  R = VV dB [-25, 0], G = VH dB [-32, -5], B = VV-VH dB [0, 15].
Split: chronological - last 2 months test, the month before val, rest train (no temporal leakage).
Output: data/cv/blacksea_s1_vessels/{images,labels}/{train,val,test}/, data.yaml, metadata.csv (+ .zip for Kaggle).

    python -m src.cv.build_dataset --positives 600 --negatives 400      # ~1,000 chips, ~500 PU
"""
from __future__ import annotations

import argparse
import logging
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image
from pyproj import Transformer
from scipy import ndimage

from src import config as C
from src import geo
from src.config import RunConfig
from src.imagery import change_detection as cd
from src.imagery.cdse_process import CDSEAuth, SentinelHub, chip_geometry, group_passes
from src.ingest import gfw_sar
from src.schema import sha256_id

log = logging.getLogger(__name__)
OUT = C.DATA_DIR / "cv" / "blacksea_s1_vessels"
GRID = 0.01                       # GFW 4Wings HIGH resolution
CELL_PAD = 0.004                  # tolerate either corner- or centre-referenced grid coordinates
MIN_BOX_PX = 10
MAX_BOX_PX = 64                   # 640 m: longer streaks are clipped
GROW_DB = 4.0                     # box extent: pixels >= 4 dB above the local sea background
MIN_PEAK_CONTRAST_DB = 9.0        # inside a GFW cell: keep targets whose peak is >= 9 dB above the sea (speckle ~6-8 dB)
STRONG_PEAK_DB = 15.0             # anywhere in the chip: targets this bright are vessels/platforms even without a GFW cell
VALID_VV_MEDIAN_DB = (-35.0, -5.0) # outside: zero-filled (< -35 dB) or RFI-blinded (> -5 dB), not usable sea
OPEN_WATER_KM = 8.0               # chips this far offshore contain no land (coastline polygon is +-5 km) # outside this the chip is noise-floor / zero-filled, not sea


def _to_uint8(s1: np.ndarray) -> np.ndarray:
    def scale(x, lo, hi):
        return np.clip((np.nan_to_num(x, nan=lo) - lo) / (hi - lo) * 255, 0, 255).astype(np.uint8)
    return np.dstack([scale(s1[0], -25, 0), scale(s1[1], -32, -5), scale(s1[2], 0, 15)])


def _pixel(lat: float, lon: float, epsg: int, bbox: list[float]) -> tuple[float, float]:
    x, y = Transformer.from_crs(4326, epsg, always_xy=True).transform(lon, lat)
    return (x - bbox[0]) / C.CHIP_RES_M, (bbox[3] - y) / C.CHIP_RES_M


def _targets(s1: np.ndarray, sea_bg_db: float) -> tuple[np.ndarray, list, np.ndarray]:
    """Hysteresis segmentation: CFAR seeds (strict) grown over pixels >= GROW_DB above the local sea
    background, so a box covers the whole vessel signature (hull + azimuth streak), not just its core.
    Returns (labels, slices, peak_contrast_db per component)."""
    _, seeds = cd.cfar_bright_targets(s1, sea_bg_db=sea_bg_db)
    vv = s1[0]
    lin = np.where(np.isfinite(vv), 10.0 ** (np.nan_to_num(vv) / 10.0), np.nan)
    bg = ndimage.uniform_filter(np.where(np.isfinite(lin), lin, np.nanmedian(lin)), size=51, mode="reflect")
    contrast = np.nan_to_num(vv, nan=-99) - 10.0 * np.log10(np.maximum(bg, 1e-12))
    labels, n = ndimage.label((contrast >= GROW_DB) | seeds)
    keep = np.unique(labels[seeds & (labels > 0)])
    labels = np.where(np.isin(labels, keep), labels, 0)
    objs = ndimage.find_objects(labels)
    peaks = np.full(len(objs), -99.0)
    if len(keep):
        peaks[keep - 1] = ndimage.maximum(contrast, labels, index=keep)
    return labels, objs, peaks


def _boxes(s1: np.ndarray, cells: pd.DataFrame, epsg: int, bbox: list[float],
           open_water: bool) -> tuple[list, int, int]:
    """Vessel targets inside any GFW cell of the day -> YOLO boxes (cx, cy, w, h normalised).
    The CFAR land gate (local background < -13 dB) also rejects wind-roughened sea, so it is only applied
    to chips near the coast; open-water chips (>= OPEN_WATER_KM offshore) cannot contain land."""
    _, objs, peaks = _targets(s1, sea_bg_db=0.0 if open_water else -13.0)
    size = C.CHIP_SIZE_PX
    windows = []
    for r in cells.itertuples(index=False):
        (x0, y0), (x1, y1) = (_pixel(r.lat - CELL_PAD, r.lon - CELL_PAD, epsg, bbox),
                              _pixel(r.lat + GRID + CELL_PAD, r.lon + GRID + CELL_PAD, epsg, bbox))
        windows.append((min(x0, x1), max(x0, x1), min(y0, y1), max(y0, y1)))
    boxes, hit = [], [False] * len(windows)
    for i, sl in enumerate(objs):
        if sl is None or peaks[i] < MIN_PEAK_CONTRAST_DB:
            continue                     # speckle-level peak: real vessels stand 10-20 dB above the sea
        ys, xs = sl
        cy, cx = (ys.start + ys.stop) / 2, (xs.start + xs.stop) / 2
        inside = [k for k, (a, b, c, d) in enumerate(windows) if a <= cx <= b and c <= cy <= d]
        if not inside and peaks[i] < STRONG_PEAK_DB:
            continue                     # weak target outside every GFW cell: not labelled (ambiguous)
        for k in inside:
            hit[k] = True
        w = min(max(xs.stop - xs.start + 2, MIN_BOX_PX), MAX_BOX_PX)
        h = min(max(ys.stop - ys.start + 2, MIN_BOX_PX), MAX_BOX_PX)
        boxes.append((cx / size, cy / size, min(w, size) / size, min(h, size) / size))
    return boxes, sum(hit), len(hit) - sum(hit)


def _sample(det: pd.DataFrame, n_pos: int, n_neg: int, seed: int) -> tuple[pd.DataFrame, pd.DataFrame]:
    rng = np.random.default_rng(seed)
    det = det.assign(day=det["date"].dt.strftime("%Y-%m-%d"))
    groups = det.groupby(["named_zone", "matched"])
    per = max(1, n_pos // max(groups.ngroups, 1))
    pos = pd.concat([g.sample(min(len(g), per), random_state=int(rng.integers(1 << 31))) for _, g in groups])
    if len(pos) < n_pos:                         # top up from the remaining pool
        rest = det.drop(pos.index)
        pos = pd.concat([pos, rest.sample(min(len(rest), n_pos - len(pos)), random_state=seed)])
    days = pos["day"].unique()
    cells = [c for c in geo.h3_universe() if geo.surface_type(*geo.cell_center(c)) == "open_sea"]
    neg = []
    while len(neg) < n_neg:
        c = cells[int(rng.integers(len(cells)))]
        lat, lon = geo.cell_center(c)
        lat, lon = lat + rng.uniform(-0.08, 0.08), lon + rng.uniform(-0.08, 0.08)
        day = days[int(rng.integers(len(days)))]
        near = det[(det["day"] == day) & (det["lat"].sub(lat).abs() < 0.03) & (det["lon"].sub(lon).abs() < 0.04)]
        if near.empty and geo.surface_type(lat, lon) == "open_sea":
            neg.append({"lat": lat, "lon": lon, "day": day})
    return pos.reset_index(drop=True), pd.DataFrame(neg)


def _split(day: str, last: pd.Timestamp) -> str:
    d = pd.Timestamp(day, tz="UTC")
    return "test" if d >= last - pd.DateOffset(months=2) else "val" if d >= last - pd.DateOffset(months=3) else "train"


def build(n_pos: int, n_neg: int, days: int = 365, end: datetime | None = None, seed: int = 42) -> pd.DataFrame:
    cfg = RunConfig(days=days, end=end or C.utc_midnight())
    det = gfw_sar.load(cfg)
    if det.empty:
        raise SystemExit("no GFW SAR detections cached - run gfw_sar.fetch first (needs GFW_API_TOKEN)")
    pos, neg = _sample(det, n_pos, n_neg, seed)
    det = det.assign(day=det["date"].dt.strftime("%Y-%m-%d"))
    last = det["date"].max()
    sh = SentinelHub(CDSEAuth(C.secret("CDSE_CLIENT_ID"), C.secret("CDSE_CLIENT_SECRET")))
    for sub in ("images", "labels"):
        for split in ("train", "val", "test"):
            (OUT / sub / split).mkdir(parents=True, exist_ok=True)
    jobs = [("pos", r.lat + GRID / 2, r.lon + GRID / 2, r.day, r.matched, r.named_zone) for r in pos.itertuples()]
    jobs += [("neg", r.lat, r.lon, r.day, None, geo.zone_of_point(r.lat, r.lon)) for r in neg.itertuples()]
    meta = []
    for i, (kind, lat, lon, day, matched, zone) in enumerate(jobs, 1):
        t0 = datetime.strptime(day, "%Y-%m-%d").replace(tzinfo=timezone.utc)
        epsg, bbox, wbox = chip_geometry(lat, lon)
        feats = sh.search("s1", wbox, t0, t0 + timedelta(days=1))
        if not feats:
            meta.append({"kind": kind, "lat": lat, "lon": lon, "day": day, "status": "no_s1_pass"})
            continue
        lon0, lat0, lon1, lat1 = wbox
        cells = det[(det["day"] == day) & det["lat"].between(lat0 - GRID, lat1) & det["lon"].between(lon0 - GRID, lon1)]
        open_water = geo.dist_to_coast_km(lat, lon) >= OPEN_WATER_KM
        # GFW only gives the detection *day*; the chip must come from the pass that saw the vessel. Each pass of
        # the day (morning descending / evening ascending) is tried and the one localising most GFW cells is kept.
        best, status = None, "no_data"
        for acq in group_passes(feats):
            arr = sh.process("s1", lat, lon, acq)
            if arr is None or (arr[3] > 0.5).mean() < 0.9:
                continue
            s1 = arr[:3]
            vv_med = float(np.nanmedian(s1[0]))
            if not VALID_VV_MEDIAN_DB[0] <= vv_med <= VALID_VV_MEDIAN_DB[1]:
                status = "invalid_backscatter"
                continue
            boxes, localized, unlocalized = _boxes(s1, cells, epsg, bbox, open_water)   # negatives: strong targets only
            if best is None or localized > best[2]:
                best = (s1, boxes, localized, unlocalized, acq, vv_med)
            if kind == "neg":
                break
        if best is None:
            meta.append({"kind": kind, "lat": lat, "lon": lon, "day": day, "status": status})
            continue
        s1, boxes, localized, unlocalized, acq, vv_med = best
        if kind == "neg" and not cells.empty:
            meta.append({"kind": kind, "lat": lat, "lon": lon, "day": day, "status": "neg_has_detection"})
            continue
        if kind == "pos" and not boxes:
            # GFW saw a vessel but it is not resolvable here (small boat / position offset): an empty label
            # file would teach "no ship" where GFW says there is one, so the chip is left out of training.
            meta.append({"kind": kind, "lat": lat, "lon": lon, "day": day, "status": "pos_unlocalized"})
            continue
        split = _split(day, last)
        sid = sha256_id(kind, round(lat, 4), round(lon, 4), day)[:16]
        Image.fromarray(_to_uint8(s1)).save(OUT / "images" / split / f"{sid}.png")
        (OUT / "labels" / split / f"{sid}.txt").write_text(
            "".join(f"0 {cx:.6f} {cy:.6f} {w:.6f} {h:.6f}\n" for cx, cy, w, h in boxes))
        meta.append({"sample_id": sid, "kind": kind, "split": split, "lat": round(lat, 5), "lon": round(lon, 5),
                     "day": day, "acq_utc": acq.strftime("%Y-%m-%dT%H:%M:%SZ"), "named_zone": zone, "matched_sampled": matched,
                     "gfw_cells_in_chip": len(cells), "gfw_dark_cells_in_chip": int((~cells["matched"]).sum()) if len(cells) else 0,
                     "boxes": len(boxes), "localized_cells": localized, "unlocalized_cells": unlocalized,
                     "vv_median_db": round(float(np.nanmedian(s1[0])), 2), "status": "ok"})
        if i % 50 == 0:
            log.info("cv dataset: %d/%d chips (%d Process calls)", i, len(jobs), sh.process_calls)
    md = pd.DataFrame(meta)
    md.to_csv(OUT / "metadata.csv", index=False)
    (OUT / "data.yaml").write_text("path: .\ntrain: images/train\nval: images/val\ntest: images/test\nnames:\n  0: vessel\n")
    shutil.make_archive(str(OUT), "zip", OUT)
    log.info("cv dataset: %d chips ok, %d Process calls (~%.0f PU) -> %s.zip", int((md["status"] == "ok").sum()),
             sh.process_calls, sh.process_calls * 0.5, OUT)
    return md


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--positives", type=int, default=600)
    ap.add_argument("--negatives", type=int, default=400)
    ap.add_argument("--days", type=int, default=365)
    ap.add_argument("--end-date", help="YYYY-MM-DD (exclusive), default today")
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)-7s %(name)s: %(message)s", datefmt="%H:%M:%S")
    end = datetime.strptime(args.end_date, "%Y-%m-%d").replace(tzinfo=timezone.utc) if args.end_date else None
    md = build(args.positives, args.negatives, args.days, end, args.seed)
    ok = md[md["status"] == "ok"]
    print(ok.groupby(["split", "kind"]).agg(chips=("sample_id", "size"), boxes=("boxes", "sum")).to_string())
    print("status:", md["status"].value_counts().to_dict())


if __name__ == "__main__":
    main()
