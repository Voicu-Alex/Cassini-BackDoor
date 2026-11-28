"""Worlds for the simulator: sites and acoustic nodes on flat ground.

Three worlds:

- `demo_world()`: five made-up sites and a regular node layout. Small and controlled;
  the statistics of the tracker are measured here.
- `dobrogea_world()`: the real sites of Module A (`module_a/out/sites.geojson`) around
  Constanța and Midia, with a made-up node layout.
- `plan_world()`: the real sites and Module A's real node plan
  (`module_a/out/nodes_plan.geojson`), for the whole of Dobrogea. `dtrack.redteam`
  judges the plan here.

The first two node layouts are not a plan. Both follow the same idea: nodes near the
sites, plus a double line of nodes across the approach from the north. Module A's plan
has no such line: its nodes stand around the sites, so a drone is first heard a few
kilometres from a site and there is little time to predict anything.

The ground is flat: every node sits at the same height and a drone's altitude is its
height above that plane.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from matplotlib.path import Path as _Outline

from .. import geo
from ..sites import Site, load_sites

_REPO = Path(__file__).resolve().parents[3]
SITES_FILE = _REPO / "module_a" / "out" / "sites.geojson"                   # hop 2 in docs/CONTRACTS.md
NODES_FILE = _REPO / "module_a" / "out" / "nodes_plan.geojson"             # hop 1 in docs/CONTRACTS.md
BACKDROP_FILE = Path(__file__).resolve().parents[2] / "data" / "backdrop_constanta.geojson"

ORIGIN_LAT, ORIGIN_LON = 44.45, 28.35      # an arbitrary point in central Dobrogea
NODE_ALT_M = 20.0                          # flat world: every node at the same height

# (dx_km, dy_km, tier) relative to the origin
_SITES = [(0.0, 0.0, 1), (14.0, -8.0, 1), (-12.0, -6.0, 2), (7.0, 11.0, 2), (-9.0, 9.0, 3)]


@dataclass(frozen=True)
class Node:
    node_id: str
    east: float
    north: float
    alt_m: float
    lat: float
    lon: float
    gamma: float            # grid convergence at the node, radians
    range_factor: float = 1.0   # this node's hearing range / the sensor's nominal range ("assumed" profile)

    @property
    def pos(self) -> np.ndarray:
        return np.array([self.east, self.north, self.alt_m])


@dataclass
class World:
    sites: list             # every site the tracker knows about
    nodes: list
    origin: tuple           # (east, north) of the origin in the plane
    targets: list | None = None     # sites the simulated attacker chooses from (None: all of them)
    name: str = "synthetic"

    def __post_init__(self):
        if self.targets is None:
            self.targets = list(self.sites)

    def local_km(self, east, north):
        return (np.asarray(east) - self.origin[0]) / 1000.0, (np.asarray(north) - self.origin[1]) / 1000.0

    def site(self, site_id: str) -> Site:
        return next(s for s in self.sites if s.site_id == site_id)


def _node(index: int, east: float, north: float) -> Node:
    lat, lon = geo.to_wgs(east, north)
    return Node(node_id=f"AC-{index:02d}", east=float(east), north=float(north), alt_m=NODE_ALT_M,
                lat=float(lat), lon=float(lon), gamma=float(np.radians(geo.convergence_deg(lat, lon))))


def demo_world(ring_nodes: int = 8, ring_radius_m: float = 4000.0, site_ring_m: float = 3000.0,
               picket: bool = True, picket_spacing_m: float = 3000.0, picket_north_m: float = 30000.0,
               picket_half_width_m: float = 24000.0, picket_rows: int = 2,
               picket_row_gap_m: float = 1500.0) -> World:
    e0, n0 = geo.to_plane(ORIGIN_LAT, ORIGIN_LON)
    sites = []
    for k, (dx, dy, tier) in enumerate(_SITES, start=1):
        sites.append(Site(site_id=f"S-{k:03d}", name=f"Synthetic site {k}", tier=tier, ring_m=site_ring_m,
                          east=e0 + dx * 1000.0, north=n0 + dy * 1000.0, category="synthetic"))
    points = []
    if picket:
        for row in range(picket_rows):
            shift = 0.5 * picket_spacing_m * (row % 2)
            xs = np.arange(-picket_half_width_m + shift, picket_half_width_m + 1.0, picket_spacing_m)
            points += [(e0 + x, n0 + picket_north_m - row * picket_row_gap_m) for x in xs]
    for site in sites:
        for k in range(ring_nodes):
            a = 2.0 * np.pi * (k + 0.5) / ring_nodes
            points.append((site.east + ring_radius_m * np.sin(a), site.north + ring_radius_m * np.cos(a)))
    nodes = [_node(i, e, n) for i, (e, n) in enumerate(points, start=1)]
    return World(sites=sites, nodes=nodes, origin=(float(e0), float(n0)))


# --- the real sites --------------------------------------------------------------
DOBROGEA_ORIGIN = (44.20, 28.60)                               # Constanța
DOBROGEA_AREA = {"lat": (44.05, 44.42), "lon": (28.30, 28.75)}  # Constanța, Midia, Mihail Kogălniceanu
DOBROGEA_LINE = ((44.560, 28.360), (44.560, 28.680))           # (lat, lon) ends of the northern line of nodes


def load_backdrop(path=BACKDROP_FILE) -> list[dict]:
    """Sea, lakes and wetlands of the demo area: [{"kind", "name", "lonlat", "en"}].
    Derived from OpenStreetMap (tools/make_backdrop.py); credit it wherever it is shown."""
    with open(path, encoding="utf-8") as handle:
        doc = json.load(handle)
    shapes = []
    for feature in doc["features"]:
        lonlat = np.asarray(feature["geometry"]["coordinates"][0], dtype=float)
        east, north = geo.to_plane(lonlat[:, 1], lonlat[:, 0])
        shapes.append({"kind": feature["properties"]["kind"], "name": feature["properties"]["name"],
                       "lonlat": lonlat, "en": np.column_stack([east, north])})
    return shapes


def on_dry_land(east, north, backdrop: list[dict], margin_m: float = 150.0) -> np.ndarray:
    """True where a point is outside every water shape, by at least the margin."""
    pts = np.column_stack([np.atleast_1d(east), np.atleast_1d(north)]).astype(float)
    wet = np.zeros(len(pts), dtype=bool)
    for shape in backdrop:
        outline = _Outline(shape["en"])
        # the sign of the radius that grows a path depends on its winding: try both
        wet |= outline.contains_points(pts, radius=margin_m) | outline.contains_points(pts, radius=-margin_m)
    return ~wet


def dobrogea_world(sites_path=SITES_FILE, site_node_spacing_m: float = 1500.0,
                   line=DOBROGEA_LINE, line_spacing_m: float = 3000.0, line_rows: int = 2,
                   line_row_gap_m: float = 1500.0) -> World:
    """The real sites, and a made-up node layout around Constanța and Midia.

    Nodes: one at each site of the area, thinned so that no two are closer than
    `site_node_spacing_m` (the more important site keeps its node); and a double line
    across the land approach from the north, 24 km north of the Midia refinery. Points
    of the line that fall in a lake are left out. There are no nodes at sea, so a
    drone arriving over the sea goes around the line.
    """
    sites = load_sites(str(sites_path))
    e0, n0 = geo.to_plane(*DOBROGEA_ORIGIN)
    lat, lon = geo.to_wgs(np.array([s.east for s in sites]), np.array([s.north for s in sites]))
    (lat_lo, lat_hi), (lon_lo, lon_hi) = DOBROGEA_AREA["lat"], DOBROGEA_AREA["lon"]
    inside = (lat >= lat_lo) & (lat <= lat_hi) & (lon >= lon_lo) & (lon <= lon_hi)
    targets = [s for s, ok in zip(sites, inside) if ok]

    points = []
    for site in sorted(targets, key=lambda s: (s.tier, -s.score, s.site_id)):
        if all(np.hypot(site.east - e, site.north - n) >= site_node_spacing_m for e, n in points):
            points.append((site.east, site.north))

    backdrop = load_backdrop()
    a = np.array(geo.to_plane(*line[0]), dtype=float)
    b = np.array(geo.to_plane(*line[1]), dtype=float)
    along = (b - a) / np.hypot(*(b - a))
    across = np.array([along[1], -along[0]])
    if across @ (np.array([e0, n0]) - a) < 0.0:
        across = -across                                   # the second row is on the side of the sites
    length = float(np.hypot(*(b - a)))
    for row in range(line_rows):
        shift = 0.5 * line_spacing_m * (row % 2)
        for x in np.arange(shift, length + 1.0, line_spacing_m):
            point = a + x * along + row * line_row_gap_m * across
            if on_dry_land(point[0], point[1], backdrop)[0]:
                points.append((float(point[0]), float(point[1])))

    nodes = [_node(i, e, n) for i, (e, n) in enumerate(points, start=1)]
    return World(sites=sites, nodes=nodes, origin=(float(e0), float(n0)), targets=targets, name="dobrogea")


# --- the real node plan ------------------------------------------------------------
def load_nodes(path=NODES_FILE, flat: bool = True) -> list:
    """The nodes of Module A's `nodes_plan.geojson` (hop 1), in plan order.

    flat: every node at NODE_ALT_M, as in the other worlds, so that a drone's altitude
    is its height above the nodes. Otherwise each node keeps the plan's `alt_m`."""
    with open(path, encoding="utf-8") as handle:
        features = json.load(handle)["features"]
    nodes = []
    for feature in features:
        p = feature["properties"]
        east, north = geo.to_plane(p["lat"], p["lon"])
        nodes.append(Node(node_id=str(p["node_id"]), east=float(east), north=float(north),
                          alt_m=NODE_ALT_M if flat else float(p["alt_m"]), lat=float(p["lat"]), lon=float(p["lon"]),
                          gamma=float(np.radians(geo.convergence_deg(p["lat"], p["lon"])))))
    return nodes


def plan_world(sites_path=SITES_FILE, nodes_path=NODES_FILE, flat: bool = True) -> World:
    """Module A's sites and Module A's node plan."""
    sites = load_sites(str(sites_path))
    e0, n0 = geo.to_plane(*DOBROGEA_ORIGIN)
    return World(sites=sites, nodes=load_nodes(nodes_path, flat), origin=(float(e0), float(n0)), name="plan")


def around(world: World, east: float, north: float, radius_m: float) -> World:
    """The same world with only the nodes within `radius_m` of a point (every site is kept)."""
    nodes = [n for n in world.nodes if np.hypot(n.east - east, n.north - north) <= radius_m]
    return World(sites=world.sites, nodes=nodes, origin=(float(east), float(north)), targets=world.targets,
                 name=world.name)
