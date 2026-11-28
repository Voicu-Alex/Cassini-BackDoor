"""Tier 2 - ACLED API (enabled when ACLED_EMAIL + ACLED_PASSWORD are set).

Authentication uses the current myACLED flow - never the deprecated `key=` query parameter:
  1. OAuth password grant: POST https://acleddata.com/oauth/token
     (username, password, grant_type=password, client_id=acled, scope=authenticated) -> Bearer token (24 h)
  2. fallback: cookie session via POST https://acleddata.com/user/login?_format=json {"name", "pass"}
Data: GET https://acleddata.com/api/acled/read with `event_date=<a>|<b>&event_date_where=BETWEEN`,
littoral-country filter, latitude/longitude BETWEEN filters (dropped automatically if rejected) and
cursor pagination (`cursor` -> `next_cursor`). The exact bbox + marine mask is re-applied client-side.
"""
from __future__ import annotations

import logging
from datetime import timedelta
from typing import Any, Iterator

from src import config as C
from src.config import RunConfig
from src.net import FetchError, HttpClient, RawCache
from src.schema import RawRecord

log = logging.getLogger(__name__)
SOURCE = "acled"
FIELDS = ("event_id_cnty|event_date|event_type|sub_event_type|disorder_type|actor1|actor2|latitude|longitude|"
          "geo_precision|location|admin1|country|notes|fatalities|source|timestamp|tags")


def _login(client: HttpClient, email: str, password: str) -> str:
    resp = client.request("POST", C.ACLED_TOKEN_URL, data={
        "username": email, "password": password, "grant_type": "password",
        "client_id": "acled", "scope": "authenticated"})
    if resp.status_code == 200 and resp.json().get("access_token"):
        client.session.headers["Authorization"] = f"Bearer {resp.json()['access_token']}"
        return "oauth"
    log.warning("ACLED OAuth failed (HTTP %s); trying cookie login", resp.status_code)
    resp = client.request("POST", C.ACLED_LOGIN_URL, json={"name": email, "pass": password})
    if resp.status_code == 200:
        return "cookie"
    raise FetchError(f"ACLED login failed: HTTP {resp.status_code} {resp.text[:160]}")


def fetch(cfg: RunConfig) -> dict:
    email, password = C.secret("ACLED_EMAIL"), C.secret("ACLED_PASSWORD")
    if not (email and password):
        return {"status": "disabled"}
    cache = RawCache(SOURCE)
    client = HttpClient(SOURCE, min_interval=1.0, max_retries=3, backoff_base=4, timeout=180)
    auth = _login(client, email, password)
    lon_min, lat_min, lon_max, lat_max = C.BBOX
    params: dict[str, Any] = {
        "_format": "json", "country": "|".join(C.ACLED_COUNTRIES),
        "event_date": f"{cfg.start:%Y-%m-%d}|{cfg.end - timedelta(days=1):%Y-%m-%d}", "event_date_where": "BETWEEN",
        "latitude": f"{lat_min}|{lat_max}", "latitude_where": "BETWEEN",
        "longitude": f"{lon_min}|{lon_max}", "longitude_where": "BETWEEN",
        "fields": FIELDS, "limit": C.ACLED_PAGE_LIMIT,
    }
    cursor: Any = 0
    pages = rows = 0
    while cursor is not None:
        key = f"{cfg.start:%Y%m%d}_{cfg.end:%Y%m%d}_c{pages:04d}.json"
        if cache.has(key):
            data = cache.read_json(key)
        else:
            resp = client.request("GET", C.ACLED_READ_URL, params={**params, "cursor": cursor})
            if resp.status_code == 400 and "latitude" in params:
                log.info("ACLED rejected lat/lon BETWEEN filters; falling back to country + client-side bbox")
                for k in ("latitude", "latitude_where", "longitude", "longitude_where"):
                    params.pop(k)
                continue
            if resp.status_code != 200:
                raise FetchError(f"ACLED read HTTP {resp.status_code}: {resp.text[:200]}")
            data = resp.json()
            cache.write_json(key, data)
        pages += 1
        rows += len(data.get("data") or [])
        cursor = data.get("next_cursor")
        if not data.get("data"):
            break
    return {"status": "ok", "auth": auth, "pages": pages, "rows": rows}


_GEO_PRECISION = {"1": "exact", "2": "port_level", "3": "zone_centroid"}


def _default_category(sub_event: str, notes: str) -> str:
    sub, text = sub_event.lower(), notes.lower()
    if "drone" in sub or "drone" in text or "uav" in text:
        return "uav_usv_drone"
    if "ied" in sub or "remote explosive" in sub or "suicide" in sub:
        return "terrorism_sabotage"
    if any(w in text for w in ("port", "vessel", "ship", "tanker", "terminal")):
        return "vessel_attack"
    return "other"


def load(cfg: RunConfig) -> Iterator[RawRecord]:
    cache = RawCache(SOURCE)
    for path in cache.keys(f"{cfg.start:%Y%m%d}_{cfg.end:%Y%m%d}_c*.json"):
        for ev in cache.read_json(path.name).get("data") or []:
            try:
                lat, lon = float(ev["latitude"]), float(ev["longitude"])
            except (KeyError, TypeError, ValueError):
                continue
            notes, sub = ev.get("notes") or "", ev.get("sub_event_type") or ""
            precision = _GEO_PRECISION.get(str(ev.get("geo_precision")), "zone_centroid")
            yield RawRecord(
                source=SOURCE, native_id=str(ev.get("event_id_cnty")), timestamp=ev.get("event_date"),
                title=f"{sub or ev.get('event_type')}: {ev.get('location')}, {ev.get('admin1')} ({ev.get('country')})",
                summary=notes[:1500], source_url="https://acleddata.com/data-export-tool/", lat=lat, lon=lon,
                geo_precision=precision, text=f"{sub} {notes}",
                confidence="high" if precision == "exact" else "medium",
                default_category=_default_category(sub, notes),
                raw_metadata={"event_type": ev.get("event_type"), "sub_event_type": sub, "actor1": ev.get("actor1"),
                              "actor2": ev.get("actor2"), "fatalities": ev.get("fatalities"),
                              "acled_geo_precision": ev.get("geo_precision"), "location": ev.get("location"),
                              "admin1": ev.get("admin1"), "country": ev.get("country"), "acled_source": ev.get("source")},
            )
