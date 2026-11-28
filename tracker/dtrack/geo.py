"""WGS84 <-> the metric plane in which the tracker computes.

The plane is UTM zone 35N (EPSG:32635), the projection named in docs/CONTRACTS.md.
A position is (east, north, height) in metres; heights pass through unchanged.

A bearing measured from true north is not a bearing in the plane. The two differ by
the grid convergence at that point (about +1.1 deg at Constanta, +1.9 deg at Sulina):

    grid_bearing = true_bearing - convergence
"""
from __future__ import annotations

import numpy as np
from pyproj import Proj, Transformer

CRS = "EPSG:32635"

_to_plane = Transformer.from_crs("EPSG:4326", CRS, always_xy=True)
_to_wgs = Transformer.from_crs(CRS, "EPSG:4326", always_xy=True)
_proj = Proj(CRS)


def to_plane(lat, lon):
    """(lat, lon) in degrees -> (east, north) in metres. Scalars or arrays."""
    east, north = _to_plane.transform(lon, lat)
    return east, north


def to_wgs(east, north):
    """(east, north) in metres -> (lat, lon) in degrees. Scalars or arrays."""
    lon, lat = _to_wgs.transform(east, north)
    return lat, lon


def convergence_deg(lat, lon):
    """Grid convergence in degrees at (lat, lon): true bearing minus grid bearing."""
    return _proj.get_factors(lon, lat).meridian_convergence


def convergence_rad_at(east, north) -> float:
    lat, lon = to_wgs(east, north)
    return float(np.radians(convergence_deg(lat, lon)))
