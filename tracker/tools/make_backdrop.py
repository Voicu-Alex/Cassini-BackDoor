"""Make data/backdrop_constanta.geojson: the sea, the lakes and the wetlands of the demo area.

The simulator uses it to keep simulated nodes on dry land and the figures use it as a
backdrop. It is derived from OpenStreetMap (ODbL): anything that shows it must credit
"© OpenStreetMap contributors".

    curl -A "<client name>" --data-urlencode 'data=[out:json][timeout:60];(
        way["natural"="water"](44.05,28.25,44.70,28.95);relation["natural"="water"](44.05,28.25,44.70,28.95);
        way["natural"="coastline"](44.05,28.25,44.70,28.95);
        way["natural"="wetland"](44.05,28.25,44.70,28.95);relation["natural"="wetland"](44.05,28.25,44.70,28.95);
        );out geom;' https://overpass-api.de/api/interpreter > water.json
    python tools/make_backdrop.py water.json data/backdrop_constanta.geojson

Shapes are simplified to about 40 m and small ponds are dropped.
"""
from __future__ import annotations

import json
import sys

import numpy as np

BBOX = (44.05, 28.25, 44.70, 28.95)        # south, west, north, east
TOLERANCE_DEG = 0.0004                     # about 40 m
MIN_AREA_KM2 = {"lake": 0.15, "wetland": 0.5}


def simplify(points: np.ndarray, tol: float) -> np.ndarray:
    """Douglas-Peucker on an open line."""
    keep = np.zeros(len(points), dtype=bool)
    keep[[0, -1]] = True
    stack = [(0, len(points) - 1)]
    while stack:
        a, b = stack.pop()
        if b - a < 2:
            continue
        p, q = points[a], points[b]
        seg = q - p
        length = np.hypot(*seg)
        rel = points[a + 1:b] - p
        dist = np.abs(rel[:, 0] * seg[1] - rel[:, 1] * seg[0]) / length if length > 0 else np.hypot(rel[:, 0], rel[:, 1])
        k = int(np.argmax(dist))
        if dist[k] > tol:
            keep[a + 1 + k] = True
            stack += [(a, a + 1 + k), (a + 1 + k, b)]
    return points[keep]


def stitch(lines: list[np.ndarray]) -> list[np.ndarray]:
    """Join lines that share end points into longer lines."""
    lines = [np.asarray(line, dtype=float) for line in lines if len(line) > 1]
    done = []
    while lines:
        cur = lines.pop()
        grown = True
        while grown:
            grown = False
            for i, other in enumerate(lines):
                if np.allclose(cur[-1], other[0]):
                    cur = np.vstack([cur, other[1:]])
                elif np.allclose(cur[-1], other[-1]):
                    cur = np.vstack([cur, other[::-1][1:]])
                elif np.allclose(cur[0], other[-1]):
                    cur = np.vstack([other, cur[1:]])
                elif np.allclose(cur[0], other[0]):
                    cur = np.vstack([other[::-1], cur[1:]])
                else:
                    continue
                lines.pop(i)
                grown = True
                break
        done.append(cur)
    return done


def area_km2(ring: np.ndarray) -> float:
    lat0 = np.radians(ring[:, 1].mean())
    x = ring[:, 0] * 111.32 * np.cos(lat0)
    y = ring[:, 1] * 110.57
    return float(abs(np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y)) / 2.0)


def close(ring: np.ndarray) -> np.ndarray:
    return ring if np.allclose(ring[0], ring[-1]) else np.vstack([ring, ring[:1]])


def main(src: str, dst: str) -> None:
    with open(src, encoding="utf-8") as handle:
        elements = json.load(handle)["elements"]
    features = []

    def geometry(way):
        return np.array([[p["lon"], p["lat"]] for p in way["geometry"]])

    coast = []
    for el in elements:
        natural = el.get("tags", {}).get("natural")
        if natural == "coastline":
            coast.append(geometry(el))
            continue
        kind = "lake" if natural == "water" else "wetland"
        if el["type"] == "way":
            rings = [geometry(el)]
        else:
            rings = stitch([geometry(m) for m in el["members"] if m.get("role") == "outer" and "geometry" in m])
        for ring in rings:
            if len(ring) < 4 or not np.allclose(ring[0], ring[-1], atol=1e-7):
                continue
            if area_km2(ring) < MIN_AREA_KM2[kind]:
                continue
            ring = close(simplify(ring, TOLERANCE_DEG))
            if len(ring) >= 4:
                features.append((kind, el.get("tags", {}).get("name", ""), ring))

    # the sea: everything east of the main coastline, closed along the edge of the box
    main_line = max(stitch(coast), key=len)
    if main_line[0, 1] > main_line[-1, 1]:
        main_line = main_line[::-1]                       # south to north
    south, west, north, east = BBOX
    inside = main_line[(main_line[:, 1] >= south - 0.05) & (main_line[:, 1] <= north + 0.05)]
    inside = simplify(inside, TOLERANCE_DEG)
    sea = np.vstack([inside, [[east + 0.3, inside[-1, 1]], [east + 0.3, inside[0, 1]]], inside[:1]])
    features.append(("sea", "Marea Neagră", sea))

    out = {"type": "FeatureCollection",
           "attribution": "© OpenStreetMap contributors (ODbL)",
           "features": [{"type": "Feature", "properties": {"kind": kind, "name": name},
                         "geometry": {"type": "Polygon", "coordinates": [np.round(ring, 5).tolist()]}}
                        for kind, name, ring in features]}
    with open(dst, "w", encoding="utf-8") as handle:
        json.dump(out, handle, ensure_ascii=False, separators=(",", ":"))
    kinds = [kind for kind, _, _ in features]
    print(f"{dst}: {kinds.count('sea')} sea, {kinds.count('lake')} lakes, {kinds.count('wetland')} wetlands, "
          f"{sum(len(r) for _, _, r in features)} points")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
