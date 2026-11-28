"""Tier 2 - Global Fishing Watch Sentinel-1 SAR vessel detections (4Wings `public-global-sar-presence`).

GFW runs vessel detection on every Sentinel-1 scene and matches each detection with AIS. The 4Wings
report endpoint returns them gridded at 0.01 deg (~1 km) per day, split by `matched='true'` (vessel
broadcasting AIS) and `matched='false'` (no AIS: dark vessel, or a small boat without a transponder).

Uses: (1) Black Sea labels for the computer-vision ship detector (positions + dates of real vessels in
our own sea), (2) dark-vessel density per zone / H3 cell / week. Verified live 2026-11-28: 7,578 matched
and 6,680 unmatched detections in the Black Sea for 2026-10-01..2026-11-24 (~3 days latency).

`POST https://gateway.api.globalfishingwatch.org/v3/4wings/report` with the Black Sea polygon as
`geojson`; GFW allows one active report per user, so requests run sequentially (429 -> backoff).
"""
from __future__ import annotations

import logging
from datetime import timedelta

import pandas as pd

from src import config as C
from src import geo
from src.config import RunConfig
from src.ingest.gfw import _geometry
from src.net import FetchError, HttpClient, RawCache

log = logging.getLogger(__name__)
SOURCE = "gfw_sar"
REPORT_URL = "https://gateway.api.globalfishingwatch.org/v3/4wings/report"
DATASET = "public-global-sar-presence:latest"
CHUNK_DAYS = 31


def fetch(cfg: RunConfig) -> dict:
    token = C.secret("GFW_API_TOKEN")
    if not token:
        return {"status": "disabled"}
    cache = RawCache(SOURCE)
    client = HttpClient(SOURCE, min_interval=3.0, max_retries=5, backoff_base=10, timeout=300,
                        headers={"Authorization": f"Bearer {token}"})
    body = {"geojson": {"type": "Feature", "properties": {}, "geometry": _geometry()}}
    done = failed = 0
    s = cfg.start
    while s < cfg.end:
        e = min(s + timedelta(days=CHUNK_DAYS), cfg.end)
        for flag in ("true", "false"):
            key = f"{s:%Y%m%d}_{e:%Y%m%d}_matched-{flag}.json"
            if cache.has(key):
                continue
            params = {"spatial-resolution": "HIGH", "temporal-resolution": "DAILY", "datasets[0]": DATASET,
                      "date-range": f"{s:%Y-%m-%d},{(e - timedelta(days=1)):%Y-%m-%d}", "format": "JSON",
                      "filters[0]": f"matched='{flag}'"}
            try:
                resp = client.request("POST", REPORT_URL, params=params, json=body)
            except FetchError as exc:
                log.warning("GFW SAR %s failed: %s", key, exc)
                failed += 1
                continue
            if resp.status_code not in (200, 201):
                log.warning("GFW SAR %s: HTTP %s %s", key, resp.status_code, resp.text[:200])
                failed += 1
                continue
            cache.write_json(key, resp.json())
            done += 1
        s = e
    return {"status": "ok" if not failed else "partial", "requests": done, "failed": failed}


def load(cfg: RunConfig) -> pd.DataFrame:
    """One row per (day, 0.01-deg grid cell, matched flag): date, lat, lon, detections, matched, h3_res4, named_zone."""
    cache, frames = RawCache(SOURCE), []
    for path in cache.keys("*_matched-*.json"):
        matched = path.stem.endswith("true")
        data = cache.read_json(path.name)
        rows = [x for entry in data.get("entries") or [] for v in entry.values() for x in (v if isinstance(v, list) else [])]
        if rows:
            frames.append(pd.DataFrame(rows).assign(matched=matched))
    if not frames:
        return pd.DataFrame(columns=["date", "lat", "lon", "detections", "matched", "h3_res4", "named_zone"])
    df = pd.concat(frames, ignore_index=True)
    df["date"] = pd.to_datetime(df["date"], utc=True)
    df = df[(df["date"] >= pd.Timestamp(cfg.start)) & (df["date"] < pd.Timestamp(cfg.end))]
    df = df[[geo.in_scope(la, lo) for la, lo in zip(df["lat"], df["lon"])]].copy()
    df["h3_res4"] = [geo.cell_of(la, lo) for la, lo in zip(df["lat"], df["lon"])]
    df["named_zone"] = [geo.zone_of_point(la, lo) for la, lo in zip(df["lat"], df["lon"])]
    return df[["date", "lat", "lon", "detections", "matched", "h3_res4", "named_zone"]].reset_index(drop=True)
