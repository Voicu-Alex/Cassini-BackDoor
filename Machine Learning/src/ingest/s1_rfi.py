"""Sentinel-1 radio-frequency interference (RFI) over the whole Black Sea - an electronic-warfare indicator.

Ground emitters on C-band (military radars, jammers) blind Sentinel-1: the image shows bright horizontal stripes
or saturated patches over the sea, where normal open-water VH backscatter is -30 to -36 dB. One daily mosaic of
VH for the whole bbox at 0.01 deg (~1 km, 1470 x 650 px, UINT8, ~1.2 PU/day) is enough to see them.

Per H3 res-4 cell and day: `rfi_frac` = share of sea pixels (Sentinel-2 SCL water, eroded ~2 km from any land; not
bright on >= 90 % of observed days, i.e. no fixed structure) with VH > -15 dB; the cell-day is RFI-affected
when rfi_frac >= 5 % (single ships light only isolated 1 km pixels). Verified 2026-11-22: Kerch Strait box VH median
-7.2 dB (100 % of pixels > -15 dB) vs -32 / -36 dB Black Sea medians; stripes concentrated in the eastern basin.

    python -m src.ingest.s1_rfi --days 365 --end-date 2026-11-27      # ~440 PU for a year
"""
from __future__ import annotations

import argparse
import gzip
import io
import logging
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd
import shapely
import tifffile

from src import config as C
from src import geo
from src.config import RunConfig
from src.imagery.cdse_process import CDSEAuth, SentinelHub, _iso
from src.net import RawCache

log = logging.getLogger(__name__)
SOURCE = "s1_rfi"
W, H = 1470, 650                       # 0.01 deg grid over BBOX
VH_RFI_DB = -15.0
CELL_RFI_FRAC = 0.05
EVALSCRIPT = ("//VERSION=3\nfunction setup(){return {input:['VH','dataMask'], output:{bands:1, sampleType:'UINT8'}};}\n"
              "function evaluatePixel(s){ if (s.dataMask === 0) return [0];"
              " var db = 10*Math.log(Math.max(s.VH,1e-6))/Math.LN10; return [Math.max(1, Math.min(255, Math.round((db + 40) * 5)))]; }")


def _body(day: datetime) -> dict:
    return {"input": {"bounds": {"bbox": list(C.BBOX), "properties": {"crs": "http://www.opengis.net/def/crs/EPSG/0/4326"}},
                      "data": [{"type": "sentinel-1-grd",
                                "dataFilter": {"timeRange": {"from": _iso(day), "to": _iso(day + timedelta(days=1))},
                                               "acquisitionMode": "IW", "polarization": "DV", "resolution": "HIGH",
                                               "mosaickingOrder": "mostRecent"},
                                "processing": {"backCoeff": "SIGMA0_ELLIPSOID", "orthorectify": False}}]},
            "output": {"width": W, "height": H, "responses": [{"identifier": "default", "format": {"type": "image/tiff"}}]},
            "evalscript": EVALSCRIPT}


def fetch(cfg: RunConfig) -> dict:
    if not C.tier3_enabled():
        return {"status": "disabled"}
    cache, sh = RawCache(SOURCE), SentinelHub(CDSEAuth(C.secret("CDSE_CLIENT_ID"), C.secret("CDSE_CLIENT_SECRET")))
    done = failed = 0
    for day in cfg.days_in_window():
        key = f"{day:%Y-%m-%d}.tif.gz"
        if cache.has(key):
            continue
        resp = sh._post(C.SH_PROCESS_URL, _body(day), "image/tiff")
        if resp.status_code != 200:
            log.warning("S1 RFI %s: HTTP %s %s", day.date(), resp.status_code, resp.text[:160])
            failed += 1
            if resp.status_code in (402, 403, 429) and failed >= 3:
                log.error("S1 RFI: stopping (quota / permission) - cached days are kept")
                break
            continue
        cache.write_bytes(key, gzip.compress(resp.content))
        done += 1
        if done % 30 == 0:
            log.info("S1 RFI: %d days fetched (~%.0f PU)", done, done * 1.21)
    return {"status": "ok" if not failed else "partial", "days_fetched": done, "failed": failed}


WATER_WINDOWS = (("2026-07-01", "2026-09-01"), ("2026-05-15", "2026-07-01"), ("2025-07-01", "2025-09-01"))


def water_mask() -> np.ndarray | None:
    """Sentinel-2 L2A SCL water mask (class 6) on the 0.01-deg grid from the least-cloudy summer mosaics, eroded
    by 2 px (~2 km) so no coastal land pixel is counted as sea. None without CDSE credentials / cache.
    Replaces the coarse coastline polygon, which let land strips near Trabzon and Samsun pass as 'offshore'."""
    cache = RawCache(SOURCE)
    script = ("//VERSION=3\nfunction setup(){return {input:['SCL','dataMask'], output:{bands:1, sampleType:'UINT8'}};}\n"
              "function evaluatePixel(s){return [s.dataMask === 1 ? s.SCL : 0];}")
    water = np.zeros((H, W), bool)
    known = np.zeros((H, W), bool)
    sh = None
    for lo, hi in WATER_WINDOWS:
        key = f"water_scl_{lo}_{hi}.tif.gz"
        if not cache.has(key):
            if not C.tier3_enabled():
                return None
            sh = sh or SentinelHub(CDSEAuth(C.secret("CDSE_CLIENT_ID"), C.secret("CDSE_CLIENT_SECRET")))
            t0 = datetime.fromisoformat(lo).replace(tzinfo=timezone.utc)
            t1 = datetime.fromisoformat(hi).replace(tzinfo=timezone.utc)
            body = {"input": {"bounds": {"bbox": list(C.BBOX), "properties": {"crs": "http://www.opengis.net/def/crs/EPSG/0/4326"}},
                              "data": [{"type": "sentinel-2-l2a", "dataFilter": {"timeRange": {"from": _iso(t0), "to": _iso(t1)},
                                        "mosaickingOrder": "leastCC", "maxCloudCoverage": 30}}]},
                    "output": {"width": W, "height": H, "responses": [{"identifier": "default", "format": {"type": "image/tiff"}}]},
                    "evalscript": script}
            resp = sh._post(C.SH_PROCESS_URL, body, "image/tiff")
            if resp.status_code != 200:
                log.warning("water mask %s: HTTP %s %s", key, resp.status_code, resp.text[:160])
                continue
            cache.write_bytes(key, gzip.compress(resp.content))
        scl = np.asarray(tifffile.imread(io.BytesIO(gzip.decompress(cache.read_bytes(key))))).astype(int)
        fill = ~known & np.isin(scl, (2, 4, 5, 6, 7, 11))
        water[fill] = scl[fill] == 6
        known |= fill
    from scipy import ndimage
    return ndimage.binary_erosion(water, iterations=2) & known


def _grid() -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    lon = C.BBOX[0] + (np.arange(W) + 0.5) * (C.BBOX[2] - C.BBOX[0]) / W
    lat = C.BBOX[3] - (np.arange(H) + 0.5) * (C.BBOX[3] - C.BBOX[1]) / H
    LON, LAT = np.meshgrid(lon, lat)
    water = water_mask()
    in_basin = shapely.intersects_xy(geo.SEA.buffer(0.05), LON, LAT)      # Black Sea + Azov only (no Marmara, lakes)
    offshore = (water & in_basin) if water is not None else shapely.intersects_xy(geo.SEA.buffer(-0.04), LON, LAT)
    return LAT, LON, offshore


def load(cfg: RunConfig) -> pd.DataFrame:
    """Cell x day RFI table: date, h3_res4, sea_px, rfi_px, rfi_frac, rfi (bool)."""
    cache = RawCache(SOURCE)
    days, stack = [], []
    for day in cfg.days_in_window():
        key = f"{day:%Y-%m-%d}.tif.gz"
        if cache.has(key):
            a = np.asarray(tifffile.imread(io.BytesIO(gzip.decompress(cache.read_bytes(key)))))
            days.append(day)
            stack.append(a)
    if not stack:
        return pd.DataFrame(columns=["date", "h3_res4", "sea_px", "rfi_px", "rfi_frac", "rfi"])
    cube = np.stack(stack)                                     # (days, H, W) uint8, 0 = no data
    LAT, LON, offshore = _grid()
    observed = cube > 0
    bright = cube >= int((VH_RFI_DB + 40) * 5)
    n_obs = observed.sum(0)
    always_bright = (bright.sum(0) >= 0.9 * np.maximum(n_obs, 1)) & (n_obs >= 10)   # land / fixed structures
    valid = offshore & ~always_bright
    rows, cols = np.nonzero(valid)
    cells = np.array([geo.cell_of(la, lo) for la, lo in zip(LAT[rows, cols], LON[rows, cols])])
    universe = set(geo.h3_universe())
    keep = np.array([c in universe for c in cells])
    rows, cols, cells = rows[keep], cols[keep], cells[keep]
    codes, inv = np.unique(cells, return_inverse=True)
    out = []
    for i, day in enumerate(days):
        obs = observed[i, rows, cols]
        if not obs.any():
            continue
        sea_px = np.bincount(inv, weights=obs, minlength=len(codes))
        rfi_px = np.bincount(inv, weights=obs & bright[i, rows, cols], minlength=len(codes))
        m = sea_px >= 20                                        # >= 20 km2 of offshore sea seen that day
        out.append(pd.DataFrame({"date": f"{day:%Y-%m-%d}", "h3_res4": codes[m], "sea_px": sea_px[m].astype(int),
                                 "rfi_px": rfi_px[m].astype(int)}))
    df = pd.concat(out, ignore_index=True)
    df["rfi_frac"] = (df["rfi_px"] / df["sea_px"]).round(4)
    df["rfi"] = df["rfi_frac"] >= CELL_RFI_FRAC
    df["named_zone"] = df["h3_res4"].map(geo.cell_zone)
    return df


def cell_metrics(rfi: pd.DataFrame) -> pd.DataFrame:
    g = rfi.groupby("h3_res4")
    m = pd.DataFrame({"rfi_observed_days": g.size(), "rfi_days": g["rfi"].sum(), "rfi_mean_frac": g["rfi_frac"].mean().round(4)})
    m["rfi_rate"] = (m["rfi_days"] / m["rfi_observed_days"]).round(4)
    return m.reset_index()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--days", type=int, default=365)
    ap.add_argument("--end-date", help="YYYY-MM-DD exclusive (default today)")
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)-7s %(name)s: %(message)s", datefmt="%H:%M:%S")
    end = datetime.strptime(args.end_date, "%Y-%m-%d").replace(tzinfo=timezone.utc) if args.end_date else C.utc_midnight()
    cfg = RunConfig(days=args.days, end=end)
    print(fetch(cfg))
    df = load(cfg)
    df.to_parquet(C.PROCESSED_DIR / "s1_rfi_cell_daily.parquet", index=False)
    z = df.groupby("named_zone").agg(cell_days=("rfi", "size"), rfi_cell_days=("rfi", "sum"))
    z["rfi_pct"] = (100 * z.rfi_cell_days / z.cell_days).round(1)
    print(z.sort_values("rfi_pct", ascending=False).to_string())


if __name__ == "__main__":
    main()
