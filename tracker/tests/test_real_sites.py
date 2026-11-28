"""Module A's real site file (hop 2) and the world built on it."""
import json

import numpy as np
import pytest

from dtrack import geo
from dtrack.predict import ForecastConfig, forecast
from dtrack.sim.world import SITES_FILE, dobrogea_world, load_backdrop, on_dry_land
from dtrack.sites import load_sites

pytestmark = pytest.mark.skipif(not SITES_FILE.exists(), reason="module_a/out/sites.geojson is not there")


def test_every_site_of_module_a_loads():
    with open(SITES_FILE, encoding="utf-8") as handle:
        n = len(json.load(handle)["features"])
    sites = load_sites(str(SITES_FILE))
    assert len(sites) == n and n > 50
    assert len({s.site_id for s in sites}) == n
    assert {s.tier for s in sites} <= {1, 2, 3} and all(s.ring_m > 0 for s in sites)
    lat, lon = geo.to_wgs(np.array([s.east for s in sites]), np.array([s.north for s in sites]))
    assert 43.5 < lat.min() and lat.max() < 45.6 and 27.5 < lon.min() and lon.max() < 30.0      # Dobrogea


def test_site_centre_is_the_centroid_of_its_polygon(tmp_path):
    lat0, lon0 = 44.3, 28.6
    e, n = geo.to_plane(lat0, lon0)
    ring = [geo.to_wgs(e + dx, n + dy) for dx, dy in ((-100, -300), (500, -300), (500, 300), (-100, 300), (-100, -300))]
    doc = {"type": "FeatureCollection", "features": [{
        "type": "Feature", "properties": {"site_id": "S-001", "name": "x", "tier": 2, "ring_m": 3000},
        "geometry": {"type": "Polygon", "coordinates": [[[float(lo), float(la)] for la, lo in ring]]}}]}
    path = tmp_path / "sites.geojson"
    path.write_text(json.dumps(doc))
    site = load_sites(str(path))[0]
    assert abs(site.east - (e + 200.0)) < 0.5 and abs(site.north - n) < 0.5


def test_forecast_copes_with_all_the_sites():
    sites = load_sites(str(SITES_FILE))
    refinery = next(s for s in sites if s.category == "refinery")
    rng = np.random.default_rng(0)
    n = 1500
    draw = np.column_stack([refinery.east + 60 * rng.standard_normal(n), refinery.north + 20000 + 60 * rng.standard_normal(n),
                            2 * rng.standard_normal(n), -45 + 2 * rng.standard_normal(n), np.zeros(n)])
    fc = forecast(draw, sites, [60, 300, 600], ForecastConfig(), rng, span_s=600.0)
    p, eta = fc.reach(0.0, 600.0)
    j = sites.index(refinery)
    assert p[j] > 0.8 and abs(eta[j] - (20000 - refinery.ring_m) / 45.0) < 40.0
    far = [k for k, s in enumerate(sites) if np.hypot(s.east - refinery.east, s.north - refinery.north) > 70000.0]
    assert far and p[far].max() == 0.0                  # nothing 70 km away can be reached in 10 minutes


def test_dobrogea_world_keeps_its_line_of_nodes_on_dry_land():
    world = dobrogea_world()
    assert set(s.site_id for s in world.targets) <= set(s.site_id for s in world.sites)
    assert 20 < len(world.targets) < len(world.sites)
    line = [n for n in world.nodes if n.lat > 44.5]
    assert len(line) >= 12
    backdrop = load_backdrop()
    assert on_dry_land([n.east for n in line], [n.north for n in line], backdrop, margin_m=0.0).all()
    xy = np.array([[n.east, n.north] for n in world.nodes])
    d = np.linalg.norm(xy[:, None] - xy[None], axis=2)
    np.fill_diagonal(d, np.inf)
    assert d.min() >= 1400.0


def test_land_and_water():
    backdrop = load_backdrop()
    def dry(lat, lon):
        e, n = geo.to_plane(lat, lon)
        return bool(on_dry_land(e, n, backdrop)[0])
    assert not dry(44.25, 28.60)        # Lake Siutghiol
    assert not dry(44.30, 28.80)        # the Black Sea
    assert dry(44.18, 28.63)            # Constanța
    assert dry(44.553, 28.564)          # Cogealac
