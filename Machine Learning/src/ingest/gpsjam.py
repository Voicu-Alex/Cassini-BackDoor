"""GPSJam daily GNSS-interference grid (ADS-B NIC/NACp degradation, H3 res 4) - EGNOS/Galileo proxy.

Each daily CSV (`hex,count_good_aircraft,count_bad_aircraft`) lists only hexes where aircraft were
seen. For every analysis cell x day the pipeline therefore distinguishes:
  no_data_day   - GPSJam published no file for that day (or it is missing from the cache)
  suspect_day   - GPSJam's manifest flags the day as suspect (excluded from metrics)
  no_coverage   - file exists but the hex is absent => no aircraft, *unknown* interference
  low_coverage  - fewer than GPSJAM_MIN_AIRCRAFT aircraft => too few to judge
  observed      - enough aircraft; bad_ratio = bad / (good + bad) (0.0 is a real "no jamming")
"""
from __future__ import annotations

import gzip
import io
import logging
from datetime import datetime, timezone
from typing import Iterator

import numpy as np
import pandas as pd

from src import config as C
from src import geo
from src.config import RunConfig
from src.net import FetchError, HttpClient, RawCache
from src.schema import RawRecord

log = logging.getLogger(__name__)
SOURCE = "gpsjam"


def _manifest(cache: RawCache) -> pd.DataFrame:
    if not cache.has("manifest.csv"):
        return pd.DataFrame(columns=["date", "suspect"])
    df = pd.read_csv(io.BytesIO(cache.read_bytes("manifest.csv")))
    df["suspect"] = df["suspect"].astype(str).str.lower().eq("true")
    return df[["date", "suspect"]]


def fetch(cfg: RunConfig) -> dict:
    cache = RawCache(SOURCE)
    client = HttpClient(SOURCE, min_interval=0.5, max_retries=3, backoff_base=3, timeout=60)
    try:
        resp = client.request("GET", C.GPSJAM_MANIFEST_URL)
        if resp.status_code == 200:
            cache.write_bytes("manifest.csv", resp.content)
    except FetchError as exc:
        log.warning("GPSJam manifest unavailable (%s); using cached copy", exc)
    available = set(_manifest(cache)["date"])
    wanted = [f"{d:%Y-%m-%d}" for d in cfg.days_in_window()]
    got = missing = 0
    for day in wanted:
        key = f"{day}-h3_4.csv.gz"
        if cache.has(key):
            got += 1
            continue
        if available and day not in available:
            missing += 1
            continue
        try:
            resp = client.request("GET", C.GPSJAM_DAY_URL.format(day=day))
        except FetchError as exc:
            log.warning("GPSJam %s failed: %s", day, exc)
            missing += 1
            continue
        if resp.status_code != 200:
            missing += 1
            continue
        body = resp.content
        if not body.strip():               # GPSJam serves empty files on some suspect days: do not cache them
            missing += 1
            continue
        cache.write_bytes(key, body if body[:2] == b"\x1f\x8b" else gzip.compress(body))
        got += 1
    log.info("GPSJam: %d/%d days cached (%d unavailable)", got, len(wanted), missing)
    return {"status": "ok" if got else "empty", "days": got, "missing_days": missing}


def _load(cfg: RunConfig) -> tuple[pd.DataFrame, set[str]]:
    """Raw hex-day rows for hexes intersecting the bbox, plus the set of days with a readable file.
    Empty / unparseable files (GPSJam publishes some on suspect days) count as missing days."""
    cache, keep, frames, days = RawCache(SOURCE), geo.bbox_cells(), [], set()
    for d in cfg.days_in_window():
        key = f"{d:%Y-%m-%d}-h3_4.csv.gz"
        if not cache.has(key):
            continue
        try:
            df = pd.read_csv(io.BytesIO(gzip.decompress(cache.read_bytes(key))), dtype={"hex": str})
        except (pd.errors.EmptyDataError, pd.errors.ParserError, OSError, EOFError):
            log.warning("GPSJam %s: empty or unreadable cached file, treated as a missing day", d.date())
            continue
        days.add(f"{d:%Y-%m-%d}")
        df = df[df["hex"].isin(keep)]
        frames.append(pd.DataFrame({"date": f"{d:%Y-%m-%d}", "h3_res4": df["hex"],
                                    "good": df["count_good_aircraft"].astype(int),
                                    "bad": df["count_bad_aircraft"].astype(int)}))
    if not frames:
        return pd.DataFrame(columns=["date", "h3_res4", "good", "bad"]), days
    return pd.concat(frames, ignore_index=True), days


def load_observations(cfg: RunConfig) -> pd.DataFrame:
    """Raw hex-day rows for hexes intersecting the bbox: date, h3_res4, good, bad."""
    return _load(cfg)[0]


def build_hex_daily(cfg: RunConfig) -> pd.DataFrame:
    """Full (analysis cell x day) grid with explicit coverage status."""
    cache = RawCache(SOURCE)
    manifest = _manifest(cache)
    suspect = set(manifest.loc[manifest["suspect"], "date"])
    days = [f"{d:%Y-%m-%d}" for d in cfg.days_in_window()]
    obs, have = _load(cfg)
    grid = pd.MultiIndex.from_product([geo.h3_universe(), days], names=["h3_res4", "date"]).to_frame(index=False)
    grid = grid.merge(obs, on=["h3_res4", "date"], how="left")
    total = grid["good"].fillna(0) + grid["bad"].fillna(0)
    grid["status"] = np.select(
        [~grid["date"].isin(have), grid["date"].isin(suspect), grid["good"].isna(), total < C.GPSJAM_MIN_AIRCRAFT],
        ["no_data_day", "suspect_day", "no_coverage", "low_coverage"], default="observed")
    observed = grid["status"].eq("observed")
    grid["bad_ratio"] = np.where(observed, grid["bad"] / total.where(total > 0), np.nan)
    grid["jammed"] = observed & (grid["bad_ratio"] > C.GPSJAM_JAM_THRESHOLD)
    grid["named_zone"] = grid["h3_res4"].map(geo.cell_zone)
    return grid


def interference_records(hex_daily: pd.DataFrame) -> Iterator[RawRecord]:
    """One corpus record per jammed hex-day (bad_ratio > threshold)."""
    for row in hex_daily[hex_daily["jammed"]].itertuples(index=False):
        total = int(row.good + row.bad)
        lat, lon = geo.cell_center(row.h3_res4)
        yield RawRecord(
            source=SOURCE, native_id=f"{row.h3_res4}|{row.date}",
            timestamp=datetime.strptime(row.date, "%Y-%m-%d").replace(tzinfo=timezone.utc),
            title=f"GNSS interference: {row.bad_ratio:.0%} of {total} aircraft degraded",
            summary=f"GPSJam H3 res-4 cell {row.h3_res4} on {row.date}: {int(row.bad)} bad / {int(row.good)} good aircraft.",
            source_url=f"https://gpsjam.org/?lat={lat:.3f}&lon={lon:.3f}&z=6&date={row.date}",
            h3_cell=row.h3_res4, confidence="high" if total >= 10 else "medium", threat_hint="gnss_interference",
            raw_metadata={"count_good_aircraft": int(row.good), "count_bad_aircraft": int(row.bad),
                          "bad_aircraft_ratio": round(float(row.bad_ratio), 4)},
        )
