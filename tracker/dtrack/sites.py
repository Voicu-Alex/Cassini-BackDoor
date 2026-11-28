"""Protected sites, read from `sites.geojson` (hop 2 in docs/CONTRACTS.md)."""
from __future__ import annotations

import json
from dataclasses import dataclass

import numpy as np

from . import geo


@dataclass(frozen=True)
class Site:
    site_id: str
    name: str
    tier: int
    ring_m: float
    east: float          # centre of the site polygon, in the plane
    north: float
    category: str = ""
    score: float = 0.0


def _centroid(ring_en: np.ndarray) -> tuple[float, float]:
    """Area centroid of a closed polygon ring given as (k, 2) plane coordinates."""
    x, y = ring_en[:, 0], ring_en[:, 1]
    x1, y1 = np.roll(x, -1), np.roll(y, -1)
    cross = x * y1 - x1 * y
    area = cross.sum() / 2.0
    if abs(area) < 1e-6:                      # degenerate polygon: fall back to the mean
        return float(x.mean()), float(y.mean())
    return float(((x + x1) * cross).sum() / (6.0 * area)), float(((y + y1) * cross).sum() / (6.0 * area))


def load_sites(path: str) -> list[Site]:
    with open(path, encoding="utf-8") as handle:
        doc = json.load(handle)
    features = doc["features"] if doc.get("type") == "FeatureCollection" else [doc]
    sites = []
    for feature in features:
        props = feature["properties"]
        geometry = feature["geometry"]
        if geometry["type"] == "Polygon":
            lonlat = np.asarray(geometry["coordinates"][0], dtype=float)
        elif geometry["type"] == "Point":
            lonlat = np.asarray([geometry["coordinates"]], dtype=float)
        else:
            raise ValueError(f"site {props.get('site_id')}: unsupported geometry {geometry['type']}")
        east, north = geo.to_plane(lonlat[:, 1], lonlat[:, 0])
        ring = np.column_stack([east, north])
        if len(ring) > 1 and np.allclose(ring[0], ring[-1]):
            ring = ring[:-1]
        centre = _centroid(ring) if len(ring) >= 3 else (float(ring[:, 0].mean()), float(ring[:, 1].mean()))
        sites.append(Site(site_id=str(props["site_id"]), name=str(props.get("name", "")),
                          tier=int(props["tier"]), ring_m=float(props["ring_m"]),
                          east=centre[0], north=centre[1],
                          category=str(props.get("category", "")), score=float(props.get("score", 0.0))))
    return sites


def to_geojson(sites: list[Site], half_side_m: float = 250.0) -> dict:
    """Write sites as a FeatureCollection, each drawn as a square around its centre."""
    features = []
    for site in sites:
        corners = [(-1, -1), (1, -1), (1, 1), (-1, 1), (-1, -1)]
        ring = []
        for dx, dy in corners:
            lat, lon = geo.to_wgs(site.east + dx * half_side_m, site.north + dy * half_side_m)
            ring.append([round(float(lon), 6), round(float(lat), 6)])
        features.append({
            "type": "Feature",
            "properties": {"site_id": site.site_id, "name": site.name, "category": site.category,
                           "score": site.score, "tier": site.tier, "ring_m": site.ring_m},
            "geometry": {"type": "Polygon", "coordinates": [ring]},
        })
    return {"type": "FeatureCollection", "features": features}
