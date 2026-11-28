"""Scan new Sentinel-1 passes for vessels and flag the ones without AIS ("dark" candidates).

For each target point (default: the top H3 hotspots) every Sentinel-1 IW pass in the date range is fetched
as a 1024 x 1024 px tile (10.24 km, 10 m/px, UTM), the detector runs over 256 px windows, detections are
converted to lat/lon (land pixels from a Sentinel-2 SCL water mask are blanked first, so quays and buildings are
never counted) and matched against GFW hourly AIS presence (4Wings `public-global-presence`, 0.01 deg):
a vessel with no AIS presence within +-0.015 deg and +-1 h of the acquisition is a dark candidate.

Detector: the YOLO11 model trained on Kaggle (`models/blacksea_vessel_yolo11s.onnx`, ONNX Runtime) or,
until it exists / with `--detector cfar`, the calibrated CFAR baseline (same geometry and AIS logic).

    python -m src.cv.detect --top-hotspots 10 --days 14             # ~5 PU per tile and pass
"""
from __future__ import annotations

import argparse
import logging
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd
from PIL import Image
from scipy import ndimage
from pyproj import Transformer
from shapely.geometry import box, mapping

from src import config as C
from src import geo
from src.cv.build_dataset import VALID_VV_MEDIAN_DB, _targets, _to_uint8
from src.imagery.cdse_process import CDSEAuth, SentinelHub, chip_geometry, group_passes
from src.net import HttpClient

log = logging.getLogger(__name__)
MODEL = C.ROOT / "models" / "blacksea_vessel_yolo11s.onnx"
TILE_PX, WIN_PX, IMGSZ = 1024, 256, 512
RFI_SEA_MEDIAN_DB = -5.0          # open-sea VV median above this = blinded by radio-frequency interference (jammers /
                                  # military radars), e.g. Kerch Strait passes at +0.2 / +5.8 dB; no detection possible
REPORT_URL = "https://gateway.api.globalfishingwatch.org/v3/4wings/report"


class YoloOnnx:
    """YOLO11 single-class ONNX export: input (1, 3, 512, 512) in [0, 1]; output (1, 5, N) = cx, cy, w, h, score."""

    def __init__(self, path=MODEL, conf: float = 0.25, iou: float = 0.5) -> None:
        import onnxruntime as ort
        self.sess = ort.InferenceSession(str(path), providers=["CPUExecutionProvider"])
        self.inp, self.conf, self.iou = self.sess.get_inputs()[0].name, conf, iou

    def __call__(self, rgb: np.ndarray) -> np.ndarray:
        """rgb (256, 256, 3) uint8 -> boxes (n, 5) = x0, y0, x1, y1, score in window pixels."""
        x = np.asarray(Image.fromarray(rgb).resize((IMGSZ, IMGSZ), Image.BILINEAR), np.float32) / 255.0
        pred = self.sess.run(None, {self.inp: x.transpose(2, 0, 1)[None]})[0][0].T       # (N, 5)
        pred = pred[pred[:, 4] >= self.conf]
        if not len(pred):
            return np.zeros((0, 5), np.float32)
        cx, cy, w, h, s = pred.T
        boxes = np.stack([cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2, s], axis=1)
        boxes[:, :4] *= WIN_PX / IMGSZ               # 512 px network input -> 256 px window
        return boxes[_nms(boxes, self.iou)]


class CfarBaseline:
    """Calibrated CFAR + hysteresis targets (peak >= 15 dB above the sea) - no training needed."""

    def __call__(self, rgb: np.ndarray, s1: np.ndarray) -> np.ndarray:
        _, objs, peaks = _targets(s1, sea_bg_db=0.0)
        out = [(sl[1].start, sl[0].start, sl[1].stop, sl[0].stop, min(1.0, p / 30)) for sl, p in zip(objs, peaks)
               if sl is not None and p >= 15.0]
        return np.array(out, np.float32).reshape(-1, 5)


def _nms(b: np.ndarray, thr: float) -> list[int]:
    order, keep = np.argsort(-b[:, 4]), []
    while len(order):
        i, rest = order[0], order[1:]
        keep.append(int(i))
        xx0, yy0 = np.maximum(b[i, 0], b[rest, 0]), np.maximum(b[i, 1], b[rest, 1])
        xx1, yy1 = np.minimum(b[i, 2], b[rest, 2]), np.minimum(b[i, 3], b[rest, 3])
        inter = np.clip(xx1 - xx0, 0, None) * np.clip(yy1 - yy0, 0, None)
        area = lambda k: (b[k, 2] - b[k, 0]) * (b[k, 3] - b[k, 1])  # noqa: E731
        order = rest[inter / (area(i) + area(rest) - inter + 1e-9) < thr]
    return keep


def _detect_tile(s1: np.ndarray, detector) -> list[tuple[float, float, float, float]]:
    """Slide over 256 px windows (stride 224) -> (row_px, col_px, length_px, score) in tile pixels.

    Windows overlap by 32 px, so a long ship on a seam can be found twice as two partial boxes. Boxes are merged
    at tile level: NMS (IoU >= 0.2) and suppression of any box whose centre lies inside an already kept box."""
    boxes = []
    for r0 in range(0, TILE_PX - WIN_PX + 1, 224):
        for c0 in range(0, TILE_PX - WIN_PX + 1, 224):
            win = s1[:, r0:r0 + WIN_PX, c0:c0 + WIN_PX]
            if np.isnan(win[0]).mean() > 0.5:
                continue
            rgb = _to_uint8(win)
            found = detector(rgb, win) if isinstance(detector, CfarBaseline) else detector(rgb)
            for x0, y0, x1, y1, sc in found:
                boxes.append((c0 + x0, r0 + y0, c0 + x1, r0 + y1, float(sc)))
    if not boxes:
        return []
    b = np.array(boxes, np.float32)
    kept: list[np.ndarray] = []
    for i in _nms(b, 0.2):
        cx, cy = (b[i, 0] + b[i, 2]) / 2, (b[i, 1] + b[i, 3]) / 2
        if any(k[0] - 2 <= cx <= k[2] + 2 and k[1] - 2 <= cy <= k[3] + 2 for k in kept):
            continue
        kept.append(b[i])
    return [((k[1] + k[3]) / 2, (k[0] + k[2]) / 2, float(max(k[2] - k[0], k[3] - k[1])), float(k[4])) for k in kept]


def _ais_presence(client: HttpClient, bbox_wgs: list[float], day: datetime) -> pd.DataFrame:
    params = {"spatial-resolution": "HIGH", "temporal-resolution": "HOURLY", "datasets[0]": "public-global-presence:latest",
              "date-range": f"{day - timedelta(days=1):%Y-%m-%d},{day + timedelta(days=1):%Y-%m-%d}",   # +-1 h may cross midnight
              "format": "JSON"}
    body = {"geojson": {"type": "Feature", "properties": {}, "geometry": mapping(box(*bbox_wgs))}}
    resp = client.request("POST", REPORT_URL, params=params, json=body)
    if resp.status_code not in (200, 201):
        log.warning("AIS presence: HTTP %s %s", resp.status_code, resp.text[:160])
        return pd.DataFrame(columns=["hour", "lat", "lon"])
    rows = [x for e in resp.json().get("entries") or [] for v in e.values() for x in (v if isinstance(v, list) else [])]
    df = pd.DataFrame(rows, columns=["date", "lat", "lon", "hours", "vesselIDs"])
    df["hour"] = pd.to_datetime(df["date"], utc=True)
    return df


def scan(points: list[tuple[str, float, float]], start: datetime, end: datetime, detector,
         tiles_log: list | None = None) -> pd.DataFrame:
    """Detections (one row per vessel). `tiles_log`, if given, receives one dict per tile-pass with its status
    (`ok` | `rfi_suspected` | `no_data`) so "0 vessels" is never confused with "image unusable"."""
    sh = SentinelHub(CDSEAuth(C.secret("CDSE_CLIENT_ID"), C.secret("CDSE_CLIENT_SECRET")))
    gfw = HttpClient("gfw4w", min_interval=3.0, max_retries=4, backoff_base=10, timeout=300,
                     headers={"Authorization": f"Bearer {C.secret('GFW_API_TOKEN')}"}) if C.secret("GFW_API_TOKEN") else None
    rows = []
    for name, lat, lon in points:
        epsg, bbox, wbox = chip_geometry(lat, lon, TILE_PX)
        inv = Transformer.from_crs(epsg, 4326, always_xy=True)
        land = ndimage.binary_dilation(sh.land_mask(lat, lon, TILE_PX, end), iterations=3)   # +30 m margin
        log.info("%s: land share in tile %.0f%%", name, 100 * land.mean())
        for acq in group_passes(sh.search("s1", wbox, start, end)):   # one entry per pass, not per GRD slice
            arr = sh.process("s1", lat, lon, acq, size_px=TILE_PX)      # exactly this pass (+-5 min)
            log_row = {"target": name, "acq_utc": acq.strftime("%Y-%m-%dT%H:%M:%SZ"), "land_share": round(float(land.mean()), 3)}
            if arr is None or (arr[3] > 0.5).mean() < 0.5:
                if tiles_log is not None:
                    tiles_log.append({**log_row, "status": "no_data", "vessels": 0})
                continue
            s1 = arr[:3].copy()
            s1[:, land] = np.nan                     # land is blacked out: quays/buildings are not vessels
            sea_vv = float(np.nanmedian(s1[0])) if np.isfinite(s1[0]).any() else float("nan")
            # Share of sea at the noise floor (thermal-noise removal clips very calm water to ~-50 dB). Patches of it are
            # normal; a tile at the floor almost everywhere is a degenerate acquisition with no sea to judge against.
            floor = float(np.nanmean(s1[0][~land] < VALID_VV_MEDIAN_DB[0])) if (~land).any() else 1.0
            log_row.update(valid_share=round(float((arr[3] > 0.5).mean()), 3), sea_floor_share=round(floor, 3),
                           sea_vv_median_db=round(sea_vv, 2))
            if floor > 0.9:
                log.warning("%s %s: %.0f%% of sea at the noise floor -> degenerate pass skipped", name, log_row["acq_utc"], 100 * floor)
                if tiles_log is not None:
                    tiles_log.append({**log_row, "status": "no_data", "vessels": 0})
                continue
            if sea_vv > RFI_SEA_MEDIAN_DB:
                log.warning("%s %s: sea VV median %.1f dB -> RFI suspected, pass skipped", name, log_row["acq_utc"], sea_vv)
                if tiles_log is not None:
                    tiles_log.append({**log_row, "status": "rfi_suspected", "vessels": 0})
                continue
            dets = [d for d in _detect_tile(s1, detector)
                    if not land[min(int(d[0]), TILE_PX - 1), min(int(d[1]), TILE_PX - 1)]]
            ais = _ais_presence(gfw, wbox, acq) if gfw and dets else pd.DataFrame(columns=["hour", "lat", "lon"])
            near_hour = ais[(ais["hour"] - pd.Timestamp(acq)).abs() <= pd.Timedelta(hours=1)] if len(ais) else ais
            if tiles_log is not None:
                tiles_log.append({**log_row, "status": "ok", "vessels": len(dets)})
            for r_px, c_px, length_px, score in dets:
                dlon, dlat = inv.transform(bbox[0] + c_px * C.CHIP_RES_M, bbox[3] - r_px * C.CHIP_RES_M)
                close = ((near_hour["lat"] - dlat).abs() <= 0.015) & ((near_hour["lon"] - dlon).abs() <= 0.015)
                matched = bool(close.any())
                rows.append({"target": name, "acq_utc": acq.strftime("%Y-%m-%dT%H:%M:%SZ"), "lat": round(dlat, 5),
                             "lon": round(dlon, 5), "h3_res4": geo.cell_of(dlat, dlon), "named_zone": geo.zone_of_point(dlat, dlon),
                             "length_m_est": round(length_px * C.CHIP_RES_M), "score": round(score, 3),
                             "ais_checked": gfw is not None, "ais_matched": matched})
        log.info("scan %s: %d detections so far (%d Process calls)", name, len(rows), sh.process_calls)
    return pd.DataFrame(rows)


def group_objects(det: pd.DataFrame, tiles: pd.DataFrame, radius_m: float = 60.0) -> pd.DataFrame:
    """Link detections of the same object across passes: within one target, detections <= radius_m apart share an
    `object_id`. `persistent` = the object sits at the same spot in >= half of the usable passes (min 3) on >= 3 days:
    a ship moored all week or a fixed structure (pier, floating boom) - radar alone cannot tell them apart."""
    if det.empty:
        return det.assign(object_id=pd.Series(dtype=int), persistent=pd.Series(dtype=bool))
    out = []
    for name, g in det.groupby("target", sort=False):
        g = g.copy()
        lat0 = np.radians(g["lat"].mean())
        xy = np.c_[g["lat"] * 111_320.0, g["lon"] * 111_320.0 * np.cos(lat0)]
        lab = -np.ones(len(g), int)
        k = 0
        for i in range(len(g)):
            if lab[i] < 0:
                near = np.where(np.hypot(*(xy - xy[i]).T) <= radius_m)[0]
                lab[near[lab[near] < 0]] = k
                k += 1
        g["object_id"] = lab
        n_ok = int(((tiles["target"] == name) & (tiles["status"] == "ok")).sum()) if len(tiles) else 0
        per = g.groupby("object_id")["acq_utc"].agg(passes="nunique", days=lambda s: s.str[:10].nunique())
        steady = per.index[(per["passes"] >= max(3, -(-n_ok // 2))) & (per["days"] >= 3)]
        g["persistent"] = g["object_id"].isin(steady)
        out.append(g)
    return pd.concat(out)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--top-hotspots", type=int, default=10)
    ap.add_argument("--days", type=int, default=14)
    ap.add_argument("--end-date", help="YYYY-MM-DD exclusive (default today)")
    ap.add_argument("--detector", choices=("auto", "yolo", "cfar"), default="auto")
    ap.add_argument("--conf", type=float, default=0.35, help="YOLO score threshold")
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)-7s %(name)s: %(message)s", datefmt="%H:%M:%S")
    end = datetime.strptime(args.end_date, "%Y-%m-%d").replace(tzinfo=timezone.utc) if args.end_date else C.utc_midnight()
    use_yolo = args.detector == "yolo" or (args.detector == "auto" and MODEL.exists())
    detector = YoloOnnx(conf=args.conf) if use_yolo else CfarBaseline()
    hs = pd.read_csv(C.OUTPUTS_DIR / "h3_hotspots.csv").head(args.top_hotspots)
    points = [(f"#{r.rank} {r.nearest_landmark}", r.centroid_lat, r.centroid_lon) for r in hs.itertuples()]
    tiles: list = []
    df = scan(points, end - timedelta(days=args.days), end, detector, tiles)
    df = group_objects(df, pd.DataFrame(tiles))
    out = C.OUTPUTS_DIR / "sar_vessel_scan.csv"
    df.to_csv(out, index=False)
    pd.DataFrame(tiles).to_csv(C.OUTPUTS_DIR / "sar_scan_tiles.csv", index=False)
    print(f"detector: {'YOLO11 (ONNX)' if use_yolo else 'CFAR baseline'} | {len(df)} vessels -> {out}")
    if len(df):
        print(df.groupby("target").agg(detections=("lat", "size"), objects=("object_id", "nunique"),
                                       no_ais=("ais_matched", lambda s: int((~s).sum())), passes=("acq_utc", "nunique"),
                                       persistent_objects=("object_id", lambda s: s[df.loc[s.index, "persistent"]].nunique())).to_string())


if __name__ == "__main__":
    main()
