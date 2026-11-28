"""Deterministic Black Sea gazetteer + text geoparsing (explicit coordinates, place names, regions).

Resolution order used by `geocode_text`:
  1. a named place (port, river port, cape, island, offshore asset, strait)  -> `port_level`; with several places,
     the one introduced as the event location wins ("near/off/in/port of X" beats "departing/bound for Y"), then
     the earliest mention
  2. a directional phrase ("north-western Black Sea")                          -> `zone_centroid`
  3. a region name (Crimea, Sea of Azov, Danube Delta, Romanian waters...)    -> `zone_centroid`
A bare "Black Sea" mention is *not* geocoded (it would bias `central_offshore`); such records stay
unmapped and are counted in the report. Explicit coordinates are parsed by `parse_coordinates`.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from functools import lru_cache

from src import geo


@dataclass(frozen=True)
class Place:
    name: str
    lat: float
    lon: float
    kind: str          # port | river_port | cape | island | offshore | strait | bridge | terminal | coastal_town
    country: str
    aliases: tuple[str, ...]
    exclude: str | None = None   # regex: context that makes the alias refer to somewhere else


PLACES: tuple[Place, ...] = (
    # Danube Delta / RO-UA river-sea border
    Place("Sulina", 45.159, 29.653, "port", "RO", ("sulina",)),
    Place("Sfantu Gheorghe", 44.897, 29.593, "river_mouth", "RO", ("sfantu gheorghe", "sf. gheorghe", "sfintu gheorghe")),
    Place("Chilia", 45.420, 29.280, "river_port", "RO/UA", ("chilia", "kiliya", "kilia", "chilia veche")),
    Place("Vylkove", 45.402, 29.585, "river_port", "UA", ("vylkove", "vilkovo")),
    Place("Izmail", 45.351, 28.837, "river_port", "UA", ("izmail", "izmayil")),
    Place("Reni", 45.457, 28.284, "river_port", "UA", ("reni",)),
    Place("Tulcea", 45.172, 28.791, "river_port", "RO", ("tulcea",)),
    Place("Galati", 45.435, 28.008, "river_port", "RO", ("galati",)),
    # Romania
    Place("Constanta", 44.173, 28.638, "port", "RO", ("constanta", "constantza")),
    Place("Midia", 44.337, 28.683, "port", "RO", ("midia", "navodari")),
    Place("Mangalia", 43.800, 28.583, "port", "RO", ("mangalia",)),
    Place("Neptun Deep", 44.048, 30.588, "offshore", "RO", ("neptun deep", "neptun alpha", "domino gas field", "pelican south")),
    # Bulgaria
    Place("Cape Kaliakra", 43.361, 28.466, "cape", "BG", ("kaliakra",)),
    Place("Balchik", 43.405, 28.163, "port", "BG", ("balchik",)),
    Place("Varna", 43.204, 27.910, "port", "BG", ("varna",)),
    Place("Cape Emine", 42.703, 27.896, "cape", "BG", ("cape emine", "nos emine")),
    Place("Nesebar", 42.659, 27.736, "coastal_town", "BG", ("nesebar", "nessebar")),
    Place("Burgas", 42.497, 27.470, "port", "BG", ("burgas", "bourgas")),
    Place("Sozopol", 42.418, 27.696, "port", "BG", ("sozopol",)),
    # Odesa - Snake Island corridor
    Place("Odesa", 46.485, 30.735, "port", "UA", ("odesa", "odessa"), exclude=r"texas|\btx\b|permian|ector county|midland"),
    Place("Chornomorsk", 46.301, 30.655, "port", "UA", ("chornomorsk", "chernomorsk", "illichivsk", "ilyichevsk")),
    Place("Pivdennyi", 46.622, 31.101, "port", "UA", ("pivdennyi", "yuzhne", "yuzhny", "pivdenne")),
    Place("Ochakiv", 46.613, 31.545, "port", "UA", ("ochakiv", "ochakov")),
    Place("Kinburn Spit", 46.555, 31.520, "cape", "UA", ("kinburn",)),
    Place("Zatoka", 46.070, 30.460, "coastal_town", "UA", ("zatoka",)),
    Place("Bilhorod-Dnistrovskyi", 46.190, 30.350, "port", "UA", ("bilhorod-dnistrovskyi", "bilhorod dnistrovskyi", "belgorod-dnestrovsky")),
    Place("Snake Island", 45.255, 30.204, "island", "UA", ("snake island", "zmiinyi", "zmiinyi island", "zmeiny")),
    # Crimea, Kerch Strait, Sea of Azov
    Place("Cape Tarkhankut", 45.346, 32.495, "cape", "UA", ("tarkhankut",)),
    Place("Yevpatoria", 45.190, 33.367, "port", "UA", ("yevpatoria", "evpatoria", "eupatoria")),
    Place("Sevastopol", 44.616, 33.525, "port", "UA", ("sevastopol", "sebastopol")),
    Place("Feodosia", 45.031, 35.383, "port", "UA", ("feodosia", "feodosiya", "theodosia")),
    Place("Kerch", 45.357, 36.468, "port", "UA", ("kerch",)),
    Place("Kerch Strait", 45.250, 36.560, "strait", "UA/RU", ("kerch strait",)),
    Place("Crimean Bridge", 45.305, 36.510, "bridge", "UA/RU", ("crimean bridge", "kerch bridge", "kerch strait bridge")),
    Place("Port Kavkaz", 45.335, 36.672, "port", "RU", ("port kavkaz",)),
    Place("Taman", 45.212, 36.716, "port", "RU", ("taman peninsula", "port of taman", "taman port")),
    Place("Henichesk", 46.172, 34.818, "coastal_town", "UA", ("henichesk", "genichesk")),
    Place("Berdiansk", 46.757, 36.799, "port", "UA", ("berdiansk", "berdyansk")),
    Place("Mariupol", 47.097, 37.543, "port", "UA", ("mariupol",)),
    Place("Taganrog", 47.209, 38.936, "port", "RU", ("taganrog",)),
    Place("Yeysk", 46.711, 38.276, "port", "RU", ("yeysk", "eysk")),
    Place("Primorsko-Akhtarsk", 46.050, 38.170, "coastal_town", "RU", ("primorsko-akhtarsk", "primorsko akhtarsk")),
    Place("Temryuk", 45.272, 37.382, "port", "RU", ("temryuk",)),
    # Eastern Black Sea (Russia, Abkhazia, Georgia)
    Place("Anapa", 44.894, 37.316, "coastal_town", "RU", ("anapa",)),
    Place("Novorossiysk", 44.716, 37.776, "port", "RU", ("novorossiysk", "novorossiisk")),
    Place("CPC Terminal", 44.663, 37.625, "terminal", "RU", ("cpc terminal", "caspian pipeline consortium", "yuzhnaya ozereyevka")),
    Place("Gelendzhik", 44.562, 38.077, "coastal_town", "RU", ("gelendzhik",)),
    Place("Tuapse", 44.098, 39.074, "port", "RU", ("tuapse",)),
    Place("Sochi", 43.585, 39.723, "port", "RU", ("sochi", "adler")),
    Place("Sukhumi", 43.003, 41.016, "port", "GE", ("sukhumi", "sokhumi")),
    Place("Ochamchire", 42.712, 41.468, "port", "GE", ("ochamchire",)),
    Place("Anaklia", 42.390, 41.560, "port", "GE", ("anaklia",)),
    Place("Poti", 42.146, 41.671, "port", "GE", ("poti",)),
    Place("Batumi", 41.643, 41.636, "port", "GE", ("batumi", "batum")),
    # Anatolian coast & Bosphorus
    Place("Hopa", 41.406, 41.425, "port", "TR", ("hopa",)),
    Place("Rize", 41.026, 40.517, "port", "TR", ("rize",)),
    Place("Trabzon", 41.005, 39.723, "port", "TR", ("trabzon",)),
    Place("Giresun", 40.917, 38.389, "port", "TR", ("giresun",)),
    Place("Ordu", 40.986, 37.879, "port", "TR", ("ordu",)),
    Place("Samsun", 41.293, 36.331, "port", "TR", ("samsun",)),
    Place("Sinop", 42.023, 35.153, "port", "TR", ("sinop",), exclude=r"mato grosso|brazil"),
    Place("Zonguldak", 41.456, 31.799, "port", "TR", ("zonguldak",)),
    Place("Filyos", 41.567, 32.020, "terminal", "TR", ("filyos",)),
    Place("Eregli", 41.283, 31.417, "port", "TR", ("karadeniz eregli", "eregli port")),
    Place("Sile", 41.176, 29.609, "coastal_town", "TR", ("sile",)),
    Place("Kiyikoy", 41.633, 28.093, "coastal_town", "TR", ("kiyikoy",)),
    Place("Igneada", 41.876, 27.986, "coastal_town", "TR", ("igneada",)),
    Place("Bosphorus", 41.220, 29.120, "strait", "TR", ("bosphorus", "bosporus", "istanbul strait", "turkish straits")),
)

PORT_KINDS = frozenset({"port", "river_port", "terminal"})

# Region-level names -> zone centroid (zone ∩ mask representative point).
REGIONS: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    ("Danube Delta", "danube_delta_border", ("danube delta", "lower danube", "danube ports", "danube port")),
    ("Crimea", "crimea_kerch", ("crimea", "crimean peninsula", "crimean coast")),
    ("Sea of Azov", "crimea_kerch", ("sea of azov", "azov sea")),
    ("Odesa corridor", "odesa_snake_island", ("gulf of odesa", "odesa gulf", "grain corridor", "ukrainian corridor",
                                              "humanitarian corridor")),
    ("Romanian waters", "constanta_ro_eez", ("romanian waters", "romanian territorial waters", "romanian eez",
                                             "romanian coast")),
    ("Bulgarian waters", "bulgaria_coast_eez", ("bulgarian waters", "bulgarian territorial waters", "bulgarian coast",
                                                "bulgarian eez")),
)
DIRECTION_ZONES = {
    "northwest": "odesa_snake_island", "west": "constanta_ro_eez", "southwest": "bulgaria_coast_eez",
    "north": "crimea_kerch", "northeast": "eastern_black_sea", "east": "eastern_black_sea",
    "southeast": "central_offshore", "south": "central_offshore",
}
_DIRECTION_RE = re.compile(
    r"\b(north[- ]?west|south[- ]?west|north[- ]?east|south[- ]?east|north|south|east|west)(?:ern)?\b"
    r"[^.;\n]{0,60}?\bblack sea\b")
_GENERIC_RE = re.compile(r"\bblack sea\b|\bkaradeniz\b|\bchorne more\b|\bchernoye more\b")


def normalize_text(text: str | None) -> str:
    """ASCII-fold (Constanța -> constanta, Şile -> sile), lowercase, collapse whitespace."""
    if not text:
        return ""
    folded = unicodedata.normalize("NFKD", text.replace("ı", "i").replace("İ", "I"))
    folded = "".join(ch for ch in folded if not unicodedata.combining(ch))
    return re.sub(r"\s+", " ", folded.lower()).strip()


@lru_cache(maxsize=1)
def _alias_index() -> tuple[re.Pattern[str], dict[str, tuple[str, object]]]:
    lookup: dict[str, tuple[str, object]] = {}
    for p in PLACES:
        for a in p.aliases:
            lookup[a] = ("place", p)
    for name, zone, aliases in REGIONS:
        for a in aliases:
            lookup.setdefault(a, ("region", (name, zone)))
    alternation = "|".join(re.escape(a) for a in sorted(lookup, key=len, reverse=True))
    return re.compile(rf"(?<![a-z0-9])(?:{alternation})(?![a-z0-9])"), lookup


@dataclass(frozen=True)
class GeoMatch:
    lat: float
    lon: float
    precision: str             # port_level | zone_centroid
    name: str
    zone: str | None
    candidates: tuple[str, ...]


_LOCATIVE = re.compile(r"\b(?:near|off|in|at|outside|close to|port of|coast of|waters of|waters off|around|"
                       r"over|hit|struck|attacked|strike on|attack on)\s+(?:the\s+)?(?:port of\s+|city of\s+)?$")
_ORIGIN_DEST = re.compile(r"\b(?:from|departing|departed|leaving|left|bound for|en route to|heading to|headed to|"
                          r"sailing to|sailed to|towards?|to)\s+(?:the\s+)?(?:port of\s+)?$")


def _context_score(before: str) -> int:
    """+2 when the place is introduced as the event location ("near Sulina", "off Odesa", "port of Izmail"),
    -2 when it is an origin or destination ("departing Constanta", "bound for Varna")."""
    if _ORIGIN_DEST.search(before):
        return -2
    return 2 if _LOCATIVE.search(before) else 0


def geocode_text(text: str | None) -> GeoMatch | None:
    norm = normalize_text(text)
    if not norm:
        return None
    pattern, lookup = _alias_index()
    places: dict[str, tuple[int, int, Place]] = {}      # name -> (best context score, first position, place)
    regions: list[tuple[str, str]] = []
    for m in pattern.finditer(norm):
        kind, obj = lookup[m.group(0)]
        if kind == "place":
            place = obj  # type: ignore[assignment]
            if place.exclude and re.search(place.exclude, norm):
                continue
            score = _context_score(norm[max(0, m.start() - 30):m.start()])
            prev = places.get(place.name)
            places[place.name] = (max(score, prev[0]) if prev else score, prev[1] if prev else m.start(), place)
        elif obj not in regions:
            regions.append(obj)  # type: ignore[arg-type]
    ranked = sorted(places.values(), key=lambda t: (-t[0], t[1]))
    candidates = tuple([t[2].name for t in ranked] + [r[0] for r in regions])
    if ranked:
        p = ranked[0][2]
        return GeoMatch(p.lat, p.lon, "port_level", p.name, geo.zone_of_point(p.lat, p.lon), candidates)
    d = _DIRECTION_RE.search(norm)
    if d:
        zone = DIRECTION_ZONES[d.group(1).replace("-", "").replace(" ", "")]
        lat, lon = geo.zone_anchor(zone)
        return GeoMatch(lat, lon, "zone_centroid", f"{d.group(1)} Black Sea", zone, candidates)
    if regions:
        name, zone = regions[0]
        lat, lon = geo.zone_anchor(zone)
        return GeoMatch(lat, lon, "zone_centroid", name, zone, candidates)
    return None


def mentions_black_sea(text: str | None) -> bool:
    return bool(_GENERIC_RE.search(normalize_text(text)))


def nearest_landmark(lat: float, lon: float) -> tuple[str, float]:
    best = min(PLACES, key=lambda p: geo.haversine_km(lat, lon, p.lat, p.lon))
    return best.name, round(geo.haversine_km(lat, lon, best.lat, best.lon), 1)


def dist_to_nearest_port_km(lat: float, lon: float) -> float:
    return round(min(geo.haversine_km(lat, lon, p.lat, p.lon) for p in PLACES if p.kind in PORT_KINDS), 1)


# ------------------------------------------------------------------ explicit coordinates
_HEMI_END = r"(?![A-Z])"
_DM_LAT = r"(?P<lad>\d{1,2})\s*[°º˚\-\s]\s*(?P<lam>\d{1,2}(?:[.,]\d+)?)\s*(?:['′’]\s*(?:(?P<las>\d{1,2}(?:[.,]\d+)?)\s*[\"″”]\s*)?)?(?P<lah>[NS])" + _HEMI_END
_DM_LON = r"(?P<lod>\d{1,3})\s*[°º˚\-\s]\s*(?P<lom>\d{1,2}(?:[.,]\d+)?)\s*(?:['′’]\s*(?:(?P<los>\d{1,2}(?:[.,]\d+)?)\s*[\"″”]\s*)?)?(?P<loh>[EW])" + _HEMI_END
_SEP = r"\s*(?:[,;/\-–—]|\s|LONG?\.?|LON\.?|AND)*\s*"
_COORD_PATTERNS = (
    re.compile(r"(?<![\d.])" + _DM_LAT + _SEP + _DM_LON),
    re.compile(r"(?<![\d.])(?P<la>\d{1,2}\.\d+)\s*°?\s*(?P<lah>[NS])" + _HEMI_END + _SEP
               + r"(?P<lo>\d{1,3}\.\d+)\s*°?\s*(?P<loh>[EW])" + _HEMI_END),
    re.compile(r"(?<![\d.])(?P<lac>\d{4}(?:\.\d+)?)(?P<lah>[NS])" + _HEMI_END + _SEP
               + r"(?P<loc>\d{5}(?:\.\d+)?)(?P<loh>[EW])" + _HEMI_END),
)


def _f(x: str | None) -> float:
    return float(x.replace(",", ".")) if x else 0.0


def _dms(d: str, m: str | None, s: str | None) -> float | None:
    deg, mins, secs = _f(d), _f(m), _f(s)
    return None if mins >= 60 or secs >= 60 else deg + mins / 60 + secs / 3600


def parse_coordinates(text: str | None) -> list[tuple[float, float]]:
    """Parse NAVAREA/NAVTEX-style positions: `42-53.9 N 30-00.8 E`, `41 55.13 N – 035 30.33 E`,
    `43 02.34N-031 34.81E`, `LAT 44-02.85N LONG 030-35.25E`, DMS with ° ' ", decimal, DDMM.m."""
    if not text:
        return []
    upper = text.upper()
    out: list[tuple[float, float]] = []
    for pattern in _COORD_PATTERNS:
        for m in pattern.finditer(upper):
            g = m.groupdict()
            if g.get("lad") is not None:
                lat, lon = _dms(g["lad"], g["lam"], g["las"]), _dms(g["lod"], g["lom"], g["los"])
            elif g.get("la") is not None:
                lat, lon = _f(g["la"]), _f(g["lo"])
            else:
                lac, loc = g["lac"], g["loc"]
                lat, lon = _dms(lac[:2], lac[2:], None), _dms(loc[:3], loc[3:], None)
            if lat is None or lon is None or lat > 90 or lon > 180:
                continue
            lat = -lat if g["lah"] == "S" else lat
            lon = -lon if g["loh"] == "W" else lon
            pt = (round(lat, 5), round(lon, 5))
            if pt not in out:
                out.append(pt)
        if out:
            break
    return out
