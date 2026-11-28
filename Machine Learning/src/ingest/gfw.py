"""Tier 2 - Global Fishing Watch API v3 Events (enabled when GFW_API_TOKEN is set).

`POST https://gateway.api.globalfishingwatch.org/v3/events?offset=..&limit=..` with a JSON body
{datasets, startDate, endDate (exclusive), geometry (Black Sea GeoJSON polygon), gapIntentionalDisabling}.
The endpoint answers HTTP 201 on success; pages follow `nextOffset`. Mapping to the corpus:
  public-global-gaps-events       -> gfw_gap        -> dark_vessel_ais   (intentional AIS disabling only)
  public-global-encounters-events -> gfw_encounter  -> smuggling_illicit (low confidence, tag `transshipment`;
                                                       routine fishing-fishing pair trawling is dropped)
  public-global-loitering-events  -> gfw_loitering  -> other: cargo/carrier/bunker/tanker/support vessels
                                                       loitering >= 20 km offshore only. A behavioural indicator
                                                       (panel feature + zone column), not counted as an incident.
These are behavioural weak labels, not proof of wrongdoing.
"""
from __future__ import annotations

import logging
from datetime import datetime
from typing import Any, Iterator

from shapely.geometry import mapping

from src import config as C
from src import geo
from src.config import RunConfig
from src.net import FetchError, HttpClient, RawCache
from src.schema import RawRecord

log = logging.getLogger(__name__)
CATEGORY = {"gfw_gap": "dark_vessel_ais", "gfw_encounter": "smuggling_illicit", "gfw_loitering": "other"}
# Calibrated on live Black Sea data (Oct-Nov 2026): 116/128 encounters were fishing-fishing pair trawling and
# 591/808 loitering events were drilling rigs / research vessels, so both are filtered to the suspicious subset.
ENCOUNTER_ROUTINE = frozenset({"fishing-fishing"})
LOITERING_TYPES = frozenset({"cargo", "carrier", "bunker", "tanker", "support"})
LOITERING_MIN_OFFSHORE_KM = 20.0


def _geometry() -> dict[str, Any]:
    return mapping(geo.SEA.simplify(0.05, preserve_topology=True))


def fetch(cfg: RunConfig) -> dict:
    token = C.secret("GFW_API_TOKEN")
    if not token:
        return {"status": "disabled"}
    client = HttpClient("gfw", min_interval=1.0, max_retries=4, backoff_base=4, timeout=120,
                        headers={"Authorization": f"Bearer {token}"})
    summary: dict[str, Any] = {"status": "ok"}
    for source, datasets in C.GFW_DATASETS.items():
        cache = RawCache(source)
        for dataset in datasets:
            body: dict[str, Any] = {"datasets": [dataset], "startDate": f"{cfg.start:%Y-%m-%d}",
                                    "endDate": f"{cfg.end:%Y-%m-%d}", "geometry": _geometry()}
            if source == "gfw_gap":
                body["gapIntentionalDisabling"] = True
            offset, pages, ok = 0, 0, True
            while True:
                key = f"{cfg.start:%Y%m%d}_{cfg.end:%Y%m%d}_o{offset:06d}.json"
                if cache.has(key):
                    data = cache.read_json(key)
                else:
                    try:
                        resp = client.request("POST", C.GFW_EVENTS_URL, json=body,
                                              params={"offset": offset, "limit": C.GFW_PAGE_LIMIT})
                    except FetchError as exc:
                        log.warning("GFW %s failed: %s", dataset, exc)
                        ok = False
                        break
                    if resp.status_code in (400, 404, 422) and dataset != datasets[-1]:
                        log.info("GFW dataset %s rejected (HTTP %s); trying alias", dataset, resp.status_code)
                        ok = False
                        break
                    if resp.status_code not in (200, 201):        # the POST events endpoint answers 201
                        log.warning("GFW %s: HTTP %s %s", dataset, resp.status_code, resp.text[:200])
                        ok = False
                        break
                    data = resp.json()
                    data["_dataset"] = dataset
                    cache.write_json(key, data)
                pages += 1
                nxt = data.get("nextOffset")
                if not data.get("entries") or nxt is None or int(nxt) <= offset:
                    break
                offset = int(nxt)
            if ok or pages:
                summary[source] = {"dataset": dataset, "pages": pages}
                break
        else:
            summary["status"] = "partial"
    return summary


def _hours(start: str | None, end: str | None) -> float | None:
    try:
        return round((datetime.fromisoformat(end.replace("Z", "+00:00")) -
                      datetime.fromisoformat(start.replace("Z", "+00:00"))).total_seconds() / 3600, 2)
    except (AttributeError, TypeError, ValueError):
        return None


def load(cfg: RunConfig) -> Iterator[RawRecord]:
    for source in C.GFW_DATASETS:
        cache = RawCache(source)
        for path in cache.keys(f"{cfg.start:%Y%m%d}_{cfg.end:%Y%m%d}_o*.json"):
            data = cache.read_json(path.name)
            for e in data.get("entries") or []:
                pos, vessel = e.get("position") or {}, e.get("vessel") or {}
                try:
                    lat, lon = float(pos["lat"]), float(pos["lon"])
                except (KeyError, TypeError, ValueError):
                    continue
                kind = source.split("_", 1)[1]
                sub = e.get(kind) or {}
                duration = sub.get("durationHours") or _hours(e.get("start"), e.get("end"))
                meta = {"gfw_event_id": e.get("id"), "dataset": data.get("_dataset"), "vessel_id": vessel.get("id"),
                        "vessel_name": vessel.get("name"), "ssvid": vessel.get("ssvid"), "flag": vessel.get("flag"),
                        "vessel_type": vessel.get("type"), "start": e.get("start"), "end": e.get("end"),
                        "duration_hours": duration}
                confidence = "high" if source == "gfw_gap" else "medium"
                if source == "gfw_gap":
                    meta.update(gap_duration_hours=duration, gap_distance_km=sub.get("distanceKm"),
                                intentional_disabling=sub.get("intentionalDisabling", True))
                elif source == "gfw_encounter":
                    if sub.get("type") in ENCOUNTER_ROUTINE:
                        continue                  # pair trawling: normal Black Sea fishing practice
                    other = sub.get("vessel") or sub.get("encounteredVessel") or {}
                    risk = bool(sub.get("potentialRisk"))
                    confidence = "medium" if risk else "low"
                    meta.update(encounter_type=sub.get("type"), potential_risk=risk,
                                encountered_vessel_id=other.get("id"), encountered_flag=other.get("flag"),
                                encountered_type=other.get("type"), median_distance_km=sub.get("medianDistanceKilometers"),
                                median_speed_knots=sub.get("medianSpeedKnots"), behaviour="transshipment")
                else:
                    offshore = sub.get("averageDistanceFromShoreKm") or 0
                    if vessel.get("type") not in LOITERING_TYPES or offshore < LOITERING_MIN_OFFSHORE_KM:
                        continue                  # rigs, research, fishing, port anchorages
                    meta.update(loitering_hours=sub.get("totalTimeHours") or duration,
                                avg_speed_knots=sub.get("averageSpeedKnots"), dist_from_shore_km=offshore)
                label = {"gfw_gap": "AIS gap (intentional disabling)", "gfw_encounter": "Vessel encounter",
                         "gfw_loitering": "Loitering"}[source]
                name = vessel.get("name") or vessel.get("ssvid") or "unknown vessel"
                yield RawRecord(
                    source=source, native_id=str(e.get("id")), timestamp=e.get("start"),
                    title=f"{label}: {name} ({vessel.get('flag') or '?'}), {duration or '?'} h",
                    source_url=f"{C.GFW_EVENTS_URL}/{e.get('id')}?dataset={data.get('_dataset')}",
                    lat=lat, lon=lon, geo_precision="exact", confidence=confidence,
                    threat_hint=CATEGORY[source], raw_metadata={k: v for k, v in meta.items() if v is not None},
                )
