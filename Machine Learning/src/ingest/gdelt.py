"""GDELT 2.0 adapters: DOC API (articles), GEO API (geo-tagged points) and daily Events exports.

DOC API   - `mode=ArtList&format=json`, <= 250 records/request. Each place-group x threat-group query (6 x 2,
            <= 200 chars - GDELT rejects longer queries) runs over 7-day slices that are recursively halved (down to 24 h) whenever a slice
            returns the 250-record cap; a 24 h slice that is still capped is kept and logged as
            truncated. GDELT throttles aggressively per IP (observed ~1 accepted call / 1.5 min in
            2026-11), so the client paces adaptively, stops after GDELT_DOC_REQUEST_BUDGET calls and
            every re-run resumes from the cached slices.
GEO API   - `format=GeoJSON`, 7-day rolling window. The endpoint answered HTTP 404 when this
            pipeline was built (2026-11); the adapter detects that once, records it and moves on.
Events    - Whole window by default (`full`: uniform coverage, so weekly trends have no artificial
            break at day 88), or only the days the DOC API cannot reach (`backfill`, days 89-120). GDELT daily Events exports
            (`data.gdeltproject.org/events/YYYYMMDD.export.CSV.zip`, 58 tab-separated columns,
            machine-geocoded ActionGeo lat/lon + CAMEO codes). They are static files (no 5 s API
            limit), filtered on the fly to the bbox + CAMEO roots 18/19/20, and cached as
            `data/raw/gdelt_events/YYYYMMDD.bbox.tsv.gz` (the full ~7 MB zip is not kept).
            `--gdelt-events off|backfill|full` controls it; failures never block the main run.
All API calls are spaced >= 5.5 s with exponential backoff on HTTP 429.
"""
from __future__ import annotations

import gzip
import io
import json
import logging
import re
import zipfile
from datetime import datetime, timedelta, timezone
from typing import Iterator
from urllib.parse import urlparse

from src import config as C
from src.config import RunConfig
from src.net import FetchError, HttpClient, RawCache
from src.schema import RawRecord

log = logging.getLogger(__name__)

# Place-specific groups only: a bare "Black Sea" match cannot be assigned to a zone (titles are the
# only geocodable text), so it would cost requests without adding mappable incidents.
LOCATION_GROUPS = {
    "danube": '(Sulina OR Izmail OR "Danube Delta" OR Tulcea OR Reni OR Galati)',
    "ro_bg": '(Constanta OR Mangalia OR "Neptun Deep" OR Varna OR Burgas OR Kaliakra)',
    "odesa": '(Odesa OR Odessa OR Chornomorsk OR Pivdennyi OR "Snake Island" OR Ochakiv) -Texas',
    "crimea": '(Crimea OR Sevastopol OR Kerch OR Feodosia OR Yevpatoria OR "Sea of Azov")',
    "east": "(Novorossiysk OR Tuapse OR Sochi OR Anapa OR Batumi OR Poti)",
    "south": "(Bosphorus OR Samsun OR Sinop OR Trabzon OR Zonguldak)",
}
THREAT_GROUPS = {
    "kinetic": "(drone OR UAV OR USV OR unidentified OR mine OR sabotage OR attack OR terrorism)",
    "maritime": "(tanker OR vessel OR smuggling OR trafficking OR contraband OR spoofing OR jamming)",
}
# GDELT answers "Your query was too short or too long" (HTTP 200) beyond ~210 characters.
MAX_QUERY_CHARS = 200
CAMEO = {
    "180": "Unconventional violence", "181": "Abduction/hijacking", "182": "Physical assault", "183": "Bombing",
    "1831": "Suicide bombing", "1832": "Vehicular bombing", "1833": "Roadside bombing", "1834": "Location bombing",
    "184": "Human shield", "185": "Assassination attempt", "186": "Assassination", "190": "Conventional military force",
    "191": "Blockade", "192": "Occupation of territory", "193": "Small-arms fighting", "194": "Artillery/tank fire",
    "195": "Aerial weapons", "1951": "Precision-guided aerial munitions", "1952": "Remotely piloted aerial munitions",
    "196": "Ceasefire violation", "200": "Unconventional mass violence", "201": "Mass expulsion", "202": "Mass killing",
    "203": "Ethnic cleansing", "204": "Weapons of mass destruction",
}
CAMEO_DEFAULT_CATEGORY = {"1952": "uav_usv_drone", "183": "terrorism_sabotage", "1831": "terrorism_sabotage",
                          "1832": "terrorism_sabotage", "1833": "terrorism_sabotage", "1834": "terrorism_sabotage"}
# GDELT 1.0 daily export column indexes (58 columns)
EV_ID, EV_SQLDATE, EV_ACTOR1, EV_ACTOR2, EV_CODE, EV_ROOT = 0, 1, 6, 16, 26, 28
EV_GOLDSTEIN, EV_MENTIONS, EV_SOURCES, EV_ARTICLES, EV_TONE = 30, 31, 32, 33, 34
EV_GEO_TYPE, EV_GEO_NAME, EV_GEO_CC, EV_LAT, EV_LON, EV_DATEADDED, EV_URL = 49, 50, 51, 53, 54, 56, 57


def _api_client() -> HttpClient:
    return HttpClient("gdelt", min_interval=C.GDELT_MIN_INTERVAL_S, max_retries=C.GDELT_MAX_RETRIES,
                      backoff_base=C.GDELT_BACKOFF_BASE_S, backoff_cap=180, timeout=90,
                      throttle_markers=("Please limit requests",), adaptive_max_interval=90.0)


def queries() -> list[tuple[str, str]]:
    out = [(f"{lk}-{tk}", f"{loc} {thr} sourcelang:{C.GDELT_SOURCE_LANG}")
           for lk, loc in LOCATION_GROUPS.items() for tk, thr in THREAT_GROUPS.items()]
    too_long = [qid for qid, q in out if len(q) > MAX_QUERY_CHARS]
    if too_long:
        raise ValueError(f"GDELT queries exceed {MAX_QUERY_CHARS} chars: {too_long}")
    return out


def doc_window(cfg: RunConfig) -> tuple[datetime, datetime]:
    return max(cfg.start, cfg.end - timedelta(days=C.GDELT_DOC_MAX_DAYS)), cfg.end


def _slices(start: datetime, end: datetime, days: int) -> list[tuple[datetime, datetime]]:
    out, s = [], start
    while s < end:
        e = min(s + timedelta(days=days), end)
        out.append((s, e))
        s = e
    return out


def _parse_json_body(text: str) -> dict | None:
    text = text.strip()
    if not text:
        return {}
    try:
        return json.loads(text, strict=False)
    except ValueError:
        return None


def _doc_key(qid: str, s: datetime, e: datetime) -> str:
    return f"{qid}/{s:%Y%m%d%H}_{e:%Y%m%d%H}.json"


def doc_coverage(cfg: RunConfig) -> dict[str, float]:
    """% of the DOC window covered by cached slices, per place group (reported for transparency)."""
    start, end = doc_window(cfg)
    cache, out = RawCache("gdelt_doc"), {}
    for qid, _ in queries():
        ivs = []
        for path in cache.keys(f"{qid}/*.json"):
            a, b = (datetime.strptime(x, "%Y%m%d%H").replace(tzinfo=timezone.utc) for x in path.stem.split("_"))
            if b > start and a < end:
                ivs.append((max(a, start), min(b, end)))
        covered, cur_a, cur_b = timedelta(0), None, None
        for a, b in sorted(ivs):
            if cur_b is None or a > cur_b:
                covered += (cur_b - cur_a) if cur_b else timedelta(0)
                cur_a, cur_b = a, b
            else:
                cur_b = max(cur_b, b)
        covered += (cur_b - cur_a) if cur_b else timedelta(0)
        out[qid] = round(100 * covered / (end - start), 1)
    return out


def fetch_doc(cfg: RunConfig, client: HttpClient | None = None) -> dict:
    cache, client = RawCache("gdelt_doc"), client or _api_client()
    start, end = doc_window(cfg)
    made = cached = splits = truncated = consecutive_failures = 0
    status = "ok"

    def summary(state: str, **extra) -> dict:
        return {"status": state, "requests": made, "cached": cached, "splits": splits, "truncated_slices": truncated,
                "coverage_pct": doc_coverage(cfg), **extra}

    # Newest week first, every place group per week: a budget- or throttle-limited crawl stays
    # spatially balanced instead of exhausting itself on the first group.
    work = [(qid, q, s, e) for s, e in reversed(_slices(start, end, C.GDELT_DOC_SLICE_DAYS)) for qid, q in queries()]
    for qid, query, s0, e0 in work:
        stack = [(s0, e0)]
        while stack:
            s, e = stack.pop()
            key = _doc_key(qid, s, e)
            if cache.has(key):
                data, cached = cache.read_json(key), cached + 1
            else:
                if made >= C.GDELT_DOC_REQUEST_BUDGET:
                    log.warning("GDELT DOC request budget (%d) exhausted; re-run to resume from cache",
                                C.GDELT_DOC_REQUEST_BUDGET)
                    return summary("partial")
                params = {"query": query, "mode": "ArtList", "format": "json", "sort": "DateDesc",
                          "maxrecords": C.GDELT_DOC_MAX_RECORDS,
                          "startdatetime": f"{s:%Y%m%d%H%M%S}", "enddatetime": f"{e:%Y%m%d%H%M%S}"}
                try:
                    resp = client.request("GET", C.GDELT_DOC_URL, params=params)
                except FetchError as exc:
                    consecutive_failures += 1
                    status = "partial"
                    log.warning("GDELT DOC slice %s skipped: %s", key, exc)
                    if consecutive_failures >= 3:
                        log.error("GDELT DOC persistently throttled; stopping the DOC stage (cache kept, re-run resumes)")
                        return summary("throttled")
                    continue
                made += 1
                data = _parse_json_body(resp.text) if resp.status_code == 200 else None
                if data is None:            # query/server error text: not cached, so a re-run retries it
                    consecutive_failures += 1
                    status = "partial"
                    log.warning("GDELT DOC %s: HTTP %s %s", qid, resp.status_code, resp.text[:160].replace("\n", " "))
                    if consecutive_failures >= 3:
                        return summary("error", error=resp.text[:200])
                    continue
                consecutive_failures = 0
                cache.write_json(key, data)
            n = len(data.get("articles") or [])
            if n >= C.GDELT_DOC_MAX_RECORDS:
                mid = (s + (e - s) / 2).replace(minute=0, second=0, microsecond=0)
                if e - s > timedelta(hours=C.GDELT_DOC_MIN_SLICE_HOURS) and s < mid < e:
                    stack.extend([(mid, e), (s, mid)])
                    splits += 1
                else:
                    truncated += 1
    log.info("GDELT DOC: %d requests, %d cached slices, %d splits, %d truncated", made, cached, splits, truncated)
    return summary(status)


def fetch_geo(cfg: RunConfig, client: HttpClient | None = None) -> dict:
    cache, client = RawCache("gdelt_geo"), client or _api_client()
    day = f"{cfg.end:%Y%m%d}"
    if cache.has(f"{day}/_unavailable.json"):
        return {"status": "unavailable", "note": "GEO API returned 404 earlier today"}
    fetched = 0
    for qid, loc in LOCATION_GROUPS.items():
        key = f"{day}/{qid}.geojson"
        if cache.has(key):
            continue
        params = {"query": f"{loc} {THREAT_GROUPS['kinetic']}", "format": "GeoJSON", "timespan": "7d", "maxpoints": 1000}
        try:
            resp = client.request("GET", C.GDELT_GEO_URL, params=params)
        except FetchError as exc:
            log.warning("GDELT GEO %s failed: %s", qid, exc)
            return {"status": "error", "error": str(exc)}
        if resp.status_code == 404:
            cache.write_json(f"{day}/_unavailable.json", {"http_status": 404, "url": resp.url})
            log.warning("GDELT GEO 2.0 API answered HTTP 404 (endpoint retired); geo-tagged GDELT coverage "
                        "comes from the Events exports instead")
            return {"status": "unavailable", "http_status": 404}
        data = _parse_json_body(resp.text) if resp.status_code == 200 else None
        if data is None:
            log.warning("GDELT GEO %s: HTTP %s %s", qid, resp.status_code, resp.text[:160])
            continue
        cache.write_json(key, data)
        fetched += 1
    return {"status": "ok", "requests": fetched}


def events_days(cfg: RunConfig, mode: str) -> list[datetime]:
    if mode == "off":
        return []
    lo = cfg.start
    hi = cfg.end if mode == "full" else doc_window(cfg)[0]
    return [d for d in cfg.days_in_window() if lo <= d < hi]


def _filter_events_zip(blob: bytes) -> list[str]:
    lon_min, lat_min, lon_max, lat_max = C.BBOX
    keep: list[str] = []
    with zipfile.ZipFile(io.BytesIO(blob)) as zf, zf.open(zf.namelist()[0]) as fh:
        for line in io.TextIOWrapper(fh, encoding="utf-8", errors="replace"):
            cols = line.rstrip("\n").split("\t")
            if len(cols) < 58 or cols[EV_ROOT] not in C.GDELT_EVENT_ROOT_CODES:
                continue
            try:
                lat, lon = float(cols[EV_LAT]), float(cols[EV_LON])
            except ValueError:
                continue
            if lat_min <= lat <= lat_max and lon_min <= lon <= lon_max:
                keep.append(line.rstrip("\n"))
    return keep


def fetch_events(cfg: RunConfig, mode: str) -> dict:
    days = events_days(cfg, mode)
    if not days:
        return {"status": "off" if mode == "off" else "not_needed", "days": 0}
    cache = RawCache("gdelt_events")
    client = HttpClient("gdelt_events", min_interval=1.0, max_retries=3, backoff_base=5, timeout=240)
    done = missing = 0
    for day in days:
        key = f"{day:%Y%m%d}.bbox.tsv.gz"
        if cache.has(key):
            done += 1
            continue
        try:
            resp = client.request("GET", C.GDELT_EVENTS_URL.format(day=f"{day:%Y%m%d}"))
        except FetchError as exc:
            log.warning("GDELT Events %s failed: %s", day.date(), exc)
            missing += 1
            continue
        if resp.status_code != 200:
            log.warning("GDELT Events %s: HTTP %s", day.date(), resp.status_code)
            missing += 1
            continue
        rows = _filter_events_zip(resp.content)
        cache.write_bytes(key, gzip.compress(("\n".join(rows) + "\n").encode("utf-8")))
        done += 1
        log.info("GDELT Events %s: %d bbox rows kept", day.date(), len(rows))
    return {"status": "ok" if not missing else "partial", "days": done, "missing_days": missing}


# ------------------------------------------------------------------ loaders
def _slug_words(url: str | None) -> str:
    if not url:
        return ""
    path = urlparse(url).path
    words = re.split(r"[-_/.]+", path)
    return " ".join(w for w in words if w.isalpha() and len(w) > 2 and w.lower() not in {"html", "htm", "php", "amp"})


def _gdelt_time(value: str) -> datetime | None:
    for fmt in ("%Y%m%dT%H%M%SZ", "%Y%m%d%H%M%S", "%Y%m%d"):
        try:
            return datetime.strptime(value, fmt).replace(tzinfo=timezone.utc)
        except (TypeError, ValueError):
            continue
    return None


def load_doc(cfg: RunConfig) -> Iterator[RawRecord]:
    seen: set[str] = set()
    current = {qid for qid, _ in queries()}       # ignore caches of retired query definitions
    for path in RawCache("gdelt_doc").keys("*/*.json"):
        if path.parent.name not in current:
            continue
        data = json.loads(path.read_text(encoding="utf-8"))
        for art in data.get("articles") or []:
            url = art.get("url")
            if not url or url in seen:
                continue
            seen.add(url)
            yield RawRecord(
                source="gdelt_doc", native_id=url, timestamp=_gdelt_time(art.get("seendate", "")),
                title=(art.get("title") or "").strip(), source_url=url, text=_slug_words(url),
                confidence="low",
                raw_metadata={"domain": art.get("domain"), "language": art.get("language"),
                              "sourcecountry": art.get("sourcecountry"), "query_group": path.parent.name},
            )


_HTML_LINK = re.compile(r'<a href="([^"]+)"[^>]*?(?:title="([^"]*)")?[^>]*>', re.I)


def load_geo(cfg: RunConfig) -> Iterator[RawRecord]:
    for path in RawCache("gdelt_geo").keys("*/*.geojson"):
        day = _gdelt_time(path.parent.name)
        if day is None:
            continue
        for feat in json.loads(path.read_text(encoding="utf-8")).get("features") or []:
            coords = (feat.get("geometry") or {}).get("coordinates") or []
            if len(coords) < 2:
                continue
            props = feat.get("properties") or {}
            links = _HTML_LINK.findall(props.get("html") or "")
            url, title = (links[0][0], links[0][1]) if links else (None, "")
            lon, lat = float(coords[0]), float(coords[1])
            yield RawRecord(
                source="gdelt_geo", native_id=f"{props.get('name')}|{lat:.3f}|{lon:.3f}|{path.parent.name}",
                timestamp=day - timedelta(days=1), title=title or str(props.get("name") or ""),
                source_url=url, lat=lat, lon=lon, geo_precision="port_level", confidence="low",
                text=" ".join(t for _, t in links[:5]), mention_count=int(props.get("count") or 1),
                raw_metadata={"place": props.get("name"), "n_links": len(links), "query_group": path.stem},
            )


# Machine geocodes that are not event locations: the generic "Black Sea" feature and capitals where
# statements are made ("Turkish ministry in Istanbul denounces attacks on ships"). These rows are
# re-geocoded from the article URL instead (or stay unmapped).
_GENERIC_GEO = re.compile(r"^(?:black sea|oceans)\b", re.I)
_STATEMENT_CITY = re.compile(r"^(?:istanbul|ankara|kyiv|kiev|moscow|bucharest|sofia|tbilisi|chisinau)\b", re.I)


def load_events(cfg: RunConfig) -> Iterator[RawRecord]:
    from src.transform.classify import classify_threat

    for path in RawCache("gdelt_events").keys("*.bbox.tsv.gz"):
        for line in gzip.decompress(path.read_bytes()).decode("utf-8").splitlines():
            c = line.split("\t")
            if len(c) < 58:
                continue
            event_day, added = _gdelt_time(c[EV_SQLDATE]), _gdelt_time(c[EV_DATEADDED][:8])
            if event_day is None or added is None or (added - event_day).days > C.GDELT_EVENT_MAX_LAG_DAYS:
                continue
            code, geo_type, geo_name, slug = c[EV_CODE], c[EV_GEO_TYPE], c[EV_GEO_NAME], _slug_words(c[EV_URL])
            default = CAMEO_DEFAULT_CATEGORY.get(code, CAMEO_DEFAULT_CATEGORY.get(code[:3], "other"))
            if classify_threat(slug, default=default)[0] == "other":
                continue                      # generic land conflict / politics: no maritime-security signal
            overridden = bool(_GENERIC_GEO.match(geo_name) or _STATEMENT_CITY.match(geo_name))
            label = CAMEO.get(code) or CAMEO.get(code[:3]) or f"CAMEO {code}"
            yield RawRecord(
                source="gdelt_events", native_id=c[EV_ID], timestamp=event_day,
                title=f"{label} @ {'(unresolved)' if overridden else geo_name}", summary=slug,
                source_url=c[EV_URL] or None,
                lat=None if overridden else float(c[EV_LAT]), lon=None if overridden else float(c[EV_LON]),
                geo_precision=None if overridden else ("port_level" if geo_type in {"3", "4"} else "zone_centroid"),
                confidence="medium" if int(c[EV_SOURCES] or 0) >= 3 else "low",
                default_category=default, mention_count=max(1, int(c[EV_ARTICLES] or 1)),
                raw_metadata={"cameo": code, "cameo_root": c[EV_ROOT], "goldstein": float(c[EV_GOLDSTEIN] or 0),
                              "num_mentions": int(c[EV_MENTIONS] or 0), "num_sources": int(c[EV_SOURCES] or 0),
                              "avg_tone": round(float(c[EV_TONE] or 0), 2), "actor1": c[EV_ACTOR1],
                              "actor2": c[EV_ACTOR2], "geo_type": geo_type, "geo_name": geo_name,
                              "geo_country": c[EV_GEO_CC], "geo_overridden": overridden},
            )
