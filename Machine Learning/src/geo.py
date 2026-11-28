"""Geography: Black Sea marine/coastal mask, the 8 named zones, H3 res-4 helpers and distances.

Spatial model
-------------
* `SEA` - simplified Black Sea + Sea of Azov water polygon (~90 coastline vertices, +-5-10 km).
* `MASK` - SEA buffered by COASTAL_BUFFER_DEG (~25-33 km coastal strip) + the Danube Delta box,
  clipped to the bbox. A record is *in scope* only inside MASK, so inland events that fall in the
  bbox (e.g. Kherson, Anatolian interior) are excluded instead of polluting `central_offshore`.
* Named zones are explicit polygons (exported to data/reference/black_sea_zones.geojson). They are
  tested in priority order; anything in scope but outside all of them is `central_offshore`
  (which therefore also absorbs the Anatolian coast between Karasu and Hopa).
"""
from __future__ import annotations

import json
import math
from functools import lru_cache
from pathlib import Path

import h3
import shapely
from pyproj import Geod
from shapely.geometry import Point, Polygon, box, mapping
from shapely.ops import nearest_points, unary_union

from src.config import BBOX, COASTAL_BUFFER_DEG, H3_RES, OPEN_SEA_MIN_COAST_KM

# (lon, lat), clockwise from the northern Bosphorus entrance.
COASTLINE = [
    # Thrace & Bulgaria (northwards)
    (29.12, 41.22), (28.62, 41.36), (28.10, 41.63), (27.98, 41.88), (28.03, 41.98), (27.76, 42.27),
    (27.70, 42.42), (27.47, 42.48), (27.64, 42.56), (27.73, 42.66), (27.90, 42.70), (27.89, 42.88),
    (27.92, 43.20), (28.16, 43.40), (28.47, 43.36), (28.60, 43.54), (28.58, 43.75),
    # Romania & Danube Delta
    (28.58, 43.81), (28.66, 44.17), (28.68, 44.34), (28.98, 44.68), (29.62, 44.88), (29.73, 45.16),
    (29.77, 45.33), (29.75, 45.62),
    # Ukraine: Budjak, Odesa gulf, Kinburn, Tendra, Karkinit Bay
    (30.10, 45.86), (30.46, 46.07), (30.66, 46.30), (30.75, 46.48), (31.02, 46.62), (31.55, 46.61),
    (31.52, 46.52), (31.50, 46.32), (32.00, 46.12), (32.60, 46.08), (33.65, 46.03), (32.90, 45.85),
    (32.50, 45.35),
    # Crimea (west -> south -> Kerch Strait)
    (33.37, 45.19), (33.52, 44.62), (33.74, 44.39), (34.17, 44.49), (34.41, 44.67), (34.97, 44.84),
    (35.38, 45.03), (35.84, 45.00), (36.20, 45.03), (36.43, 45.10), (36.47, 45.36), (36.63, 45.45),
    # Sea of Azov loop
    (35.95, 45.47), (35.40, 45.30), (34.82, 46.17), (35.38, 46.37), (36.80, 46.75), (37.55, 47.10),
    (38.90, 47.21), (39.25, 47.15), (38.27, 46.70), (38.17, 46.05), (37.75, 45.75), (37.38, 45.30),
    (36.68, 45.38),
    # Taman -> Caucasus coast (southwards)
    (36.72, 45.21), (36.65, 45.12), (37.32, 44.89), (37.79, 44.72), (38.08, 44.56), (39.07, 44.10),
    (39.72, 43.58), (39.92, 43.43), (40.27, 43.28), (41.02, 43.00), (41.47, 42.71), (41.56, 42.39),
    (41.67, 42.15), (41.64, 41.64), (41.55, 41.52),
    # Anatolian coast (westwards)
    (41.42, 41.40), (40.52, 41.03), (39.72, 41.00), (38.39, 40.92), (37.88, 40.98), (37.29, 41.13),
    (36.33, 41.29), (35.95, 41.73), (35.20, 41.80), (35.15, 42.02), (33.76, 41.98), (33.00, 41.89),
    (32.39, 41.75), (31.79, 41.46), (31.42, 41.28), (30.69, 41.10), (29.61, 41.18),
]

ZONE_LABELS = {
    "danube_delta_border": "Danube Delta / Sulina - Sf. Gheorghe - RO/UA river-sea border",
    "constanta_ro_eez": "Constanta Port & Romanian EEZ (incl. Neptun Deep)",
    "bulgaria_coast_eez": "Bulgarian Coast & EEZ (Kaliakra - Varna - Burgas)",
    "odesa_snake_island": "Odesa - Snake Island Maritime Corridor",
    "crimea_kerch": "Crimea Coast - Kerch Strait - Sea of Azov",
    "eastern_black_sea": "Eastern Black Sea Ports (Novorossiysk - Tuapse - Sochi - Batumi)",
    "bosphorus_north": "Northern Bosphorus Approaches & Turkish Strait Entry",
    "central_offshore": "Central Black Sea / High Seas & Anatolian coast (fallback)",
}
ZONE_IDS = tuple(ZONE_LABELS)

# Priority order matters only on shared edges; polygons are (lon, lat).
_NAMED_ZONE_COORDS: dict[str, list[tuple[float, float]]] = {
    "odesa_snake_island": [(29.00, 45.65), (29.95, 45.65), (29.95, 45.05), (31.90, 45.05), (31.90, 47.00), (29.00, 47.00)],
    "danube_delta_border": [(28.00, 44.75), (29.95, 44.75), (29.95, 45.65), (28.00, 45.65)],
    "constanta_ro_eez": [(28.00, 43.73), (28.65, 43.73), (31.30, 43.45), (31.30, 45.05), (29.95, 45.05),
                         (29.95, 44.75), (28.00, 44.75)],
    "bulgaria_coast_eez": [(27.30, 41.95), (28.30, 41.95), (29.60, 42.55), (31.20, 43.05), (31.30, 43.45),
                           (28.65, 43.73), (27.30, 43.73)],
    "bosphorus_north": [(27.30, 40.80), (30.40, 40.80), (30.40, 41.80), (28.30, 41.95), (27.30, 41.95)],
    "crimea_kerch": [(31.90, 44.00), (36.90, 44.00), (36.90, 45.15), (39.60, 45.15), (39.60, 47.35), (31.90, 47.35)],
    "eastern_black_sea": [(36.90, 42.60), (39.50, 42.20), (41.20, 41.55), (42.10, 41.45), (42.10, 45.15),
                          (36.90, 45.15)],
}

BBOX_POLY = box(*BBOX)
SEA = Polygon(COASTLINE)
COAST_LINE = SEA.exterior
DANUBE_BOX = box(28.0, 44.75, 29.95, 45.65)
MASK = unary_union([SEA.buffer(COASTAL_BUFFER_DEG, quad_segs=8), DANUBE_BOX]).intersection(BBOX_POLY)
NAMED_ZONES = {z: Polygon(c) for z, c in _NAMED_ZONE_COORDS.items()}
ZONE_POLYS = {**NAMED_ZONES, "central_offshore": BBOX_POLY.difference(unary_union(list(NAMED_ZONES.values())))}
for _g in (SEA, MASK, BBOX_POLY, *ZONE_POLYS.values()):
    shapely.prepare(_g)

_GEOD = Geod(ellps="WGS84")
EARTH_R_KM = 6371.0088


def in_bbox(lat: float, lon: float) -> bool:
    lon_min, lat_min, lon_max, lat_max = BBOX
    return lat_min <= lat <= lat_max and lon_min <= lon <= lon_max


def in_scope(lat: float, lon: float) -> bool:
    """Inside the bbox AND the marine/coastal mask."""
    return in_bbox(lat, lon) and bool(shapely.intersects_xy(MASK, lon, lat))


def zone_of_point(lat: float, lon: float, require_mask: bool = True) -> str | None:
    if not in_bbox(lat, lon) or (require_mask and not shapely.intersects_xy(MASK, lon, lat)):
        return None
    for zone, poly in NAMED_ZONES.items():
        if shapely.intersects_xy(poly, lon, lat):
            return zone
    return "central_offshore"


@lru_cache(maxsize=None)
def zone_anchor(zone: str) -> tuple[float, float]:
    """A representative (lat, lon) inside zone ∩ mask, used for region-level geocodes."""
    pt = ZONE_POLYS[zone].intersection(MASK).representative_point()
    return round(pt.y, 4), round(pt.x, 4)


@lru_cache(maxsize=None)
def zone_area_km2(zone: str) -> float:
    """Geodesic area of the in-scope (masked) part of a zone."""
    return abs(_GEOD.geometry_area_perimeter(ZONE_POLYS[zone].intersection(MASK))[0]) / 1e6


# ------------------------------------------------------------------ H3
def cell_of(lat: float, lon: float) -> str:
    return h3.latlng_to_cell(lat, lon, H3_RES)


@lru_cache(maxsize=None)
def cell_center(cell: str) -> tuple[float, float]:
    lat, lon = h3.cell_to_latlng(cell)
    return round(lat, 5), round(lon, 5)


def cell_polygon(cell: str) -> Polygon:
    return Polygon([(lng, lat) for lat, lng in h3.cell_to_boundary(cell)])


def _cells_touching(geom) -> set[str]:
    core = set(h3.h3shape_to_cells(h3.geo_to_h3shape(mapping(geom)), H3_RES))
    ring = {n for c in core for n in h3.grid_disk(c, 1)}
    return {c for c in core | ring if cell_polygon(c).intersects(geom)}


@lru_cache(maxsize=1)
def bbox_cells() -> frozenset[str]:
    """Res-4 cells intersecting the bbox (GPSJam raw filter)."""
    return frozenset(_cells_touching(BBOX_POLY))


@lru_cache(maxsize=1)
def h3_universe() -> tuple[str, ...]:
    """Analysis universe: res-4 cells intersecting the marine/coastal mask with centroid in bbox."""
    return tuple(sorted(c for c in _cells_touching(MASK) if in_bbox(*cell_center(c))))


@lru_cache(maxsize=None)
def cell_zone(cell: str) -> str:
    """Zone of an H3 cell by centroid. A *land* centroid that falls outside every named polygon (edge
    cells of the coastal strip, e.g. inland of Galati) takes the nearest named zone within ~0.5 deg
    instead of the `central_offshore` sea fallback."""
    lat, lon = cell_center(cell)
    zone = zone_of_point(lat, lon, require_mask=False) or "central_offshore"
    if zone == "central_offshore" and not shapely.intersects_xy(SEA, lon, lat):
        pt = Point(lon, lat)
        name, dist = min(((z, poly.distance(pt)) for z, poly in NAMED_ZONES.items()), key=lambda t: t[1])
        if dist <= 0.5:
            return name
    return zone


def neighbors(cell: str, k: int = 1) -> set[str]:
    return set(h3.grid_disk(cell, k)) - {cell}


# ------------------------------------------------------------------ distances / surface class
def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * EARTH_R_KM * math.asin(math.sqrt(a))


def nearest_coast_point(lat: float, lon: float) -> tuple[float, float]:
    _, on_coast = nearest_points(Point(lon, lat), COAST_LINE)
    return on_coast.y, on_coast.x


def dist_to_coast_km(lat: float, lon: float) -> float:
    return haversine_km(lat, lon, *nearest_coast_point(lat, lon))


def surface_type(lat: float, lon: float) -> str:
    """`open_sea` = on water and >= OPEN_SEA_MIN_COAST_KM from shore, else `coastal_border`."""
    on_water = bool(shapely.intersects_xy(SEA, lon, lat))
    return "open_sea" if on_water and dist_to_coast_km(lat, lon) >= OPEN_SEA_MIN_COAST_KM else "coastal_border"


def export_reference_geojson(path: Path) -> Path:
    features = [
        {"type": "Feature", "properties": {"zone": z, "label": ZONE_LABELS[z],
                                           "area_km2_in_mask": round(zone_area_km2(z), 1)},
         "geometry": mapping(ZONE_POLYS[z].intersection(MASK))}
        for z in ZONE_IDS
    ]
    features.append({"type": "Feature", "properties": {"layer": "marine_coastal_mask"}, "geometry": mapping(MASK)})
    features.append({"type": "Feature", "properties": {"layer": "sea_polygon"}, "geometry": mapping(SEA)})
    features.append({"type": "Feature", "properties": {"layer": "bbox"}, "geometry": mapping(BBOX_POLY)})
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"type": "FeatureCollection", "features": features}), encoding="utf-8")
    return path
