"""Tier 3 sampler: weakly-labelled positives, matched negatives, leakage-free splits, chip extraction.

Positives (label 1): top high-confidence geolocated incidents (exact/port-level; maritime threat
categories; max 2 per H3 cell) + top hotspot H3 centroids, up to --max-pos-chips (75 % / 25 %).
Each positive is a bi-temporal pair: `before` = quiet temporal baseline 30-60 d earlier (60-90 d if
the first window is not incident-free), `after` = nearest S1 pass within +-6 d of the event.
Negatives (label 0), --neg-ratio per positive, alternating:
  temporal_baseline      same AOI, both chips from quiet windows (before the positive's baseline)
  spatial_hard_negative  an incident-free cell (and ring-1) with the same surface class
                         (open_sea | coastal_border), same time windows as the positive
Task: open_sea -> `sar_maritime_anomaly` (S1 only); coastal_border -> `bitemporal_border_change` (S1+S2).
S2 chips are kept only when the SCL valid-pixel ratio >= 0.80 (nearest qualifying pass within the
window, up to S2_MAX_TRIES requests). Splits: H3 res-3 spatial blocks ordered by median event time ->
70/15/15 train/val/test; negatives inherit their positive's split and spatial negatives are drawn
only from blocks not used by another split, so no AOI or block leaks across splits.
"""
from __future__ import annotations

import json
import logging
import math
from collections import Counter
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone

import h3
import numpy as np
import pandas as pd

from src import config as C
from src import geo
from src.analyze.stats import incident_weight, incidents_only
from src.imagery import change_detection as cd
from src.imagery.cdse_process import CDSEAuth, SentinelHub, chip_geometry, group_passes
from src.schema import sha256_id

log = logging.getLogger(__name__)
MARITIME = {"uav_usv_drone", "vessel_attack", "sea_mine", "dark_vessel_ais", "smuggling_illicit",
            "border_infra_anomaly", "terrorism_sabotage"}
MANIFEST_COLUMNS = [
    "sample_id", "label", "negative_type", "task_type", "surface_type", "incident_id", "threat_category",
    "h3_res4", "named_zone", "lat", "lon", "t_before_utc", "t_after_utc", "s1_before_npy", "s1_after_npy",
    "s2_before_npy", "s2_after_npy", "s2_valid_pixel_ratio", "sar_bright_targets_before",
    "sar_bright_targets_after", "eo_change_score", "quicklook_png", "split",
    # extras
    "pair_group", "quiet_verified", "s1_valid_ratio", "s1_change_score", "s2_change_score", "status",
]


@dataclass
class Spec:
    sample_id: str
    label: int
    negative_type: str
    task_type: str
    surface_type: str
    incident_id: str | None
    threat_category: str | None
    h3_res4: str
    named_zone: str
    lat: float
    lon: float
    t_event: datetime
    before_lo: datetime
    before_hi: datetime
    after_lo: datetime
    after_hi: datetime
    after_target: datetime
    pair_group: str
    split: str = "train"
    quiet_verified: bool | None = None


def _block(cell: str) -> str:
    return h3.cell_to_parent(cell, C.SPLIT_BLOCK_RES)


def _task(surface: str) -> str:
    return "sar_maritime_anomaly" if surface == "open_sea" else "bitemporal_border_change"


class _Quiet:
    """Incident lookup per cell for quiet-window checks (only verifiable inside the corpus window)."""

    def __init__(self, inc: pd.DataFrame, start: datetime, end: datetime) -> None:
        self.by_cell = inc.groupby("h3_res4")["timestamp_utc"].apply(list).to_dict()
        self.start, self.end = start, end

    def check(self, cell: str, lo: datetime, hi: datetime) -> bool | None:
        cells = {cell} | geo.neighbors(cell)
        hits = any(lo <= t.to_pydatetime() < hi for c in cells for t in self.by_cell.get(c, []))
        if hits:
            return False
        return True if lo >= self.start and hi <= self.end else None


def select_positives(corpus: pd.DataFrame, cells: pd.DataFrame, cfg: C.RunConfig) -> list[dict]:
    inc = incidents_only(corpus)
    inc = inc[inc["geo_precision"].isin(["exact", "port_level"]) & inc["threat_category"].isin(MARITIME)
              & inc["h3_res4"].notna()].copy()
    picks: list[dict] = []
    if not inc.empty:
        inc["w"] = incident_weight(inc)
        inc["tier"] = np.select([inc["confidence"].isin(["high", "medium"]), inc["mention_count"] >= 3], [0, 1], 2)
        inc["coarse"] = (inc["geo_precision"] != "exact").astype(int)
        inc = inc.sort_values(["tier", "coarse", "w", "mention_count", "timestamp_utc"],
                              ascending=[True, True, False, False, False])
        per_cell: Counter[str] = Counter()
        n_inc = math.ceil(0.75 * cfg.max_pos_chips)
        for r in inc.itertuples(index=False):
            if per_cell[r.h3_res4] >= 2:
                continue
            per_cell[r.h3_res4] += 1
            picks.append({"incident_id": r.incident_id, "threat_category": r.threat_category, "h3_res4": r.h3_res4,
                          "lat": r.lat, "lon": r.lon, "t": r.timestamp_utc.to_pydatetime()})
            if len(picks) >= n_inc:
                break
    used = {p["h3_res4"] for p in picks}
    for r in cells.sort_values("hotspot_score", ascending=False).itertuples(index=False):
        if len(picks) >= cfg.max_pos_chips:
            break
        if r.h3_res4 in used or r.hotspot_score <= 0:
            continue
        t = r.last_incident_utc.to_pydatetime() if pd.notna(r.last_incident_utc) else cfg.end - timedelta(days=7)
        picks.append({"incident_id": None, "threat_category": r.dominant_threat if isinstance(r.dominant_threat, str)
                      else "gnss_interference", "h3_res4": r.h3_res4, "lat": r.centroid_lat, "lon": r.centroid_lon, "t": t})
        used.add(r.h3_res4)
    return picks


def _block_splits(positives: list[Spec]) -> dict[str, str]:
    if not positives:
        return {}
    df = pd.DataFrame({"block": [_block(p.h3_res4) for p in positives], "t": [p.t_event for p in positives]})
    med = df.groupby("block")["t"].median().sort_values()
    counts = df.groupby("block").size().reindex(med.index)
    cum = (counts.cumsum() / counts.sum()).to_numpy()
    labels = np.where(cum <= 0.70, "train", np.where(cum <= 0.85, "val", "test")).astype(object)
    if len(labels) >= 3:
        if "test" not in labels:
            labels[-1] = "test"
        if "val" not in labels:
            labels[-2] = "val"
    return dict(zip(med.index, labels))


def build_plan(corpus: pd.DataFrame, cells: pd.DataFrame, cfg: C.RunConfig) -> list[Spec]:
    inc = incidents_only(corpus)
    quiet = _Quiet(inc[inc["h3_res4"].notna()], cfg.start, cfg.end)
    d = timedelta
    positives: list[Spec] = []
    for p in select_positives(corpus, cells, cfg):
        t, cell = p["t"], p["h3_res4"]
        surface = geo.surface_type(p["lat"], p["lon"])
        lo_off, hi_off = C.BASELINE_OFFSET_DAYS
        q = quiet.check(cell, t - d(days=hi_off), t - d(days=lo_off))
        if q is False:
            lo_off, hi_off = hi_off, hi_off + (hi_off - lo_off)
            q = quiet.check(cell, t - d(days=hi_off), t - d(days=lo_off))
        sid = sha256_id("pos", p["incident_id"] or cell, t.isoformat())[:16]
        positives.append(Spec(sid, 1, "none", _task(surface), surface, p["incident_id"], p["threat_category"], cell,
                              geo.cell_zone(cell), p["lat"], p["lon"], t, t - d(days=hi_off), t - d(days=lo_off),
                              t - d(days=C.S1_EVENT_SEARCH_DAYS), t + d(days=C.S1_EVENT_SEARCH_DAYS), t, sid,
                              quiet_verified=q))
    block_split = _block_splits(positives)
    for s in positives:
        s.split = block_split[_block(s.h3_res4)]

    busy = set(inc["h3_res4"].dropna())
    quiet_cells = [c for c in geo.h3_universe() if c not in busy and not (geo.neighbors(c) & busy)]
    candidates: dict[str, list[tuple[str, float, float]]] = {"open_sea": [], "coastal_border": []}
    for c in quiet_cells:
        lat, lon = geo.cell_center(c)
        if geo.surface_type(lat, lon) == "open_sea":
            candidates["open_sea"].append((c, lat, lon))
        elif geo.dist_to_coast_km(lat, lon) <= C.COASTAL_CELL_MAX_KM:
            clat, clon = geo.nearest_coast_point(lat, lon)
            snapped = geo.cell_of(clat, clon)
            if snapped in quiet_cells and geo.in_scope(clat, clon):
                candidates["coastal_border"].append((snapped, round(clat, 5), round(clon, 5)))

    rng = np.random.default_rng(cfg.seed)
    negatives: list[Spec] = []
    used_neg: set[str] = set()
    neg_counter = 0
    for i, pos in enumerate(positives):
        k = int(math.floor((i + 1) * cfg.neg_ratio) - math.floor(i * cfg.neg_ratio))
        for _ in range(k):
            kind = ("spatial_hard_negative", "temporal_baseline")[neg_counter % 2]
            neg_counter += 1
            span = pos.before_hi - pos.before_lo
            if kind == "temporal_baseline":
                lo, hi = pos.before_lo - span, pos.before_lo
                sid = sha256_id("tneg", pos.sample_id)[:16]
                negatives.append(Spec(sid, 0, kind, pos.task_type, pos.surface_type, None, None, pos.h3_res4,
                                      pos.named_zone, pos.lat, pos.lon, pos.t_event, lo, hi, pos.before_lo,
                                      pos.before_hi, pos.before_lo + span / 2, pos.sample_id, pos.split,
                                      quiet.check(pos.h3_res4, lo, pos.before_hi)))
                continue
            pool = [c for c in candidates[pos.surface_type] if c[0] not in used_neg
                    and block_split.get(_block(c[0]), pos.split) == pos.split]
            same_zone = [c for c in pool if geo.cell_zone(c[0]) == pos.named_zone]
            pool = same_zone or pool
            if not pool:
                log.info("no spatial hard negative available for %s (%s)", pos.sample_id, pos.surface_type)
                continue
            cell, lat, lon = pool[int(rng.integers(len(pool)))]
            used_neg.add(cell)
            sid = sha256_id("sneg", pos.sample_id, cell)[:16]
            negatives.append(Spec(sid, 0, kind, pos.task_type, pos.surface_type, None, None, cell, geo.cell_zone(cell),
                                  lat, lon, pos.t_event, pos.before_lo, pos.before_hi, pos.after_lo, pos.after_hi,
                                  pos.after_target, pos.sample_id, pos.split, True))
    return positives + negatives


# ------------------------------------------------------------------ extraction
def _dt(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def _s1_chip(sh: SentinelHub, s: Spec, lo: datetime, hi: datetime, target: datetime):
    _, _, wbox = chip_geometry(s.lat, s.lon)
    hi = min(hi, datetime.now(timezone.utc))
    for t in sorted(group_passes(sh.search("s1", wbox, lo, hi)), key=lambda t: abs(t - target))[:3]:
        arr = sh.process("s1", s.lat, s.lon, t)                     # exactly this pass
        if arr is not None and (arr[3] > 0.5).mean() >= 0.5:
            return arr[:3].copy(), t, float((arr[3] > 0.5).mean())
    return None, None, 0.0


def _s2_chip(sh: SentinelHub, s: Spec, lo: datetime, hi: datetime, target: datetime):
    _, _, wbox = chip_geometry(s.lat, s.lon)
    hi = min(hi, datetime.now(timezone.utc))
    feats = sh.search("s2", wbox, lo, hi, max_cloud=C.S2_SCENE_MAX_CLOUD)
    days, best = [], 0.0
    for f in sorted(feats, key=lambda f: abs(_dt(f["datetime"]) - target)):
        day = _dt(f["datetime"]).date()
        if day not in [d.date() for d in days]:
            days.append(_dt(f["datetime"]))
    for t in days[:C.S2_MAX_TRIES]:
        arr = sh.process("s2", s.lat, s.lon, t)
        if arr is None:
            continue
        tensor = arr[:7].copy()
        tensor[6] = np.where(arr[7] > 0.5, arr[6], 0.0)
        ratio = cd.valid_ratio(cd.s2_valid(tensor))
        best = max(best, ratio)
        if ratio >= C.S2_MIN_VALID_RATIO:
            return tensor, t, ratio
    return None, None, best


def _save(arr: np.ndarray | None, sensor: str, sid: str, role: str) -> str | None:
    if arr is None:
        return None
    path = C.CHIPS_DIR / sensor / sid / f"{role}.npy"
    path.parent.mkdir(parents=True, exist_ok=True)
    np.save(path, arr.astype(np.float32))
    return str(path.relative_to(C.ROOT))


def extract(specs: list[Spec], sh: SentinelHub) -> pd.DataFrame:
    rows = []
    s2_window = timedelta(days=C.S2_FALLBACK_DAYS)
    for n, s in enumerate(specs, 1):
        row = {k: v for k, v in asdict(s).items() if k in MANIFEST_COLUMNS}
        b1, tb, vb = _s1_chip(sh, s, s.before_lo, s.before_hi, s.before_lo + (s.before_hi - s.before_lo) / 2)
        a1, ta, va = _s1_chip(sh, s, s.after_lo, s.after_hi, s.after_target)
        if b1 is None or a1 is None:
            rows.append({**row, "status": "no_s1_acquisition"})
            continue
        n_b, m_b = cd.cfar_bright_targets(b1)
        n_a, m_a = cd.cfar_bright_targets(a1)
        s1c = cd.s1_change_score(b1, a1)
        b2 = a2 = None
        s2_ratio, s2c = np.nan, np.nan
        if s.surface_type == "coastal_border":
            mid = s.before_lo + (s.before_hi - s.before_lo) / 2
            b2, _, rb = _s2_chip(sh, s, s.before_lo, s.before_hi, mid)
            a2, _, ra = _s2_chip(sh, s, s.after_target - s2_window, s.after_target + s2_window, s.after_target)
            s2_ratio = min(rb, ra)
            if b2 is not None and a2 is not None:
                s2c = cd.s2_change_score(b2, a2)
            else:
                b2 = a2 = None
        scores = [x for x in (s1c, s2c) if not math.isnan(x)]
        ql = cd.quicklook(C.CHIPS_DIR / "quicklook" / f"{s.sample_id}.png",
                          f"{s.sample_id} | label={s.label} {s.negative_type} | {s.named_zone} | {s.threat_category or '-'}",
                          b1, a1, (m_b, m_a), b2, a2)
        rows.append({**row, "t_before_utc": tb, "t_after_utc": ta,
                     "s1_before_npy": _save(b1, "s1", s.sample_id, "before"),
                     "s1_after_npy": _save(a1, "s1", s.sample_id, "after"),
                     "s2_before_npy": _save(b2, "s2", s.sample_id, "before"),
                     "s2_after_npy": _save(a2, "s2", s.sample_id, "after"),
                     "s2_valid_pixel_ratio": s2_ratio, "sar_bright_targets_before": n_b,
                     "sar_bright_targets_after": n_a, "s1_valid_ratio": min(vb, va), "s1_change_score": s1c,
                     "s2_change_score": s2c, "eo_change_score": float(np.mean(scores)) if scores else np.nan,
                     "quicklook_png": str(ql.relative_to(C.ROOT)), "status": "ok"})
        if n % 10 == 0:
            log.info("imagery: %d/%d samples (%d Process API calls so far)", n, len(specs), sh.process_calls)
    df = pd.DataFrame(rows).reindex(columns=MANIFEST_COLUMNS)
    log.info("imagery: %d Process API calls (~%.0f PU)", sh.process_calls, sh.process_calls * 0.9)
    return df


def rescore(manifest: pd.DataFrame) -> pd.DataFrame:
    """Recompute CFAR / change scores and quick-looks from the saved .npy chips (no API calls)."""
    m = manifest.copy()
    for i, r in m[m["status"] == "ok"].iterrows():
        b1, a1 = np.load(C.ROOT / r["s1_before_npy"]), np.load(C.ROOT / r["s1_after_npy"])
        b2 = np.load(C.ROOT / r["s2_before_npy"]) if isinstance(r["s2_before_npy"], str) else None
        a2 = np.load(C.ROOT / r["s2_after_npy"]) if isinstance(r["s2_after_npy"], str) else None
        (n_b, m_b), (n_a, m_a) = cd.cfar_bright_targets(b1), cd.cfar_bright_targets(a1)
        s1c = cd.s1_change_score(b1, a1)
        s2c = cd.s2_change_score(b2, a2) if b2 is not None and a2 is not None else np.nan
        scores = [x for x in (s1c, s2c) if not math.isnan(x)]
        cd.quicklook(C.ROOT / r["quicklook_png"], f"{r['sample_id']} | label={r['label']} {r['negative_type']} | "
                     f"{r['named_zone']} | {r['threat_category'] or '-'}", b1, a1, (m_b, m_a), b2, a2)
        m.loc[i, ["sar_bright_targets_before", "sar_bright_targets_after", "s1_change_score", "s2_change_score",
                  "eo_change_score"]] = [n_b, n_a, s1c, s2c, float(np.mean(scores)) if scores else np.nan]
    return m


def plan_frame(specs: list[Spec]) -> pd.DataFrame:
    df = pd.DataFrame([asdict(s) for s in specs])
    for col in ("t_event", "before_lo", "before_hi", "after_lo", "after_hi", "after_target"):
        if col in df:
            df[col] = pd.to_datetime(df[col], utc=True)
    return df


def write_manifest(df: pd.DataFrame) -> None:
    C.ML_DIR.mkdir(parents=True, exist_ok=True)
    df.to_parquet(C.ML_DIR / "cv_chips_manifest.parquet", index=False)
    with (C.ML_DIR / "cv_chips_manifest.jsonl").open("w", encoding="utf-8") as fh:
        for rec in df.to_dict("records"):
            fh.write(json.dumps({k: (None if isinstance(v, float) and math.isnan(v) else v) for k, v in rec.items()},
                                default=str) + "\n")


def run(corpus: pd.DataFrame, cells: pd.DataFrame, cfg: C.RunConfig) -> pd.DataFrame | None:
    specs = build_plan(corpus, cells, cfg)
    plan = plan_frame(specs)
    C.ML_DIR.mkdir(parents=True, exist_ok=True)
    plan.to_parquet(C.ML_DIR / "cv_chips_plan.parquet", index=False)
    log.info("imagery plan: %d samples (%d positive) -> data/ml/cv_chips_plan.parquet", len(specs),
             sum(s.label for s in specs))
    if not C.tier3_enabled():
        log.warning("Tier 3 disabled: set CDSE_CLIENT_ID / CDSE_CLIENT_SECRET in .env to extract chips")
        return None
    sh = SentinelHub(CDSEAuth(C.secret("CDSE_CLIENT_ID"), C.secret("CDSE_CLIENT_SECRET")))
    manifest = extract(specs, sh)
    write_manifest(manifest)
    return manifest
