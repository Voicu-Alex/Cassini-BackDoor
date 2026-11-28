"""SeaLagom NAVAREA III + Black Sea coastal (NAVTEX) navigational warnings.

`GET /api/v2/messages/?scope=navarea&navarea_id=3` and `scope=coastal&coastal_id=<ids>` (numeric
region ids - the API ignores `navarea_id=III`). The free tier returns warnings *in force* with raw
text only (coordinates/keywords/geometry are paid fields), so positions are regex-parsed from the
text. Free tier limits: 100 calls/day, 50 messages/call and a lifetime call cap -> responses are
cached per UTC day and a run makes at most SEALAGOM_MAX_REQUESTS_PER_RUN calls. Set
SEALAGOM_API_TOKEN (free developer key) to lift the anonymous limits. Snapshots accumulate across
days, so repeated runs build a history beyond what is in force today.
"""
from __future__ import annotations

import json
import logging
import re
from datetime import datetime, timezone
from typing import Iterator

from src import config as C
from src import geo, gazetteer
from src.config import RunConfig
from src.net import FetchError, HttpClient, RawCache
from src.schema import RawRecord

log = logging.getLogger(__name__)
SOURCE = "navarea_iii"
_ADMIN = re.compile(r"\bIN (?:EFFECT|FORCE)\b.{0,60}\b(?:ON|AT|LIST)\b|WEEKLY GROUP|NAVTEX STATIONS? INOPERATIVE|"
                    r"\bIN FORCE LIST\b|\bWARNINGS IN FORCE\b", re.I | re.S)
_BLACK_SEA = re.compile(r"BLACK SEA|KARADENIZ|AZOV|KERCH|BOSPHORUS|ISTANBUL STRAIT", re.I)
# Keep security-relevant warnings and genuine maritime hazards; drop routine notices (unlit lights,
# buoys, dredging, civil drilling/surveys, MOB reports, cancellations).
_RELEVANT = re.compile(
    r"MILITARY|FIRING|GUNNERY|MISSILE|ROCKET|EXERCISE|WAR RISK|DANGER(?:OUS)? (?:AREA|ZONE)|"
    r"NAVIGATION (?:IS )?PROHIBITED|PROHIBITED (?:AREA|ZONE)|RESTRICTED (?:AREA|ZONE)|\bMINES?\b|MINE DANGER|"
    r"\bUAV|\bUSV|DRONE|UNMANNED|GNSS|\bGPS\b|JAMMING|SPOOFING|INTERFERENCE|ATTACK|EXPLOSI|ORDNANCE|ADRIFT|"
    r"WITHOUT (?:CONTROL|CREW)|ABANDONED|SINKING|\bSUNK\b|WRECK|NAV(?:IGATIONAL)? DANGER|SECURITY|SUSPICIOUS|"
    r"UNIDENTIFIED|PIRACY|TERROR|HOSTILE", re.I)
_NUMBER_YEAR = re.compile(r"/(\d{2}|\d{4})\s*$")


def _issued_year(number: str | None) -> int | None:
    m = _NUMBER_YEAR.search(number or "")
    if not m:
        return None
    year = int(m.group(1))
    return year + 2000 if year < 100 else year


def fetch(cfg: RunConfig) -> dict:
    cache = RawCache(SOURCE)
    token = C.secret("SEALAGOM_API_TOKEN")
    client = HttpClient("sealagom", min_interval=1.5, max_retries=2, backoff_base=5, timeout=60,
                        headers={"X-API-Token": token} if token else None)
    snapshot = f"{datetime.now(timezone.utc):%Y%m%d}"
    used, pages, remaining = 0, 0, None
    for scope, param, ids in (("navarea", "navarea_id", C.SEALAGOM_NAVAREA_IDS),
                              ("coastal", "coastal_id", C.SEALAGOM_COASTAL_IDS)):
        page = 1
        while True:
            key = f"{snapshot}/{scope}_p{page:02d}.json"
            if cache.has(key):
                data = cache.read_json(key)
            else:
                if used >= C.SEALAGOM_MAX_REQUESTS_PER_RUN:
                    log.warning("SeaLagom per-run request budget reached; remaining pages next run")
                    return {"status": "partial", "requests": used, "pages": pages, "calls_remaining_today": remaining}
                params = {"scope": scope, param: ",".join(ids), "page": page, "page_size": C.SEALAGOM_PAGE_SIZE,
                          "date_from": f"{cfg.start:%Y-%m-%d}"}
                try:
                    resp = client.request("GET", C.SEALAGOM_MESSAGES_URL, params=params)
                except FetchError as exc:
                    log.warning("SeaLagom %s page %d failed: %s", scope, page, exc)
                    break
                used += 1
                remaining = resp.headers.get("x-free-tier-calls-remaining-today", remaining)
                if resp.status_code != 200:
                    log.warning("SeaLagom %s page %d: HTTP %s %s", scope, page, resp.status_code, resp.text[:200])
                    break
                data = resp.json()
                cache.write_json(key, data)
            pages += 1
            if not data.get("next"):
                break
            page += 1
    log.info("SeaLagom: %d pages (%d new calls; free calls left today: %s)", pages, used, remaining)
    return {"status": "ok", "requests": used, "pages": pages, "calls_remaining_today": remaining}


def _title(msg: dict, text: str) -> str:
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    body = " / ".join(lines[1:3]) if len(lines) > 2 else " / ".join(lines[:2])
    return f"{msg.get('region_title', 'NAVAREA')} {msg.get('number', '')}: {body}"[:200]


def load(cfg: RunConfig) -> Iterator[RawRecord]:
    latest: dict[int, dict] = {}
    for path in RawCache(SOURCE).keys("*/*.json"):          # sorted by snapshot day -> newest wins
        for msg in json.loads(path.read_text(encoding="utf-8")).get("results") or []:
            latest[msg["id"]] = msg
    skipped = 0
    for msg in latest.values():
        text = msg.get("content_en") or msg.get("content") or ""
        if not text or _ADMIN.search(text) or not _RELEVANT.search(text):
            skipped += 1
            continue
        # SeaLagom re-lists standing warnings with a recent `added_on`; the warning number's year
        # ("108/22") is the real issue year, so older warnings fall out of the window.
        timestamp = msg.get("added_on")
        year = _issued_year(msg.get("number"))
        if year and timestamp and year < int(str(timestamp)[:4]):
            timestamp = f"{year}-12-31T00:00:00Z"
        points = gazetteer.parse_coordinates(text)
        for c in msg.get("coordinates") or []:             # populated on paid plans
            points += [p for p in gazetteer.parse_coordinates(str(c)) if p not in points]
        in_scope = [p for p in points if geo.in_scope(*p)]
        if points and not in_scope:
            continue                                       # positions elsewhere (Mediterranean, ...)
        if not points and not _BLACK_SEA.search(text) and gazetteer.geocode_text(text) is None:
            continue
        lat = lon = None
        if in_scope:
            lat = round(sum(p[0] for p in in_scope) / len(in_scope), 5)
            lon = round(sum(p[1] for p in in_scope) / len(in_scope), 5)
        yield RawRecord(
            source=SOURCE, native_id=str(msg["id"]), timestamp=timestamp,
            title=_title(msg, text), summary=text[:1500],
            source_url=f"https://www.sealagom.com/api/v2/messages/?q={msg.get('number', '')}",
            lat=lat, lon=lon, geo_precision="exact" if in_scope else None, confidence="high",
            raw_metadata={"message_id": msg["id"], "number": msg.get("number"), "scope": msg.get("scope"),
                          "region": msg.get("region_title"), "cancel_date": msg.get("cancel_date"),
                          "issued_year": year, "n_positions": len(in_scope), "positions": in_scope[:20]},
        )
    log.info("NAVAREA: %d routine/administrative warnings filtered out", skipped)
