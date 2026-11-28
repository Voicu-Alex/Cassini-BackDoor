"""Module A: critical-site risk map for Dobrogea. Run from the repo root: python module_a/build.py
Method: module_a/README.md. Decisions: docs/decisions/0019-0027, 0036-0040 and 0054.
`--map-only` redraws out/map.html from out/ (and the sensors from out/nodes_plan.geojson) without the Monte Carlo."""
import csv, glob, json, math, sys, time, zipfile
from pathlib import Path

import numpy as np
import requests
import shapely
from pyproj import Transformer
from shapely.geometry import LineString, MultiPoint, Point, Polygon, mapping, shape
from shapely.ops import polygonize, transform, unary_union

A = Path(__file__).resolve().parent
ROOT, RAW, OUT = A.parent, A / "raw", A / "out"
ML = ROOT / "Machine Learning" / "data"
RNG = np.random.default_rng(42)
RNG_B = np.random.default_rng(7)  # bootstrap CIs, kept apart so the Monte Carlo draws don't change
N_MC = 10_000
CUTOFF = "2026-08-01"
DATA_END = "2026-11-27"  # end of the C1 run; ages and the zone window count back from here
HALF_LIFE, ZONE_DAYS, ZONE_KM = 60, 30, 15  # decision 0040, placeholders

TO_UTM = Transformer.from_crs(4326, 32635, always_xy=True).transform  # CONTRACTS: metric work in UTM 35N
TO_MOLL = Transformer.from_crs(32635, "ESRI:54009", always_xy=True).transform  # GHSL grid
UTM_TO_LL = Transformer.from_crs(32635, 4326, always_xy=True).transform

# ---------------------------------------------------------------- fetch
OVERPASS = ["https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter"]
AREA = '(area["name"="Constanța"]["admin_level"="4"];area["name"="Tulcea"]["admin_level"="4"];)->.d;'
Q_SITES = f"""[out:json][timeout:240];{AREA}(
 nwr["industrial"~"refinery|oil|chemical|fuel|gas|heating_station|port"](area.d);
 nwr["man_made"~"storage_tank|wastewater_plant|water_works|compressor_station"](area.d);
 nwr["power"="plant"](area.d);
 nwr["power"="substation"]["voltage"~"(110|220|400|750)000"](area.d);
 nwr["landuse"~"port|military"](area.d); nwr["harbour"="yes"](area.d); nwr["seamark:type"="harbour"](area.d);
 nwr["name"~"^Portul"](area.d); nwr["military"="airfield"](area.d);
 nwr["amenity"="hospital"](area.d); nwr["barrier"="border_control"](area.d);
 way["bridge"="yes"]["highway"~"motorway|trunk|primary"](area.d); way["bridge"="yes"]["railway"="rail"](area.d);
);out body geom;"""
Q_PLACES = f'[out:json][timeout:120];{AREA}node["place"~"city|town|village"](area.d);out body;'
NEPTUN_IDS = (1551365072, 1551365079)  # decision 0038: unconfirmed Neptun Deep onshore near Tuzla
Q_EXTRA = (f'[out:json][timeout:180];{AREA}(nwr["landuse"="harbour"](area.d);nwr["industrial"="shipyard"](area.d);'
           f'way(id:{",".join(map(str, NEPTUN_IDS))}););out body geom;')
UA_BBOX = "(45.15,28.15,45.55,29.80)"  # Ukrainian Danube bank: Reni, Izmail, Kiliia, Vylkove, Ust-Dunaisk (judge 5)
Q_UA = Q_SITES.replace(AREA, "").replace(
    ");out body geom;", ' nwr["landuse"="harbour"](area.d); nwr["industrial"="shipyard"](area.d);\n);out body geom;'
).replace("(area.d)", UA_BBOX)
GHSL = ("https://jeodpp.jrc.ec.europa.eu/ftp/jrc-opendata/GHSL/GHS_POP_GLOBE_R2023A/GHS_POP_E2025_GLOBE_R2023A_54009_100/"
        "V1-0/tiles/GHS_POP_E2025_GLOBE_R2023A_54009_100_V1_0_R4_C21.zip")


def overpass(query, path):
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))["elements"]
    for attempt in range(6):
        url = OVERPASS[attempt % 2]
        r = requests.post(url, data={"data": query}, headers={"User-Agent": "dobrogea-shield-module-a/0.1"}, timeout=300)
        if r.ok and r.text.lstrip().startswith("{"):
            path.write_text(r.text, encoding="utf-8")
            return r.json()["elements"]
        print(f"overpass busy ({r.status_code}), retry in {10 * 2 ** attempt}s", file=sys.stderr)
        time.sleep(10 * 2 ** attempt)
    sys.exit("Overpass unavailable; rerun later")


def population_grid():
    """Dobrogea crop of GHSL 2025 population, 100 m Mollweide. Returns (pop, x0, y0, res)."""
    cache = RAW / "pop_crop.npz"
    if not cache.exists():
        import tifffile
        z = RAW / "ghsl.zip"
        if not z.exists():
            z.write_bytes(requests.get(GHSL, timeout=600).content)
        with zipfile.ZipFile(z) as f:
            name = next(n for n in f.namelist() if n.endswith(".tif"))
            f.extract(name, RAW)
        with tifffile.TiffFile(RAW / name) as t:
            page = t.pages[0]
            res = page.tags["ModelPixelScaleTag"].value[0]
            tx, ty = page.tags["ModelTiepointTag"].value[3:5]
            arr = page.asarray()
        to_moll = Transformer.from_crs(4326, "ESRI:54009", always_xy=True).transform
        xs, ys = zip(*[to_moll(lon, lat) for lon in (27.0, 30.3) for lat in (43.5, 45.8)])
        c0, c1 = int((min(xs) - tx) // res), int((max(xs) - tx) // res) + 1
        r0, r1 = int((ty - max(ys)) // res), int((ty - min(ys)) // res) + 1
        crop = np.clip(arr[r0:r1, c0:c1], 0, None).astype("float32")  # nodata is negative
        np.savez_compressed(cache, pop=crop, x0=tx + c0 * res, y0=ty - r0 * res, res=res)
    d = np.load(cache)
    return d["pop"], float(d["x0"]), float(d["y0"]), float(d["res"])


def pop_within(geom_utm, grid):
    pop, x0, y0, res = grid
    g = transform(TO_MOLL, geom_utm)
    minx, miny, maxx, maxy = g.bounds
    c0, c1 = max(int((minx - x0) // res), 0), int((maxx - x0) // res) + 1
    r0, r1 = max(int((y0 - maxy) // res), 0), int((y0 - miny) // res) + 1
    sub = pop[r0:r1, c0:c1]
    cx = x0 + (np.arange(c0, c0 + sub.shape[1]) + 0.5) * res
    cy = y0 - (np.arange(r0, r0 + sub.shape[0]) + 0.5) * res
    X, Y = np.meshgrid(cx, cy)
    return float(sub[shapely.contains_xy(g, X, Y)].sum())


# ---------------------------------------------------------------- sites
CATEGORIES = ["nuclear_plant", "refinery", "fuel_storage", "gas_facility", "thermal_plant", "wind_farm", "solar_farm",
              "substation", "port", "bridge", "water_treatment", "wastewater_plant", "hospital", "border_crossing"]


def category(t):
    name = t.get("name", "").lower()
    if t.get("landuse") == "military" or t.get("military") or "militar" in name:
        return "military"
    if t.get("power") == "plant":
        src = t.get("plant:source", "")
        if "eolian" in name or "wind" in name or src == "wind":
            return "wind_farm"  # "Parc Eolian Babadag II" is tagged gas in OSM
        return {"nuclear": "nuclear_plant", "solar": "solar_farm", "gas": "thermal_plant", "oil": "thermal_plant",
                "coal": "thermal_plant"}.get(src)
    ind, mm = t.get("industrial", ""), t.get("man_made", "")
    if t.get("landuse") == "harbour" or ind == "shipyard":
        return "port"  # decision 0038
    if ind == "refinery" or (ind == "oil" and "rafin" in name):
        return "refinery"
    if ind in ("oil", "fuel"):
        return "fuel_storage"
    if ind == "gas" or mm == "compressor_station":
        return "gas_facility"
    if ind == "heating_station":
        return "thermal_plant"
    if mm == "storage_tank":
        return None if t.get("content") == "water" else "tank"
    if ind == "port" or t.get("landuse") == "port" or t.get("harbour") or t.get("seamark:type") == "harbour" or name.startswith("portul"):
        return "port"
    if t.get("power") == "substation":
        return "substation"
    if mm == "wastewater_plant" or "epurare" in name:
        return "wastewater_plant"
    if mm == "water_works" or ind:
        # shortcut: small pumping stations are dropped, only treatment plants and sources are sites
        return "water_treatment" if any(k in name for k in ("uzina", "tratare", "captare", "sursa")) else None
    if t.get("amenity") == "hospital":
        return "hospital"
    if t.get("barrier") == "border_control":
        return "border_crossing"
    if t.get("bridge"):
        return "bridge"
    return None


def geometry(e):
    """OSM element -> shapely geometry in UTM 35N."""
    if e["type"] == "node":
        g = Point(e["lon"], e["lat"])
    elif e["type"] == "way":
        pts = [(p["lon"], p["lat"]) for p in e["geometry"]]
        g = Polygon(pts) if len(pts) > 3 and pts[0] == pts[-1] else LineString(pts)
    else:
        lines = [LineString([(p["lon"], p["lat"]) for p in m["geometry"]]) for m in e.get("members", [])
                 if m["type"] == "way" and m.get("role") == "outer" and len(m.get("geometry", [])) > 1]
        g = unary_union(list(polygonize(unary_union(lines)))) if lines else None
        if g is None or g.is_empty:
            pts = [(p["lon"], p["lat"]) for m in e.get("members", []) for p in m.get("geometry", [])]
            pts += [(m["lon"], m["lat"]) for m in e.get("members", []) if "lon" in m]
            g = MultiPoint(pts).convex_hull if pts else None
    return shapely.make_valid(transform(TO_UTM, g)) if g is not None and not g.is_empty else None


def as_polygon(g, line_buffer=30):
    if g.geom_type in ("Point", "MultiPoint") or g.area == 0:
        g = g.buffer(line_buffer if g.length else 50)
    return g if g.geom_type == "Polygon" else g.convex_hull  # shortcut: contract says Polygon, so multipart -> hull


def merge(items):
    """Union intersecting geometries of one category; keep the longest name and the highest voltage."""
    groups = []
    for g, name, volt in items:
        hit = [i for i, (gg, _, _) in enumerate(groups) if gg.intersects(g)]
        for i in sorted(hit, reverse=True):
            gg, nn, vv = groups.pop(i)
            name = (name if g.area >= gg.area else nn) or name or nn  # name of the largest part
            g, volt = g.union(gg), max(volt, vv)
        groups.append((g, name, volt))
    return groups


def parts(g):
    return list(getattr(g, "geoms", [g]))


KEEP = {  # minimum size after merge (shortcut: drops minor assets, see decision 0021)
    "solar_farm": lambda g: g.area >= 10e4, "wastewater_plant": lambda g: g.area >= 1e4,
    "water_treatment": lambda g: g.area >= 0.5e4, "gas_facility": lambda g: g.area >= 1e4,
    "thermal_plant": lambda g: g.area >= 1e4,  # drops district-heating substations ("punct termic"), decision 0039
    "bridge": lambda g: g.length / 2 >= 300,
}


def sites_from_osm(elements):
    cats = {c: [] for c in CATEGORIES + ["military"]}
    tanks = []
    for e in elements:
        t = e.get("tags", {})
        c, g = category(t), geometry(e)
        if not c or g is None:
            continue
        if c == "tank":
            tanks.append(g)
        else:
            volt = max((int(v) for v in t.get("voltage", "0").split(";") if v.isdigit()), default=0)
            cats[c].append((g.buffer(30) if c == "bridge" else as_polygon(g), t.get("name", ""), volt))
    # tank farms: clusters of >= 5 tanks within 150 m of each other
    for blob in parts(unary_union([t.buffer(150) for t in tanks])):
        members = [t for t in tanks if blob.intersects(t)]
        if len(members) >= 5:
            cats["fuel_storage"].append((unary_union(members).convex_hull.buffer(20), "", 0))
    out, military = [], [g for g, _, _ in merge(cats.pop("military"))]
    refineries = unary_union([g for g, _, _ in cats["refinery"]]) if cats["refinery"] else Polygon()
    for c, items in cats.items():
        for g, name, volt in merge(items):
            if c == "fuel_storage" and refineries.contains(g.centroid):
                continue  # tank farm inside the refinery is part of the refinery
            if c in KEEP and not KEEP[c](g):
                continue
            if any(m.contains(g.centroid) for m in military):
                continue  # military assets are context only (plan §9.2)
            out.append({"category": c, "geom": as_polygon(g), "name": name, "volt": volt})
    return out, military


# ---------------------------------------------------------------- criteria (placeholders: decision 0022)
C2_HAZARD = {"nuclear_plant": 1.0, "refinery": 0.9, "fuel_storage": 0.9, "gas_facility": 0.7, "thermal_plant": 0.7,
             "port": 0.6, "substation": 0.5, "water_treatment": 0.4, "bridge": 0.3, "wastewater_plant": 0.3,
             "hospital": 0.2, "wind_farm": 0.2, "border_crossing": 0.2, "solar_farm": 0.1}
C3_VALUE = {"nuclear_plant": 1.0, "refinery": 0.9, "port": 0.9, "gas_facility": 0.7, "fuel_storage": 0.7,
            "thermal_plant": 0.6, "wind_farm": 0.5, "bridge": 0.5, "substation": 0.4, "hospital": 0.4,
            "water_treatment": 0.4, "solar_farm": 0.3, "border_crossing": 0.3, "wastewater_plant": 0.2}
C4_CASCADE = {"nuclear_plant": 1.0, "refinery": 0.8, "port": 0.8, "gas_facility": 0.6, "water_treatment": 0.6,
              "thermal_plant": 0.5, "hospital": 0.5, "bridge": 0.5, "substation": 0.4, "fuel_storage": 0.4,
              "wind_farm": 0.3, "border_crossing": 0.2, "wastewater_plant": 0.2, "solar_farm": 0.1}
NAMED = {  # name substring -> overrides, each justified in decision 0022
    "Cernavodă": {"C4": 1.0, "C7": 1.0}, "Petromidia": {"C4": 1.0, "C7": 0.6},
    "Portul Constanța": {"C4": 1.0, "C7": 0.9}, "Oil Terminal": {"C4": 0.8, "C7": 0.5},
    "Fântânele": {"C4": 0.6, "C7": 0.4}, "Isaccea": {"C7": 0.6},
}
C7_BASE = {"nuclear_plant": 1.0, "port": 0.5, "refinery": 0.5, "bridge": 0.3, "hospital": 0.3, "border_crossing": 0.3}


def criteria(s, grid, military):
    g, c = s["geom"], s["category"]
    crit = {"pop": pop_within(g.buffer(3000), grid), "C2": C2_HAZARD[c], "C3": C3_VALUE[c], "C4": C4_CASCADE[c],
            "C7": C7_BASE.get(c, 0.1)}
    if c == "substation":  # transmission level cascades further
        crit["C4"] = 0.8 if s["volt"] >= 400_000 else 0.6 if s["volt"] >= 220_000 else crit["C4"]
    for key, over in NAMED.items():
        if key.lower() in s["name"].lower():
            crit.update(over)
    # public info only: armed guard at the nuclear plant; being next to a barracks is not protection from drones
    crit["C6"] = 0.5 if c == "nuclear_plant" else 0.0
    return crit




# ---------------------------------------------------------------- threat surface (decisions 0023, 0037)
BORDER = [(45.47, 28.21), (45.44, 28.30), (45.30, 28.43), (45.24, 28.62), (45.22, 28.72), (45.33, 28.85),
          (45.42, 29.29), (45.40, 29.59), (45.43, 29.73)]  # shortcut: hand-traced Danube/Chilia border, ~1 km accuracy
COAST = [(45.43, 29.73), (45.16, 29.73), (44.90, 29.62), (44.68, 29.00), (44.50, 28.80), (44.34, 28.70),
         (44.17, 28.66), (44.03, 28.64), (43.80, 28.59), (43.74, 28.58)]  # shortcut: hand-traced coast
BORDER_L = transform(TO_UTM, LineString([(lon, lat) for lat, lon in BORDER]))
COAST_L = transform(TO_UTM, LineString([(lon, lat) for lat, lon in COAST]))
UA_SIDE = Polygon([(lon, lat) for lat, lon in BORDER if lon >= 28.24] + [(29.9, 46.0), (28.24, 46.0)])  # north of the
# border line and east of the Prut mouth, so Giurgiulești (Moldova) is left out
GENERIC = ("Danube River, Romania (general)", "Danube, Romania (general)", "Danube Delta, Romania (general)", "(unresolved)")
CONF_W = {"high": 1.0, "medium": 0.6, "low": 0.3}
H_KM, FLOOR = 20.0, 0.2  # GDELT places county-level news at the town centre, so the kernel is wide
REACH_W = (0.4, 0.2, 0.2, 0.2)  # border/coast, C1 watchlist, C1 hotspots, dark vessels (decision 0037, placeholder)
MIX = 0.8  # T mixes 0.8 Reach + 0.2 Spillover (decision 0037, placeholder)


def load_incidents():
    rows = []
    for line in open(ML / "processed" / "incidents_corpus.jsonl", encoding="utf-8"):
        r = json.loads(line)
        if (r["threat_category"] in ("uav_usv_drone", "vessel_attack", "terrorism_sabotage") and r.get("lat")
                and 43.5 < r["lat"] < 45.8 and 27.0 < r["lon"] < 30.3 and not any(g in r["title"] for g in GENERIC)):
            x, y = TO_UTM(r["lon"], r["lat"])
            rows.append((x, y, CONF_W.get(r["confidence"], 0.3), r["timestamp_utc"][:10]))
    return rows


def load_cells():
    """C1 watchlist cells, hotspot cells and dark vessels as arrays of (x, y, weight 0-1)."""
    rd = lambda f: csv.DictReader(open(ML / "outputs" / f, encoding="utf-8"))
    xy = lambda r, la="centroid_lat", lo="centroid_lon": TO_UTM(float(r[lo]), float(r[la]))
    watch = [(*xy(r), float(r["expected_hit_rate"] or 0)) for r in rd("next_week_watchlist.csv")
             if r["target"] in ("incident", "drone")]
    hot = [(*xy(r), float(r["hotspot_score"] or 0) / 100) for r in rd("h3_hotspots.csv")]
    dark = [(*xy(r, "lat", "lon"), 1.0) for r in rd("sar_vessel_scan.csv")
            if r["ais_checked"] == "True" and r["ais_matched"] == "False" and "(control)" not in r["target"]]
    return [np.array(c, dtype=float).reshape(-1, 3) for c in (watch, hot, dark)]


def d2_km(xy, pts):
    return ((xy[:, None, 0] - pts[None, :, 0]) ** 2 + (xy[:, None, 1] - pts[None, :, 1]) ** 2) / 1e6


def norm(v):
    return v / v.max() if v.max() > 0 else v


class Threat:
    """Reach, Spillover and their mix T at a set of points; cheap to recompute for any bandwidth and floor."""

    def __init__(self, xy, incidents, cells, ref=DATA_END):
        from datetime import date
        age = lambda d: (date.fromisoformat(ref) - date.fromisoformat(d)).days
        inc = np.array([(x, y, w * 0.5 ** (age(d) / HALF_LIFE)) for x, y, w, d in incidents]).reshape(-1, 3)
        self.di, self.wi = d2_km(xy, inc[:, :2]), inc[:, 2]
        self.cells = [(d2_km(xy, c[:, :2]), c[:, 2]) for c in cells]
        pts = [Point(p) for p in xy]
        self.db = np.array([BORDER_L.distance(p) for p in pts]) / 1e3
        self.dc = np.array([COAST_L.distance(p) for p in pts]) / 1e3

    def spill(self, h=H_KM):
        return norm(np.exp(-self.di / (2 * h * h)) @ self.wi)

    def reach(self, h=H_KM):
        hc = max(h, 30.0)  # an H3 res-4 cell is ~22 km across
        parts = [np.maximum(np.exp(-self.db / 30), 0.6 * np.exp(-self.dc / 30))]
        parts += [(np.exp(-d2 / (2 * hc * hc)) * w).max(1) if w.size else np.zeros(len(self.db)) for d2, w in self.cells]
        return norm(sum(k * p for k, p in zip(REACH_W, parts)))

    def __call__(self, h=H_KM, floor=FLOOR, reach=None, spill=None):
        r = self.reach(h) if reach is None else reach
        s = self.spill(h) if spill is None else spill
        return floor + (1 - floor) * norm(MIX * r + (1 - MIX) * s)


# ---------------------------------------------------------------- weights (decision 0020)
RI4 = 0.90
PLACEHOLDER_W = np.array([0.25, 0.20, 0.15, 0.15]) / 0.75  # plan §9.4 starting weights for C1-C4, renormalised


def ahp():
    from fractions import Fraction
    mats = []
    for f in sorted(glob.glob(str(A / "ahp" / "*.csv"))):
        rows = [r[1:] for r in csv.reader(open(f, encoding="utf-8"))][1:]
        upper = [(i, j, rows[i][j].strip()) for i in range(4) for j in range(i + 1, 4)]
        if f.endswith("template.csv") or any(not v for _, _, v in upper):
            continue  # unfilled matrices are skipped
        m = np.ones((4, 4))
        for i, j, v in upper:
            m[i, j] = float(Fraction(v))  # cells may be written as 1/3
            assert 1 / 9 <= m[i, j] <= 9, f"{f}: Saaty scale is 1/9..9"
            m[j, i] = 1 / m[i, j]
        mats.append(m)
    if not mats:
        return PLACEHOLDER_W, None, 0
    g = np.exp(np.mean([np.log(m) for m in mats], axis=0))  # element-wise geometric mean (AIJ)
    vals, vecs = np.linalg.eig(g)
    i = np.argmax(vals.real)
    w = np.abs(vecs[:, i].real)
    return w / w.sum(), (vals[i].real - 4) / 3 / RI4, len(mats)


# ---------------------------------------------------------------- score
W7 = 0.1
NAMES = {"Reach": "reach", "Spillover": "spillover", "C1": "population", "C2": "hazard", "C3": "value",
         "C4": "cascade", "C6": "protection", "C7": "symbolic"}


def cons_need(C, w):
    return (w[0] * C["C1"] + w[1] * C["C2"] + w[2] * C["C3"] + w[3] * C["C4"]) * (1 - 0.5 * C["C6"])


def score(C, T, w, w7=W7):
    return 100 * ((1 - w7) * T * cons_need(C, w) + w7 * C["C7"])


def score_additive(C, T):
    return 100 * (0.25 * C["C1"] + 0.20 * C["C2"] + 0.15 * C["C3"] + 0.15 * C["C4"] + 0.15 * T
                  + 0.05 * (1 - C["C6"]) + 0.05 * C["C7"])


def variant(term, C, R, Sp, threat, w, how="drop"):
    """Score with one term dropped (ablation) or set to its median (counterfactual for the 'why' line)."""
    C, R, Sp, w, w7 = dict(C), R, Sp, np.array(w, float), W7
    if how == "median":
        if term == "Reach":
            R = np.full_like(R, np.median(R))
        elif term == "Spillover":
            Sp = np.full_like(Sp, np.median(Sp))
        else:
            C[term] = np.full_like(C[term], np.median(C[term]))
    elif term == "Reach":
        R = np.zeros_like(R)
    elif term == "Spillover":
        Sp = np.zeros_like(Sp)
    elif term in ("C1", "C2", "C3", "C4"):
        w[int(term[1]) - 1] = 0
        w = w / w.sum()
    elif term == "C6":
        C["C6"] = np.zeros_like(C["C6"])
    elif term == "C7":
        w7 = 0.0
    return score(C, threat(reach=R, spill=Sp), w, w7)


def tiers(S, t1, t2, override):
    return np.where(override | (S >= t1), 1, np.where(S >= t2, 2, 3))


def qtiers(S, override):
    return tiers(S, np.percentile(S, 85), np.percentile(S, 50), override)


def auc(score_, label):
    from scipy.stats import rankdata
    pos, n1 = label.astype(bool), label.sum()
    n0 = len(label) - n1
    if n1 == 0 or n0 == 0:
        return float("nan")
    r = rankdata(score_)
    return float((r[pos].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def boot(scores, label, n=2000):
    """95% bootstrap CIs (resampling sites) for each AUC, and for AUC(first) - AUC(k), paired."""
    idx = RNG_B.integers(0, len(label), (n, len(label)))
    a = np.array([[auc(s[i], label[i]) for s in scores] for i in idx])
    a = a[~np.isnan(a).any(1)]
    ci = lambda v: (float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5)))
    return [ci(a[:, k]) for k in range(len(scores))], [ci(a[:, 0] - a[:, k]) for k in range(len(scores))]


def redteam(C, dl, tier):
    attack = (0.4 * C["C2"] + 0.3 * C["C3"] + 0.3 * C["C7"]) * np.exp(-dl / 40)
    at = qtiers(attack, np.zeros(len(attack), bool))
    return at, [i for i in range(len(tier)) if abs(int(at[i]) - int(tier[i])) >= 2]


def criteria_arrays(sites):
    col = lambda k: np.array([s[k] for s in sites], dtype=float)
    pop, area, n = col("pop"), np.array([s["geom"].area for s in sites]), len(sites)
    C = {k: col(k) for k in ("C2", "C4", "C6", "C7")}
    C["C1"] = np.log1p(pop) / np.log1p(max(pop.max(), 1))
    C["C3"] = 0.5 * col("C3") + 0.5 * (np.argsort(np.argsort(area)) / max(n - 1, 1))  # category value + size percentile
    return C


def extra_elements():
    """Harbours, shipyards and the unconfirmed Tuzla site (decision 0038); the two Tuzla ways become one site."""
    els = overpass(Q_EXTRA, RAW / "osm_extra.json")
    tuzla = [e for e in els if e["id"] in NEPTUN_IDS]
    els = [e for e in els if e["id"] not in NEPTUN_IDS]
    if tuzla:
        els.append({"type": "relation", "id": 0, "members": [{"type": "way", "role": "outer", "geometry": e["geometry"]}
                                                             for e in tuzla],
                    "tags": {"industrial": "gas", "name": "industrial site near Tuzla (unconfirmed Neptun Deep onshore)"}})
    return els


# ---------------------------------------------------------------- main
def main():
    RAW.mkdir(exist_ok=True)
    OUT.mkdir(exist_ok=True)
    elements = overpass(Q_SITES, RAW / "osm.json") + extra_elements()
    places = [e for e in overpass(Q_PLACES, RAW / "places.json") if "name" in e.get("tags", {})]
    grid = population_grid()
    sites, military = sites_from_osm(elements)
    place_xy = [(Point(TO_UTM(p["lon"], p["lat"])), p["tags"]) for p in places]
    for s in sites:
        if not s["name"]:
            near = min(place_xy, key=lambda p: p[0].distance(s["geom"]), default=(None, {"name": "Dobrogea"}))[1]
            s["name"] = f"{s['category'].replace('_', ' ')} near {near['name']}"
        s.update(criteria(s, grid, military))
    sites.sort(key=lambda s: (s["category"], s["name"]))
    n = len(sites)
    C = criteria_arrays(sites)
    override = (C["C2"] >= 1.0) | ((C["C2"] >= 0.9) & (C["C1"] >= 0.7))  # nuclear, and plan §9.4 override

    xy = np.array([s["geom"].centroid.coords[0] for s in sites])
    incidents, cells = load_incidents(), load_cells()
    threat = Threat(xy, incidents, cells)
    R, Sp = threat.reach(), threat.spill()
    T = threat(reach=R, spill=Sp)
    w, cr, n_ahp = ahp()
    S = score(C, T, w)
    t1, t2 = np.percentile(S, 85), np.percentile(S, 50)  # decision 0022: tiers by quantile of the base run
    tier = tiers(S, t1, t2, override)

    # uncertainty: weights ~ Dirichlet around w, bandwidth ~ U(12, 30) km, floor ~ U(0.1, 0.3)
    ranks = np.empty((N_MC, n), dtype=np.int32)
    in_t1 = np.zeros(n)
    W = RNG.dirichlet(w * 50, N_MC)
    H, F = RNG.uniform(12, 30, N_MC), RNG.uniform(0.1, 0.3, N_MC)
    for i in range(N_MC):
        Si = score(C, threat(H[i], F[i]), W[i])
        ranks[i] = np.argsort(np.argsort(-Si)) + 1
        in_t1 += tiers(Si, t1, t2, override) == 1
    p_t1 = in_t1 / N_MC
    r05, r95 = np.percentile(ranks, 5, axis=0).astype(int), np.percentile(ranks, 95, axis=0).astype(int)

    # "why" line: the two terms whose change to the regional median would cut the score the most
    delta = np.stack([S - variant(t, C, R, Sp, threat, w, "median") for t in NAMES], axis=1)
    val = {"Reach": R, "Spillover": Sp, **C}
    keys = list(NAMES)
    why = [", ".join(f"{NAMES[keys[k]]} {val[keys[k]][i]:.2f}" for k in np.argsort(-delta[i])[:2]) for i in range(n)]

    # sites.geojson, exactly the contract (docs/CONTRACTS.md, hop 2)
    feats = []
    for i, s in enumerate(sites):
        geom = transform(UTM_TO_LL, s["geom"]).simplify(0.00005)
        feats.append({"type": "Feature", "geometry": mapping(geom), "properties": {
            "site_id": f"S-{i + 1:03d}", "name": s["name"], "category": s["category"],
            "C": {"C1": round(C["C1"][i], 3), "C2": C["C2"][i], "C3": round(C["C3"][i], 3), "C4": C["C4"][i],
                  "C5": round(T[i], 3), "C6": C["C6"][i], "C7": C["C7"][i]},
            "score": round(float(S[i]), 2), "tier": int(tier[i]), "rank_p05": int(r05[i]), "rank_p95": int(r95[i]),
            "p_tier1": round(float(p_t1[i]), 3), "ring_m": {1: 5000, 2: 3000, 3: 1000}[int(tier[i])]}})
    fc = {"type": "FeatureCollection", "features": feats}
    validate(fc)
    (OUT / "sites.geojson").write_text(json.dumps(fc, ensure_ascii=False), encoding="utf-8")

    spill = spillover(places, grid, incidents, cells)
    (OUT / "spillover.geojson").write_text(json.dumps(spill, ensure_ascii=False), encoding="utf-8")
    zones = zones_of_interest(sites, xy, tier, incidents)
    (OUT / "zones_of_interest.geojson").write_text(json.dumps(zones, ensure_ascii=False), encoding="utf-8")

    ctx = dict(sites=sites, xy=xy, C=C, R=R, Sp=Sp, T=T, S=S, tier=tier, p_t1=p_t1, r05=r05, r95=r95, threat=threat,
               incidents=incidents, cells=cells, w=w, cr=cr, n_ahp=n_ahp, t1=t1, t2=t2, override=override, why=why,
               grid=grid)
    report = judges(ctx)
    (OUT / "report.md").write_text(report, encoding="utf-8")
    (OUT / "why.json").write_text(json.dumps({f["properties"]["site_id"]: why[i] for i, f in enumerate(feats)},
                                             ensure_ascii=False, indent=0), encoding="utf-8")  # for --map-only (0054)
    make_map(fc, military, spill, cells, incidents, why, zones)
    print(report)


def validate(fc):
    """Judge 4: schema check against docs/CONTRACTS.md, sites.geojson."""
    assert fc["type"] == "FeatureCollection" and fc["features"]
    ids = set()
    for f in fc["features"]:
        p, g = f["properties"], f["geometry"]
        assert f["type"] == "Feature" and g["type"] == "Polygon" and g["coordinates"][0], p.get("site_id")
        assert set(p) == {"site_id", "name", "category", "C", "score", "tier", "rank_p05", "rank_p95", "p_tier1", "ring_m"}
        assert p["site_id"] not in ids and isinstance(p["name"], str) and p["name"]
        ids.add(p["site_id"])
        assert p["category"] in CATEGORIES
        assert set(p["C"]) == {f"C{i}" for i in range(1, 8)} and all(0 <= v <= 1 for v in p["C"].values())
        assert 0 <= p["score"] <= 100 and p["tier"] in (1, 2, 3) and 0 <= p["p_tier1"] <= 1
        assert 1 <= p["rank_p05"] <= p["rank_p95"] <= len(fc["features"]) and p["ring_m"] > 0
        lon, lat = g["coordinates"][0][0]
        assert 27 < lon < 30.5 and 43.5 < lat < 45.8


def spillover(places, grid, incidents, cells):
    """Settlements near the Danube border scored by population x Spillover (decisions 0024, 0037)."""
    pts = [(p, Point(TO_UTM(p["lon"], p["lat"]))) for p in places]
    pts = [(p, q) for p, q in pts if BORDER_L.distance(q) <= 20_000 and p["tags"].get("place") in ("village", "town", "city")]
    if not pts:
        return {"type": "FeatureCollection", "features": []}
    xy = np.array([q.coords[0] for _, q in pts])
    T = Threat(xy, incidents, cells).spill()
    pop = np.array([pop_within(q.buffer(1000), grid) for _, q in pts])
    sc = 100 * T * np.log1p(pop) / np.log1p(max(pop.max(), 1))
    feats = [{"type": "Feature", "geometry": {"type": "Point", "coordinates": [p["lon"], p["lat"]]},
              "properties": {"name": p["tags"]["name"], "place": p["tags"]["place"], "pop_1km": int(pop[i]),
                             "T": round(float(T[i]), 3), "spillover_score": round(float(sc[i]), 1),
                             "border_km": round(BORDER_L.distance(q) / 1e3, 1)}}
             for i, (p, q) in enumerate(pts)]
    feats.sort(key=lambda f: -f["properties"]["spillover_score"])
    return {"type": "FeatureCollection", "features": feats}


def zones_of_interest(sites, xy, tier, incidents):
    """Sites with a filtered incident within ZONE_KM in the last ZONE_DAYS (decision 0040). Not part of the score."""
    from datetime import date, timedelta
    start = (date.fromisoformat(DATA_END) - timedelta(days=ZONE_DAYS)).isoformat()
    recent = [(x, y, d) for x, y, _, d in incidents if start <= d <= DATA_END]
    feats = []
    if recent:
        dist = np.sqrt(d2_km(xy, np.array([(x, y) for x, y, _ in recent])))
        for i in np.where(dist.min(1) <= ZONE_KM)[0]:
            near = dist[i] <= ZONE_KM
            lon, lat = UTM_TO_LL(*xy[i])
            feats.append({"type": "Feature", "geometry": {"type": "Point", "coordinates": [round(lon, 5), round(lat, 5)]},
                          "properties": {"site_id": f"S-{i + 1:03d}", "name": sites[i]["name"], "tier": int(tier[i]),
                                         "incidents_window": int(near.sum()),
                                         "last_incident_utc": max(d for (_, _, d), k in zip(recent, near) if k),
                                         "nearest_km": round(float(dist[i].min()), 1)}})
    return {"type": "FeatureCollection", "window_start_utc": start, "window_end_utc": DATA_END, "features": feats}


def strike_check(w, grid):
    """Judge 5 data: Ukrainian-bank assets scored by Cons x Need, labelled struck if a sourced strike lies within 200 m."""
    ref = A / "ref" / "ukraine_danube_strikes.csv"
    if not ref.exists():
        return None
    rows = list(csv.DictReader(open(ref, encoding="utf-8")))
    assets, _ = sites_from_osm(overpass(Q_UA, RAW / "osm_ua.json"))
    assets = [a for a in assets if UA_SIDE.contains(transform(UTM_TO_LL, a["geom"].centroid))]
    for a in assets:
        a.update(criteria(a, grid, []))
    pts = [Point(TO_UTM(float(r["lon"]), float(r["lat"]))) for r in rows]
    label = np.array([any(a["geom"].distance(p) <= 200 for p in pts) for a in assets], int)
    located = sum(any(a["geom"].distance(p) <= 200 for a in assets) for p in pts)
    return dict(assets=assets, C=criteria_arrays(assets), label=label, n_rows=len(rows), located=located)


def fmt(v, ci):
    return f"{v:.3f} [{ci[0]:.3f}, {ci[1]:.3f}]"


def judges(c):
    sites, xy, C, S, tier, threat, w = c["sites"], c["xy"], c["C"], c["S"], c["tier"], c["threat"], c["w"]
    L = [f"# Module A run report\n\nPass bars pre-registered in decision 0036. AUCs carry 95% bootstrap CIs "
         f"(2,000 resamples of sites).\n\nSites: {len(sites)}. Tier thresholds (85th / 50th percentile of the base score): "
         f"{c['t1']:.1f} / {c['t2']:.1f}. Tiers: " + ", ".join(f"T{k}={int((tier == k).sum())}" for k in (1, 2, 3)) + ".\n"]
    verdict = {}

    # Judge 1: Spillover term only, time split
    pre = [r for r in c["incidents"] if r[3] < CUTOFF]
    post = np.array([(x, y) for x, y, _, d in c["incidents"] if d >= CUTOFF]).reshape(-1, 2)
    sp_pre = Threat(xy, pre, c["cells"], ref=CUTOFF).spill()
    label = (np.sqrt(d2_km(xy, post)).min(1) <= 15).astype(int) if len(post) else np.zeros(len(xy), int)
    rows = {"Spillover (pre-cutoff incidents)": sp_pre, "distance to border only": -threat.db,
            "full site score (info; Reach uses whole-year C1 cells)": S}
    a = {k: auc(v, label) for k, v in rows.items()}
    ci, dci = boot(list(rows.values()), label)
    verdict[1] = a["Spillover (pre-cutoff incidents)"] > a["distance to border only"]
    L.append(f"\n## Judge 1: Spillover back-test\n\nSpillover built from {len(pre)} incidents before {CUTOFF}; label = a "
             f"filtered incident after the cutoff within 15 km ({len(post)} incidents, {label.sum()} of {len(label)} sites "
             "positive).\n\n| Ranking | AUC [95% CI] | Spillover minus this [95% CI] |\n|---|---|---|\n"
             + "".join(f"| {k} | {fmt(a[k], ci[j])} | {'' if j == 0 else f'{dci[j][0]:+.3f} to {dci[j][1]:+.3f}'} |\n"
                       for j, k in enumerate(rows))
             + f"\n**{'PASS' if verdict[1] else 'FAIL'}** (bar: Spillover AUC above distance-to-border). "
             + ("The paired CI of the difference includes 0, so the edge is not significant.\n" if dci[1][0] <= 0 <= dci[1][1]
                else "\n"))

    # Judge 2
    t1m = tier == 1
    robust = float((c["p_t1"][t1m] > 0.9).mean()) if t1m.any() else float("nan")
    verdict[2] = robust >= 0.8
    L.append(f"\n## Judge 2: stability and consistency\n\nTier 1 sites with p_tier1 > 0.9: {robust:.0%} "
             f"(**{'PASS' if verdict[2] else 'FAIL'}**, bar 80%).\n\n"
             + (f"AHP from {c['n_ahp']} team matrices: CR = {c['cr']:.3f} ({'PASS' if c['cr'] < 0.10 else 'FAIL'}).\n"
                if c["n_ahp"] else "AHP: no team matrix filled in yet (module_a/ahp/). **PENDING**; placeholder weights.\n")
             + "Weights C1-C4: " + ", ".join(f"{x:.3f}" for x in w) + "\n")

    # Judge 3: red team
    dl = np.minimum(threat.db, threat.dc)
    at, dis = redteam(C, dl, tier)
    verdict[3] = len(dis) <= 5
    L.append(f"\n## Judge 3: red team\n\nAttacker ranking = payoff (0.4 hazard + 0.3 value + 0.3 symbolic) x exp(-distance "
             f"to the border or coast / 40 km). Sites two tiers apart: {len(dis)} (**{'PASS' if verdict[3] else 'FAIL'}**, "
             "bar 5).\n\n| Site | Category | Our tier | Attacker tier | Why |\n|---|---|---|---|---|\n")
    for i in dis:
        pay = 0.4 * C["C2"][i] + 0.3 * C["C3"][i] + 0.3 * C["C7"][i]
        why = ("override (nuclear or hazard+population)" if c["override"][i] else
               f"we rank it higher ({c['why'][i]}); attacker payoff only {pay:.2f}" if at[i] > tier[i] else
               f"attacker ranks it higher: payoff {pay:.2f} at {dl[i]:.0f} km; ours: {c['why'][i]}")
        L.append(f"| S-{i + 1:03d} {sites[i]['name']} | {sites[i]['category']} | {tier[i]} | {at[i]} | {why} |\n")

    L.append("\n## Judge 4: schema\n\nsites.geojson passed the contract check in build.py `validate()` (**PASS**).\n")
    verdict[4] = True

    # Judge 5: strike targets on the Ukrainian Danube bank
    sk = strike_check(w, c["grid"])
    if sk is None:
        L.append("\n## Judge 5: strike targets\n\n**NOT RUN**: module_a/ref/ukraine_danube_strikes.csv is missing.\n")
        verdict[5] = None
    else:
        cn = cons_need(sk["C"], w)
        a5 = auc(cn, sk["label"])
        ci5, _ = boot([cn], sk["label"])
        powered = sk["located"] >= 10
        verdict[5] = (a5 >= 0.75 and ci5[0][0] > 0.5) if powered else None
        L.append(f"\n## Judge 5: strike targets (Ukrainian Danube bank)\n\n{sk['n_rows']} sourced strikes in "
                 f"module_a/ref/ukraine_danube_strikes.csv, {sk['located']} within 200 m of one of {len(sk['assets'])} "
                 f"OSM assets ({sk['label'].sum()} assets struck). Score = Cons x Need only; Reach is treated as uniform "
                 f"at this scale and C7 is Romania-specific.\n\nAUC {fmt(a5, ci5[0])}: **"
                 + ("UNDERPOWERED** (fewer than 10 located strikes; bar not tested)" if not powered else
                    f"{'PASS' if verdict[5] else 'FAIL'}** (bar: AUC >= 0.75 and CI lower bound > 0.5)") + ".\n")

    # Judge 6: "why" lines (the screenshot half is checked by eye, see report footer)
    missing = [i for i in range(len(sites)) if tier[i] == 1 and not c["why"][i]]
    verdict[6] = not missing
    L.append(f"\n## Judge 6: readability\n\nTier 1 sites without a 'why' line: {len(missing)} "
             f"(**{'PASS' if verdict[6] else 'FAIL'}** for the data half). The map half is checked on a screenshot of map.html.\n")

    # Ablation
    L.append("\n## Ablation: what drives the ranking\n\nEach row drops one term and re-tiers by the same quantile rule.\n\n"
             "| Dropped | Sites changing tier | Red-team disagreements | Full-score AUC vs post-cutoff incidents"
             + (" | Strike AUC |" if sk else " |") + "\n|---|---|---|---" + ("|---|" if sk else "|") + "\n")
    for t in NAMES:
        Sa = variant(t, C, c["R"], c["Sp"], threat, w)
        ta = qtiers(Sa, c["override"])
        row = f"| {NAMES[t]} | {int((ta != tier).sum())} | {len(redteam(C, dl, ta)[1])} | {auc(Sa, label):.3f}"
        if sk:
            wa = np.array(w, float)
            Ca = dict(sk["C"])
            if t in ("C1", "C2", "C3", "C4"):
                wa[int(t[1]) - 1] = 0
                wa /= wa.sum()
            elif t == "C6":
                Ca["C6"] = np.zeros_like(Ca["C6"])
            row += f" | {auc(cons_need(Ca, wa), sk['label']):.3f}" if t not in ("Reach", "Spillover", "C7") else " | n/a"
        L.append(row + " |\n")

    L.append("\n## Top 20\n\n| Rank | Site | Category | Score | Tier | p_tier1 | Rank 5-95% | Why |\n|---|---|---|---|---|---|---|---|\n")
    for r, i in enumerate(np.argsort(-S)[:20], 1):
        f = sites[i]
        L.append(f"| {r} | S-{i + 1:03d} {f['name']} | {f['category']} | {S[i]:.1f} | {tier[i]} | {c['p_t1'][i]:.2f} | "
                 f"{c['r05'][i]}-{c['r95'][i]} | {c['why'][i]} |\n")
    summary = " · ".join(f"{k}: {'PASS' if v else 'PENDING/UNDERPOWERED' if v is None else 'FAIL'}" for k, v in verdict.items())
    L.insert(1, f"\n**Checks:** {summary}\n")
    return "".join(L)


HIDE_INSIDE = 0.9  # map: hide a Tier 2 ring when this share of it lies inside the Tier 1 area (decision 0051)
TIER_COL = {1: "#b10026", 2: "#fd8d3c", 3: "#969696"}  # blue is kept for sensors only (decision 0054)


def refresh_map():
    """Redraw map.html from the files in out/, without the Monte Carlo (decision 0054). place_nodes.py calls this."""
    rd = lambda n: json.loads((OUT / n).read_text(encoding="utf-8"))  # noqa: E731
    fc = rd("sites.geojson")
    why = rd("why.json")
    military = sites_from_osm(overpass(Q_SITES, RAW / "osm.json") + extra_elements())[1]
    make_map(fc, military, rd("spillover.geojson"), load_cells(), load_incidents(),
             [why.get(f["properties"]["site_id"], "") for f in fc["features"]], rd("zones_of_interest.geojson"))


def zone_layer(group, geom, sites_in, color, label, fill_opacity=0.0, weight=2):
    import folium
    for part in getattr(geom, "geoms", [geom]):
        inside = [s for s in sites_in if part.contains(Point(s["c"]))]
        names = ", ".join(s["name"] for s in inside[:6]) + (f" and {len(inside) - 6} more" if len(inside) > 6 else "")
        folium.GeoJson(mapping(transform(UTM_TO_LL, part.simplify(20))), tooltip=f"{label}: {len(inside)} sites<br>{names}",
                       style_function=lambda _, c=color, o=fill_opacity, wt=weight: {
                           "color": c, "weight": wt, "fill": o > 0, "fillColor": c, "fillOpacity": o}).add_to(group)


def make_map(fc, military, spill, cells, incidents, why, zones):
    """One map for sites, risk context and, when place_nodes.py has run, the sensors (decisions 0051, 0054)."""
    import folium
    import h3
    # OSM refuses file:// pages and CARTO now needs a key, so Esri light gray + imagery (decisions 0026, 0027)
    esri = "https://server.arcgisonline.com/ArcGIS/rest/services/{}/MapServer/tile/{{z}}/{{y}}/{{x}}"
    m = folium.Map(tiles=None)
    folium.TileLayer(esri.format("Canvas/World_Light_Gray_Base"), name="Light gray (Esri)", max_zoom=16,
                     attr="Tiles &copy; Esri | Sites &copy; OpenStreetMap contributors | DEM &copy; Copernicus").add_to(m)
    folium.TileLayer(esri.format("World_Imagery"), name="Satellite (Esri)", max_zoom=18, show=False,
                     attr="Tiles &copy; Esri, Maxar, Earthstar Geographics").add_to(m)
    folium.TileLayer(esri.format("Canvas/World_Light_Gray_Reference"), name="Place names", overlay=True, max_zoom=16,
                     attr="Esri").add_to(m)
    nodes_f, extra_f = OUT / "nodes_plan.geojson", OUT / "nodes_map.json"
    nodes = json.loads(nodes_f.read_text(encoding="utf-8"))["features"] if nodes_f.exists() else []
    extra = json.loads(extra_f.read_text(encoding="utf-8")) if nodes and extra_f.exists() else {}
    sea_f = OUT / "sea_nodes.geojson"
    buoys = json.loads(sea_f.read_text(encoding="utf-8"))["features"] if sea_f.exists() else []

    # risk context, off at start so the sensor reach stays readable
    poly = h3.LatLngPoly([(43.65, 27.2), (45.6, 27.2), (45.6, 29.9), (43.65, 29.9)])
    hexes = list(h3.polygon_to_cells(poly, 6))
    T = Threat(np.array([TO_UTM(*h3.cell_to_latlng(c)[::-1]) for c in hexes]), incidents, cells)()
    g = folium.FeatureGroup("Threat surface (T)", show=False)
    for c, t in zip(hexes, T):
        folium.Polygon([list(p) for p in h3.cell_to_boundary(c)], weight=0, fill=True, fill_color="#555555",
                       fill_opacity=float(0.5 * (t - T.min()) / (T.max() - T.min() + 1e-9))).add_to(g)
    g.add_to(m)
    g = folium.FeatureGroup("Military (context only)", show=False)
    for mg in military:
        folium.GeoJson(mapping(transform(UTM_TO_LL, mg).simplify(0.0002)), style_function=lambda _: {
            "color": "#252525", "weight": 1.5, "dashArray": "2 4", "fill": False}).add_to(g)
    g.add_to(m)

    # merged protection zones (decision 0051)
    sites = [{**{k: f["properties"][k] for k in ("name", "tier", "ring_m")},
              "c": transform(TO_UTM, shape(f["geometry"])).centroid.coords[0]} for f in fc["features"]]
    ring = lambda s: Point(s["c"]).buffer(s["ring_m"], 64)  # noqa: E731
    t1, t2 = [s for s in sites if s["tier"] == 1], [s for s in sites if s["tier"] == 2]
    red = unary_union([ring(s) for s in t1])
    t2_shown = [s for s in t2 if ring(s).intersection(red).area / ring(s).area < HIDE_INSIDE]
    orange = unary_union([ring(s) for s in t2_shown]) if t2_shown else None
    if nodes:
        horizon = nodes[0]["properties"]["acoustic_horizon_m"]
        reach = unary_union([Point(TO_UTM(f["properties"]["lon"], f["properties"]["lat"])).buffer(horizon, 48)
                             for f in nodes])
        g = folium.FeatureGroup(f"Sensor reach ({horizon / 1000:.2f} km, merged)")
        folium.GeoJson(mapping(transform(UTM_TO_LL, reach.simplify(20))), style_function=lambda _: {
            "color": "#257de0", "weight": 1, "fillColor": "#257de0", "fillOpacity": 0.25}).add_to(g)
        g.add_to(m)
    g = folium.FeatureGroup("Tier 1 area, red fill", show=False)
    zone_layer(g, red, t1, TIER_COL[1], "Tier 1 zone", fill_opacity=0.15, weight=0)
    g.add_to(m)
    g = folium.FeatureGroup("Protection zones (Tier 1 red, Tier 2 orange)")
    if orange is not None:
        zone_layer(g, orange, t2_shown, TIER_COL[2], "Tier 2 zone")
    zone_layer(g, red, t1 + [s for s in t2 if s not in t2_shown], TIER_COL[1], "Tier 1 zone")
    g.add_to(m)

    g = folium.FeatureGroup("Sites by tier")
    for i, f in enumerate(fc["features"]):
        p = f["properties"]
        robust = p["p_tier1"] > 0.9 or p["p_tier1"] < 0.1
        # plan asks for hatching; folium has no hatch fill, so unstable sites get a dashed outline instead
        folium.GeoJson(f, style_function=lambda _, p=p, robust=robust: {
            "color": TIER_COL[p["tier"]], "fillColor": TIER_COL[p["tier"]], "weight": {1: 3, 2: 2, 3: 1}[p["tier"]],
            "fillOpacity": (0.7 if robust else 0.25) if p["tier"] < 3 else 0.2,
            "dashArray": None if robust else "6 4"},
            tooltip=f"<b>{p['name']}</b> ({p['site_id']})<br>{p['category'].replace('_', ' ')} · <b>Tier {p['tier']}</b>"
                    f" · score {p['score']}<br>Why: {why[i] or '-'}<br>Tier 1 in {p['p_tier1']:.0%} of runs · "
                    f"rank {p['rank_p05']}-{p['rank_p95']}").add_to(g)
    g.add_to(m)
    g = folium.FeatureGroup("Spillover exposure (ISU)", show=False)
    for f in spill["features"]:
        p = f["properties"]
        lon, lat = f["geometry"]["coordinates"]
        folium.CircleMarker([lat, lon], radius=3 + p["spillover_score"] / 12, color="#CC79A7", fill=True,
                            tooltip=f"{p['name']} | pop {p['pop_1km']} | spillover {p['spillover_score']}").add_to(g)
    g.add_to(m)
    g = folium.FeatureGroup(f"Zones of interest (incident in last {ZONE_DAYS} days)")
    for f in zones["features"]:
        p = f["properties"]
        lon, lat = f["geometry"]["coordinates"]
        folium.CircleMarker([lat, lon], radius=11, color="#000", weight=2, fill=False, dash_array="3 3",
                            tooltip=f"Zone of interest: {p['name']} · {p['incidents_window']} incident(s) within "
                                    f"{ZONE_KM} km, last {p['last_incident_utc']}").add_to(g)
    g.add_to(m)

    # sensors (decision 0051), from out/nodes_plan.geojson and place_nodes.py's out/nodes_map.json
    n_num = extra.get("n_numbered", 0)
    if extra.get("ring_points"):
        g = folium.FeatureGroup("Ring points: green heard, red not heard", show=False)
        for lon, lat, wt, heard in extra["ring_points"]:
            folium.CircleMarker([lat, lon], radius=2.5, weight=0, fill=True, fill_opacity=0.9,
                                fill_color="#1a9850" if heard else "#d73027", tooltip=f"weight {wt:.2f}").add_to(g)
        g.add_to(m)
    if nodes:
        g = folium.FeatureGroup("Sensors")
        for k, f in enumerate(nodes):
            p = f["properties"]
            tip = (f"<b>{p['node_id']}</b> ({p['role']}) | mic {p['alt_m']} m above sea<br>hears: "
                   + ", ".join(p["covered_site_names"][:8]) + (" ..." if len(p["covered_site_names"]) > 8 else ""))
            if k < n_num:
                html = ('<div style="width:22px;height:22px;border-radius:11px;background:#257de0;color:#fff;'
                        'border:2px solid #fff;font:bold 10px sans-serif;display:flex;align-items:center;'
                        f'justify-content:center;box-shadow:0 0 2px #000">{p["node_id"][3:]}</div>')
                folium.Marker([p["lat"], p["lon"]], tooltip=tip,
                              icon=folium.DivIcon(icon_size=(22, 22), icon_anchor=(11, 11), html=html)).add_to(g)
            elif p["role"] == "detect":
                folium.CircleMarker([p["lat"], p["lon"]], radius=5, color="#fff", weight=1.5, fill=True,
                                    fill_color="#257de0", fill_opacity=1, tooltip=tip).add_to(g)
            else:
                folium.CircleMarker([p["lat"], p["lon"]], radius=5, color="#257de0", weight=3, fill=True,
                                    fill_color="#fff", fill_opacity=1, tooltip=tip).add_to(g)
        g.add_to(m)
    assets_f = OUT / "sea_assets.geojson"
    sea_assets = json.loads(assets_f.read_text(encoding="utf-8"))["features"] if assets_f.exists() else []
    if sea_assets:  # offshore context (decision 0070): platforms, subsea wells, anchorage, pipelines, traffic lanes
        g = folium.FeatureGroup("Offshore assets, pipelines, shipping lanes")
        for f in sea_assets:
            p = f["properties"]
            if f["geometry"]["type"] == "LineString":
                pipe = p["kind"] == "pipeline"
                folium.PolyLine([c[::-1] for c in f["geometry"]["coordinates"]], color="#555" if pipe else "#8a8a8a",
                                weight=1.5 if pipe else 2, dash_array=None if pipe else "8 6",
                                tooltip=("subsea pipeline" if pipe else "shipping lane (traffic separation)")
                                + (f": {p['name']}" if p["name"] else "")).add_to(g)
            else:
                lon, lat = f["geometry"]["coordinates"]
                folium.Marker([lat, lon], tooltip=f"<b>{p['name']}</b> ({p['kind']})<br>position: {p['source']}",
                              icon=folium.DivIcon(icon_size=(18, 18), icon_anchor=(9, 12), html=(
                                  '<div style="font:18px sans-serif;color:#252525;text-shadow:0 0 2px #fff">'
                                  '&#9651;</div>'))).add_to(g)
        g.add_to(m)
    if buoys:  # maritime nodes (decisions 0069, 0070): blue like every sensor; the shape says how it is mounted
        hb = next(f["properties"]["acoustic_horizon_m"] for f in buoys if f["properties"]["acoustic_horizon_m"])
        heard = [f for f in buoys if f["properties"]["acoustic_horizon_m"]]
        g = folium.FeatureGroup(f"Sea sensors ({len(buoys)}: buoys, platforms, subsea; reach {hb / 1000:.2f} km)")
        folium.GeoJson(mapping(transform(UTM_TO_LL, unary_union([Point(TO_UTM(f["properties"]["lon"], f["properties"]["lat"]))
                                                                   .buffer(hb, 48) for f in heard]).simplify(20))),
                       style_function=lambda _: {"color": "#257de0", "weight": 1, "dashArray": "4 3",
                                                 "fillColor": "#257de0", "fillOpacity": 0.15}).add_to(g)
        shape_html = {
            "moored_buoy": '<div style="width:10px;height:10px;background:#257de0;border:2px solid #fff;'
                           'transform:rotate(45deg);box-shadow:0 0 2px #000"></div>',
            "platform": '<div style="width:12px;height:12px;background:#257de0;border:2px solid #fff;'
                        'box-shadow:0 0 0 2px #252525"></div>',
            "subsea_template": '<div style="width:10px;height:10px;background:#fff;border:2px solid #257de0;'
                               'transform:rotate(45deg);box-shadow:0 0 2px #000"></div>'}
        for f in buoys:
            p = f["properties"]
            what = {"moored_buoy": "buoy, air mic", "platform": "on the platform, air mic + hydrophone",
                    "subsea_template": "subsea hydrophone, not modelled"}[p["mount"]]
            folium.Marker([p["lat"], p["lon"]], tooltip=(
                f"<b>{p['node_id']}</b> ({what}, {p['offshore_m'] / 1000:.1f} km offshore)<br>protects: "
                + ", ".join(p["covered_site_names"][:6]) + (" ..." if len(p["covered_site_names"]) > 6 else "")),
                icon=folium.DivIcon(icon_size=(16, 16), icon_anchor=(8, 8), html=shape_html[p["mount"]])).add_to(g)
        g.add_to(m)
    folium.PolyLine([list(p) for p in BORDER], color="#000", weight=2, dash_array="4 4",
                    tooltip="RO-UA border (approx.)").add_to(m)
    x0, y0, x1, y1 = red.union(orange).bounds if orange is not None else red.bounds
    if sea_assets:  # open wide enough to show the offshore fields (decision 0070)
        x0, y0, x1, y1 = shapely.MultiPoint([(x0, y0), (x1, y1)] + [TO_UTM(*f["geometry"]["coordinates"])
                                                                  for f in sea_assets if f["geometry"]["type"] == "Point"]).bounds
    (lo0, la0), (lo1, la1) = UTM_TO_LL(x0, y0), UTM_TO_LL(x1, y1)
    m.fit_bounds([[la0, lo0], [la1, lo1]])

    osm_date = json.loads((RAW / "osm.json").read_text(encoding="utf-8"))["osm3s"]["timestamp_osm_base"][:10]
    dot = lambda bg, border: (f'<span style="display:inline-block;width:10px;height:10px;border-radius:5px;'  # noqa: E731
                              f'background:{bg};border:2px solid {border};vertical-align:middle"></span>')
    sw = lambda col, dash="solid", o=.7: (f'<span style="display:inline-block;width:12px;height:8px;'  # noqa: E731
                                          f'background:{col}{"" if o else "00"};opacity:{o or 1};border:2px {dash} {col};'
                                          'vertical-align:middle"></span>')
    n_det = sum(f["properties"]["role"] == "detect" for f in nodes)
    sensors = (
        f'<b>Acoustic sensor plan: {len(nodes)} sensors</b><br>'
        + (f'{dot("#257de0", "#fff")} numbered 01-{n_num}: first plan, most useful first<br>' if n_num else '') +
        f'{dot("#257de0", "#fff")} small: extra detection sensor ({n_det - n_num})<br>'
        f'{dot("#fff", "#257de0")} ringed: triangulation sensor ({len(nodes) - n_det})<br>'
        f'<span style="color:#257de0">&#9632;</span> light blue: where a sensor hears a Shahed-class drone at '
        f'{extra.get("h_design", 500):g} m ({nodes[0]["properties"]["acoustic_horizon_m"] / 1000:.2f} km, measured)<br>'
    ) if nodes else '<b>Sensors:</b> run place_nodes.py to add them<br>'
    if buoys:
        cnt = lambda k: sum(f["properties"]["mount"] == k for f in buoys)  # noqa: E731
        sq = lambda bg, bd, rot, ring="": (f'<span style="display:inline-block;width:8px;height:8px;background:{bg};'  # noqa: E731
                                           f'border:2px solid {bd};{rot}{ring}margin:0 3px;vertical-align:middle"></span>')
        sensors += ('<b style="display:block;margin-top:4px">Sea sensors: ' + str(len(buoys)) + '</b>'
                    + sq("#257de0", "#fff", "transform:rotate(45deg);", "box-shadow:0 0 1px #000;")
                    + f' moored buoy, air mic ({cnt("moored_buoy")})<br>'
                    + sq("#257de0", "#fff", "", "box-shadow:0 0 0 2px #252525;")
                    + f' on a platform, air mic + hydrophone ({cnt("platform")})<br>'
                    + sq("#fff", "#257de0", "transform:rotate(45deg);")
                    + f' subsea hydrophone, not modelled ({cnt("subsea_template")})<br>'
                    'dashed blue: what the sea sensors hear<br>')
    if sea_assets:
        sensors += ('<span style="color:#252525">&#9651;</span> offshore asset (platform, wells, anchorage) · '
                    '<span style="color:#555">&#8212;</span> pipeline · '
                    '<span style="color:#8a8a8a">- -</span> shipping lane<br>')
    legend = (
        '<div style="position:fixed;bottom:46px;left:12px;z-index:9999;background:#fff;padding:10px 12px;'
        'border-radius:6px;box-shadow:0 1px 4px rgba(0,0,0,.3);font:12px/1.6 sans-serif;max-width:330px">'
        + sensors +
        f'<b style="display:block;margin-top:4px">Sites and zones</b>'
        f'{sw(TIER_COL[1])} Tier 1, top 15 % &nbsp;{sw(TIER_COL[2])} Tier 2, next 35 % &nbsp;{sw(TIER_COL[3], o=.3)} Tier 3<br>'
        f'{sw("#999", "dashed", 0)} dashed outline: tier not stable<br>'
        f'<span style="color:{TIER_COL[1]}">&#9711;</span> red outline: Tier 1 protection zone (5 km rings, merged)<br>'
        f'<span style="color:{TIER_COL[2]}">&#9711;</span> orange outline: Tier 2 zone (3 km), hidden where inside red<br>'
        '<b style="display:block;margin-top:4px">Risk context</b>'
        '<span style="display:inline-block;width:12px;height:12px;border:2px dashed #000;border-radius:50%;'
        f'vertical-align:middle"></span> zone of interest (incident in last {ZONE_DAYS} days)<br>'
        '<span style="color:#CC79A7">&#9679;</span> spillover exposure, villages (off at start)<br>'
        '<span style="display:inline-block;width:60px;height:8px;vertical-align:middle;'
        'background:linear-gradient(90deg,rgba(85,85,85,0),rgba(85,85,85,.5))"></span> threat surface, low to high (off)<br>'
        f'{sw("#252525", "dashed", 0)} military, context only (off)<br>'
        'Hover an outline for its sites, a dot for what it hears.</div>')
    m.get_root().html.add_child(folium.Element(
        '<div style="position:fixed;top:10px;left:50px;z-index:9999;background:#fff;padding:8px 12px;border-radius:6px;'
        'box-shadow:0 1px 4px rgba(0,0,0,.3);font:600 16px sans-serif">Dobrogea Shield · critical sites and sensors '
        '(Module A)</div>' + legend +
        '<div style="position:fixed;bottom:4px;left:12px;z-index:9999;font:11px sans-serif;color:#444;'
        f'background:rgba(255,255,255,.8);padding:2px 6px;max-width:calc(100vw - 600px)">Sites: OSM {osm_date} (© OpenStreetMap contributors, ODbL) · '
        'Population: GHSL 2025 (JRC) · Threat: C1 run to 2026-11-27 · DEM: Copernicus GLO-90 · '
        'Placeholder weights (decisions 0019-0027, 0036-0054, 0069-0070)</div>'))
    folium.LayerControl(collapsed=False).add_to(m)
    m.save(OUT / "map.html")


if __name__ == "__main__":
    refresh_map() if "--map-only" in sys.argv else main()
