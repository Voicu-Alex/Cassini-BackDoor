import numpy as np

from dtrack import geo


def test_round_trip():
    lat, lon = 44.1733, 28.6383
    east, north = geo.to_plane(lat, lon)
    lat2, lon2 = geo.to_wgs(east, north)
    assert abs(lat2 - lat) < 1e-8 and abs(lon2 - lon) < 1e-8


def test_true_north_is_west_of_grid_north_in_dobrogea():
    """East of the central meridian (27 E) the meridians lean towards it, so a step due
    true north has a small westward component in the plane: grid = true - convergence."""
    lat, lon = 44.17, 28.65
    e0, n0 = geo.to_plane(lat, lon)
    e1, n1 = geo.to_plane(lat + 0.01, lon)
    grid_bearing = np.degrees(np.arctan2(e1 - e0, n1 - n0))
    gamma = geo.convergence_deg(lat, lon)
    assert 1.0 < gamma < 1.3
    assert abs(grid_bearing - (0.0 - gamma)) < 0.01


def test_distances_in_the_plane_are_metres():
    e0, n0 = geo.to_plane(44.0, 28.5)
    e1, n1 = geo.to_plane(44.0 + 1.0 / 60.0, 28.5)        # one arc minute of latitude
    assert abs(np.hypot(e1 - e0, n1 - n0) - 1852.0) < 3.0
