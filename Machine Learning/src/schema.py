"""Unified corpus schema, controlled vocabularies and deterministic ids."""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

SOURCES = (
    "gdelt_doc", "gdelt_geo", "gdelt_events", "gpsjam", "navarea_iii", "nga_asam",
    "gfw_gap", "gfw_encounter", "gfw_loitering", "acled",
)
GDELT_FAMILY = frozenset({"gdelt_doc", "gdelt_geo", "gdelt_events"})
THREAT_CATEGORIES = (
    "uav_usv_drone", "vessel_attack", "sea_mine", "gnss_interference", "dark_vessel_ais",
    "smuggling_illicit", "border_infra_anomaly", "terrorism_sabotage", "other",
)
GEO_PRECISIONS = ("exact", "port_level", "zone_centroid", "h3_cell")
CONFIDENCES = ("high", "medium", "low")

CORPUS_COLUMNS = [
    "incident_id", "source", "timestamp_utc", "lat", "lon", "geo_precision", "h3_res4",
    "named_zone", "threat_category", "title", "summary", "source_url", "confidence",
    "mention_count", "raw_metadata",
]


def sha256_id(*parts: object) -> str:
    """Deterministic id: identical inputs always hash to the same incident_id (idempotent re-runs)."""
    return hashlib.sha256("|".join(str(p) for p in parts).encode("utf-8")).hexdigest()


@dataclass
class RawRecord:
    """Source-specific record handed from an ingest adapter to `transform.normalize`.

    Adapters fill what the source provides; normalisation resolves geography (bbox, marine mask,
    named zone, H3), threat category, confidence and the deterministic id.
    """
    source: str
    native_id: str
    timestamp: datetime | str | None
    title: str = ""
    summary: str = ""
    source_url: str | None = None
    lat: float | None = None
    lon: float | None = None
    geo_precision: str | None = None
    h3_cell: str | None = None              # set for cell-level sources (GPSJam)
    text: str = ""                          # extra free text for geocoding / classification
    confidence: str = "medium"
    threat_hint: str | None = None          # forces the category (e.g. GFW gaps, GPSJam)
    default_category: str = "other"         # used when no keyword rule fires
    mention_count: int = 1
    raw_metadata: dict[str, Any] = field(default_factory=dict)
