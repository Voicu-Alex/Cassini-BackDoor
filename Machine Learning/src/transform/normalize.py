"""RawRecord stream -> unified corpus rows (exact schema in `src.schema.CORPUS_COLUMNS`).

Per record: UTC timestamp + window filter -> geography (explicit coords | H3 cell | gazetteer text
geocode) -> scope check (bbox ∩ marine/coastal mask) -> named zone + H3 res-4 -> threat category
-> deterministic SHA-256 id. Everything dropped or left unmapped is counted per source for the report.
"""
from __future__ import annotations

import json
import math
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

import pandas as pd

from src import geo, gazetteer
from src.config import RunConfig
from src.schema import CORPUS_COLUMNS, RawRecord, sha256_id
from src.transform.classify import classify_threat


def to_utc(value: Any) -> datetime | None:
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    try:
        ts = pd.Timestamp(str(value))
    except (ValueError, TypeError):
        return None
    if pd.isna(ts):
        return None
    ts = ts.tz_localize("UTC") if ts.tzinfo is None else ts.tz_convert("UTC")
    return ts.to_pydatetime()


def normalize(records: Iterable[RawRecord], cfg: RunConfig) -> tuple[pd.DataFrame, dict[str, dict[str, int]]]:
    stats: dict[str, Counter] = defaultdict(Counter)
    rows: dict[str, dict[str, Any]] = {}
    universe = set(geo.h3_universe())
    for r in records:
        st = stats[r.source]
        st["raw"] += 1
        ts = to_utc(r.timestamp)
        if ts is None:
            st["bad_timestamp"] += 1
            continue
        if not (cfg.start <= ts < cfg.end):
            st["out_of_window"] += 1
            continue
        text = " ".join(t for t in (r.title, r.summary, r.text) if t)
        meta = dict(r.raw_metadata)
        lat, lon, precision, cell, zone = r.lat, r.lon, r.geo_precision, None, None
        if r.h3_cell:
            if r.h3_cell not in universe:
                st["out_of_scope"] += 1
                continue
            cell, zone, precision = r.h3_cell, geo.cell_zone(r.h3_cell), "h3_cell"
            lat, lon = geo.cell_center(cell)
        elif lat is not None and lon is not None and not (math.isnan(lat) or math.isnan(lon)):
            if not geo.in_scope(lat, lon):
                st["out_of_scope"] += 1
                continue
            precision = precision or "exact"
        else:
            lat = lon = precision = None
            match = gazetteer.geocode_text(text)
            if match:
                lat, lon, precision = match.lat, match.lon, match.precision
                meta["geocoded_from"] = match.name
                if len(match.candidates) > 1:
                    meta["geocode_candidates"] = list(match.candidates[:6])
            else:
                meta["unmapped_reason"] = "generic_black_sea" if gazetteer.mentions_black_sea(text) else "no_location"
        if lat is not None and lon is not None and cell is None:
            cell, zone = geo.cell_of(lat, lon), geo.zone_of_point(lat, lon)
        category, tags = classify_threat(text, force=r.threat_hint, default=r.default_category)
        if tags:
            meta["threat_tags"] = tags
        st["mapped" if lat is not None else "unmapped"] += 1
        incident_id = sha256_id(r.source, r.native_id)
        rows.setdefault(incident_id, {
            "incident_id": incident_id, "source": r.source, "timestamp_utc": ts,
            "lat": None if lat is None else round(float(lat), 5), "lon": None if lon is None else round(float(lon), 5),
            "geo_precision": precision, "h3_res4": cell, "named_zone": zone, "threat_category": category,
            "title": (r.title or "")[:300], "summary": (r.summary or "")[:2000], "source_url": r.source_url,
            "confidence": r.confidence, "mention_count": int(r.mention_count or 1), "raw_metadata": meta,
        })
    df = pd.DataFrame(list(rows.values()), columns=CORPUS_COLUMNS)
    if not df.empty:
        df["timestamp_utc"] = pd.to_datetime(df["timestamp_utc"], utc=True)
        df = df.sort_values(["timestamp_utc", "incident_id"]).reset_index(drop=True)
    return df, {k: dict(v) for k, v in stats.items()}


# ------------------------------------------------------------------ writers
def _json_safe(value: Any) -> Any:
    if isinstance(value, float) and math.isnan(value):
        return None
    if isinstance(value, pd.Timestamp):
        return value.strftime("%Y-%m-%dT%H:%M:%SZ")
    return value


def write_corpus(df: pd.DataFrame, stem: Path) -> tuple[Path, Path]:
    """JSONL keeps raw_metadata as an object; Parquet stores it as a compact JSON string."""
    stem.parent.mkdir(parents=True, exist_ok=True)
    jsonl, parquet = stem.with_suffix(".jsonl"), stem.with_suffix(".parquet")
    with jsonl.open("w", encoding="utf-8") as fh:
        for rec in df.to_dict("records"):
            fh.write(json.dumps({k: _json_safe(v) for k, v in rec.items()}, ensure_ascii=False, default=str) + "\n")
    out = df.copy()
    out["raw_metadata"] = out["raw_metadata"].map(lambda m: json.dumps(m, ensure_ascii=False, separators=(",", ":"),
                                                                       default=str))
    out.to_parquet(parquet, index=False)
    return jsonl, parquet


def read_corpus(parquet: Path) -> pd.DataFrame:
    df = pd.read_parquet(parquet)
    df["raw_metadata"] = df["raw_metadata"].map(json.loads)
    return df
