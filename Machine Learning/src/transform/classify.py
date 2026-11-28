"""Rule-based threat classification over ASCII-folded text.

Rules fire in priority order (first match = primary `threat_category`); every matching rule is
kept as a tag in raw_metadata so analysts can audit multi-threat records
(e.g. "drifting mines / UAV attacks" -> sea_mine + tags [sea_mine, uav_usv_drone]).
"""
from __future__ import annotations

import re

from src.gazetteer import normalize_text

_RULES: tuple[tuple[str, re.Pattern[str]], ...] = tuple((cat, re.compile(rx)) for cat, rx in (
    ("sea_mine",
     r"\b(?:sea|naval|drifting|floating|anti-ship|moored)\s+mines?\b|\bmines?\s+(?:drift\w*|danger|threat|"
     r"clearance|clearing|hunt\w*|sweep\w*|countermeasure\w*|area|field)\b|\bmine(?:sweep|hunt|lay)\w*|"
     r"\bmine[- ]clear\w*|\b(?:hit|struck|strikes?|detonat\w*)\s+(?:a\s+)?(?:sea\s+)?mines?\b|"
     r"\bmine\s+(?:blast|explosion|incident)\b|\bunexploded\s+ordnance\b|\buxo\b|\bdrifting\s+(?:object|explosive)s?\b"),
    ("uav_usv_drone",
     r"\bdrones?\b|\buavs?\b|\busvs?\b|\buuvs?\b|\bunmanned\s+(?:aerial|surface|underwater|boat|vessel|aircraft|system)|"
     r"\buncrewed\b|\bshahed\b|\bgeran\b|\bmagura\b|\bsea baby\b|\bkamikaze\s+(?:boat|drone)s?\b|"
     r"\bunidentified\s+(?:flying|aerial|object|aircraft)\b|\bloitering\s+munitions?\b"),
    ("gnss_interference",
     r"\b(?:gps|gnss|galileo|glonass|egnos|satellite navigation|navigation signals?)\b.{0,40}?\b(?:jam\w*|spoof\w*|"
     r"interfer\w*|disrupt\w*|outages?|unreliable|anomal\w*|degrad\w*)|\b(?:jam\w*|spoof\w*|interfer\w*|disrupt\w*)\b"
     r".{0,40}?\b(?:gps|gnss|galileo|glonass)\b|\belectronic warfare\b"),
    ("dark_vessel_ais",
     r"\bdark\s+(?:vessel|fleet|ship|tanker|activity|target)s?\b|\bshadow\s+fleet\b|\bais\b.{0,40}?\b(?:off|disabl\w*|"
     r"switched|gaps?|spoof\w*|manipulat\w*|dark|silent)\b|\b(?:transponders?|tracking)\s+(?:off|disabled|switched off)\b|"
     r"\bship-to-ship\b|\bsts\s+transfers?\b|\bsanction\w*\s+(?:tanker|vessel|ship)s?\b"),
    ("smuggling_illicit",
     r"\bsmuggl\w*|\btraffick\w*|\bcontraband\b|\bcocaine\b|\bheroin\b|\bnarcotic\w*|\bdrugs?\s+(?:haul|seiz\w*|bust)|"
     r"\billegal\s+(?:fishing|migra\w*|migrants?|crossing|cargo|weapons?|arms|fuel|cigarettes|logging|transshipment)|"
     r"\bcigarettes?\b.{0,30}?\bseiz\w*|\bseiz\w*\b.{0,30}?\b(?:cigarettes|weapons|ammunition|drugs|contraband)\b|"
     r"\bcustoms\b.{0,40}?\bseiz\w*|\bmigrants?\b.{0,30}?\b(?:boat|vessel|intercept\w*)"),
    ("terrorism_sabotage",
     r"\bterror\w*|\bsabotag\w*|\bsaboteurs?\b|\bexplosive\s+devices?\b|\bieds?\b|\bbomb(?:ing|ings|s|ed)?\b|"
     r"\b(?:cable|pipeline|undersea|subsea|turkstream|blue stream)\b.{0,40}?\b(?:cut|damag\w*|sever\w*|attack\w*|"
     r"sabotag\w*|explo\w*)|\bspy\b|\bespionage\b|\bhybrid\s+(?:attack|threat|warfare|operation)s?\b"),
    ("vessel_attack",
     r"\b(?:vessels?|ships?|tankers?|cargo ships?|freighters?|bulk carriers?|container ships?|lng carriers?|warships?|"
     r"frigates?|corvettes?|patrol boats?|submarines?|ports?|terminals?|grain ships?|merchant)\b.{0,60}?\b(?:attack\w*|"
     r"struck|strikes?|hit|missiles?|shell\w*|fired (?:on|upon)|damag\w*|explosions?|blasts?|torpedo\w*|seiz\w*|"
     r"boarded|boarding|hijack\w*)|\b(?:attack\w*|strikes?|missiles?|shell\w*|explosions?|blasts?)\b.{0,60}?\b(?:vessels?|"
     r"ships?|tankers?|ports?|terminals?|freighters?|warships?)\b|\bpiracy\b|\barmed robbery\b"),
    ("border_infra_anomaly",
     r"\bborder\s+(?:incursion|violation|breach|crossing)s?\b|\bairspace\s+(?:violation|breach)s?\b|"
     r"\bviolat\w*\b.{0,20}?\bairspace\b|\bclandestine\b|\bhidden\s+(?:depot|cache|base)s?\b|"
     r"\b(?:illegal|unauthori[sz]ed)\s+(?:airstrip|landing strip|construction|jetty|pier|structure)s?\b|"
     r"\bstaging\s+area\b|\bincursions?\b"),
))


def classify_threat(text: str | None, *, force: str | None = None,
                    default: str = "other") -> tuple[str, list[str]]:
    """Return (primary_category, all_matching_tags)."""
    norm = normalize_text(text)
    tags = [cat for cat, rx in _RULES if rx.search(norm)]
    if force:
        return force, tags or [force]
    return (tags[0] if tags else default), tags
