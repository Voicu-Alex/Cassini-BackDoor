"""NGA MSI Anti-Shipping Activity Messages (official hostile/criminal acts against vessels).

`GET https://msi.nga.mil/api/publications/asam?output=json&minOccurDate=..&maxOccurDate=..`
returns `{"asam": [{reference, date, latitude, longitude, position, navArea, subreg, hostility,
victim, description}]}`; the bbox filter is applied client-side (the API has no spatial filter).
msi.nga.mil frequently answers 503 from outside the US; the adapter retries with backoff, records the
failure in run_status.json and the pipeline continues. Black Sea ASAMs are rare - zero is plausible.
"""
from __future__ import annotations

import logging
from typing import Iterator

from src import config as C
from src import gazetteer
from src.config import RunConfig
from src.net import FetchError, HttpClient, RawCache
from src.schema import RawRecord

log = logging.getLogger(__name__)
SOURCE = "nga_asam"


def fetch(cfg: RunConfig) -> dict:
    cache = RawCache(SOURCE)
    key = f"asam_{cfg.start:%Y%m%d}_{cfg.end:%Y%m%d}.json"
    if cache.has(key):
        return {"status": "cached"}
    client = HttpClient(SOURCE, min_interval=1.0, max_retries=3, backoff_base=5, timeout=90,
                        headers={"Accept": "application/json"})
    params = {"output": "json", "sortBy": "date", "sortOrder": "desc",
              "minOccurDate": f"{cfg.start:%Y-%m-%d}", "maxOccurDate": f"{cfg.end:%Y-%m-%d}"}
    try:
        resp = client.request("GET", C.NGA_ASAM_URL, params=params)
    except FetchError as exc:
        log.warning("NGA ASAM unavailable: %s (pipeline continues without it)", exc)
        return {"status": "unavailable", "error": str(exc)[:200]}
    if resp.status_code != 200 or "json" not in resp.headers.get("content-type", ""):
        log.warning("NGA ASAM: HTTP %s %s", resp.status_code, resp.headers.get("content-type"))
        return {"status": "unavailable", "http_status": resp.status_code}
    data = resp.json()
    cache.write_json(key, data)
    return {"status": "ok", "records": len(data.get("asam") or [])}


def _coord(value, fallback_text: str | None) -> tuple[float | None, float | None]:
    lat, lon = value
    try:
        return float(lat), float(lon)
    except (TypeError, ValueError):
        pts = gazetteer.parse_coordinates(fallback_text)
        return pts[0] if pts else (None, None)


def load(cfg: RunConfig) -> Iterator[RawRecord]:
    for path in RawCache(SOURCE).keys("asam_*.json"):
        for a in (RawCache(SOURCE).read_json(path.name).get("asam") or []):
            lat, lon = _coord((a.get("latitude"), a.get("longitude")), a.get("position"))
            ref = a.get("reference") or f"{a.get('date')}|{lat}|{lon}"
            desc = a.get("description") or ""
            yield RawRecord(
                source=SOURCE, native_id=ref, timestamp=a.get("date") or a.get("occurrenceDate"),
                title=f"ASAM {ref}: {a.get('hostility') or 'hostile act'} vs {a.get('victim') or 'vessel'}",
                summary=desc[:1500], source_url="https://msi.nga.mil/Piracy", lat=lat, lon=lon,
                geo_precision="exact" if lat is not None else None, text=desc, confidence="high",
                default_category="vessel_attack",
                raw_metadata={"reference": ref, "navArea": a.get("navArea"), "subreg": a.get("subreg"),
                              "hostility": a.get("hostility"), "victim": a.get("victim")},
            )
