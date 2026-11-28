"""Module A: critical-site risk map for Dobrogea. Run from the repo root: python module_a/build.py
Method: module_a/README.md. Decisions: docs/decisions/0019-0024."""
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
N_MC = 10_000
CUTOFF = "2026-08-01"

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
);out tags geom;"""
Q_PLACES = f'[out:json][timeout:120];{AREA}node["place"~"city|town|village"](area.d);out body;'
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


# ---------------------------------------------------------------- threat surface (decision 0023)
BORDER = [(45.47, 28.21), (45.44, 28.30), (45.30, 28.43), (45.24, 28.62), (45.22, 28.72), (45.33, 28.85),
          (45.42, 29.29), (45.40, 29.59), (45.43, 29.73)]  # shortcut: hand-traced Danube/Chilia border, ~1 km accuracy
COAST = [(45.43, 29.73), (45.16, 29.73), (44.90, 29.62), (44.68, 29.00), (44.50, 28.80), (44.34, 28.70),
         (44.17, 28.66), (44.03, 28.64), (43.80, 28.59), (43.74, 28.58)]  # shortcut: hand-traced coast
BORDER_L = transform(TO_UTM, LineString([(lon, lat) for lat, lon in BORDER]))
COAST_L = transform(TO_UTM, LineString([(lon, lat) for lat, lon in COAST]))
GENERIC = ("Danube River, Romania (general)", "Danube, Romania (general)", "Danube Delta, Romania (general)", "(unresolved)")
CONF_W = {"high": 1.0, "medium": 0.6, "low": 0.3}
H_KM, FLOOR = 20.0, 0.2  # GDELT places county-level news at the town centre, so the kernel is wide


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
    """C1 forecast and hotspot cells as (x, y, weight 0-1)."""
    watch = [(*TO_UTM(float(r["centroid_lon"]), float(r["centroid_lat"])), float(r["expected_hit_rate"] or 0))
             for r in csv.DictReader(open(ML / "outputs" / "next_week_watchlist.csv", encoding="utf-8"))
             if r["target"] in ("incident", "drone")]
    hot = [(*TO_UTM(float(r["centroid_lon"]), float(r["centroid_lat"])), float(r["hotspot_score"] or 0) / 100)
           for r in csv.DictReader(open(ML / "outputs" / "h3_hotspots.csv", encoding="utf-8"))]
    return np.array(watch), np.array(hot)


def d2_km(xy, pts):
    return ((xy[:, None, 0] - pts[None, :, 0]) ** 2 + (xy[:, None, 1] - pts[None, :, 1]) ** 2) / 1e6


class Threat:
    """T at a set of points; recomputed cheaply for any bandwidth and floor."""

    def __init__(self, xy, incidents, watch, hot, use_cells=True):
        inc = np.array([(x, y, w) for x, y, w, _ in incidents]) if incidents else np.zeros((0, 3))
        self.di, self.wi = d2_km(xy, inc[:, :2]), inc[:, 2]
        self.dw, self.ww = d2_km(xy, watch[:, :2]), watch[:, 2]
        self.dh, self.wh = d2_km(xy, hot[:, :2]), hot[:, 2]
        pts = [Point(p) for p in xy]
        self.db = np.array([BORDER_L.distance(p) for p in pts]) / 1e3
        self.dc = np.array([COAST_L.distance(p) for p in pts]) / 1e3
        self.use_cells = use_cells

    def __call__(self, h=H_KM, floor=FLOOR):
        k = lambda d2: np.exp(-d2 / (2 * h * h))
        kde = k(self.di) @ self.wi
        raw = 0.5 * kde / max(kde.max(), 1e-9)
        if self.use_cells:  # back-test drops the cells: they were built from the whole year (leakage)
            kc = lambda d2: np.exp(-d2 / (2 * max(h, 30.0) ** 2))  # an H3 res-4 cell is ~22 km across
            raw = raw + 0.15 * (kc(self.dw) * self.ww).max(1) + 0.15 * (kc(self.dh) * self.wh).max(1)
        raw = raw + 0.2 * np.maximum(np.exp(-self.db / 30), 0.6 * np.exp(-self.dc / 30))
        return floor + (1 - floor) * raw / raw.max()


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


def score(C1, C2, C3, C4, C6, C7, T, w):
    cons = w[0] * C1 + w[1] * C2 + w[2] * C3 + w[3] * C4
    return 100 * ((1 - W7) * T * cons * (1 - 0.5 * C6) + W7 * C7)


def score_additive(C1, C2, C3, C4, C6, C7, T):
    return 100 * (0.25 * C1 + 0.20 * C2 + 0.15 * C3 + 0.15 * C4 + 0.15 * T + 0.05 * (1 - C6) + 0.05 * C7)


def tiers(S, t1, t2, override):
    return np.where(override | (S >= t1), 1, np.where(S >= t2, 2, 3))


def auc(score_, label):
    from scipy.stats import rankdata
    pos, n1 = label.astype(bool), label.sum()
    n0 = len(label) - n1
    if n1 == 0 or n0 == 0:
        return float("nan")
    r = rankdata(score_)
    return float((r[pos].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


# ---------------------------------------------------------------- main
def main():
    RAW.mkdir(exist_ok=True)
    OUT.mkdir(exist_ok=True)
    elements = overpass(Q_SITES, RAW / "osm.json")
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
    col = lambda k: np.array([s[k] for s in sites], dtype=float)
    pop = col("pop")
    C1 = np.log1p(pop) / np.log1p(pop.max())
    C2, C3b, C4, C6, C7 = col("C2"), col("C3"), col("C4"), col("C6"), col("C7")
    area = np.array([s["geom"].area for s in sites])
    C3 = 0.5 * C3b + 0.5 * (np.argsort(np.argsort(area)) / max(n - 1, 1))  # category value + size percentile
    override = (col("C2") >= 1.0) | ((C2 >= 0.9) & (C1 >= 0.7))  # nuclear, and plan §9.4 override

    xy = np.array([s["geom"].centroid.coords[0] for s in sites])
    incidents = load_incidents()
    watch, hot = load_cells()
    threat = Threat(xy, incidents, watch, hot)
    T = threat()
    w, cr, n_ahp = ahp()
    S = score(C1, C2, C3, C4, C6, C7, T, w)
    t1, t2 = np.percentile(S, 85), np.percentile(S, 50)  # decision 0022: tiers by quantile of the base run
    tier = tiers(S, t1, t2, override)

    # uncertainty: weights ~ Dirichlet around w, bandwidth ~ U(12, 30) km, floor ~ U(0.1, 0.3)
    ranks = np.empty((N_MC, n), dtype=np.int32)
    in_t1 = np.zeros(n)
    W = RNG.dirichlet(w * 50, N_MC)
    H, F = RNG.uniform(12, 30, N_MC), RNG.uniform(0.1, 0.3, N_MC)
    for i in range(N_MC):
        Si = score(C1, C2, C3, C4, C6, C7, threat(H[i], F[i]), W[i])
        ranks[i] = np.argsort(np.argsort(-Si)) + 1
        in_t1 += tiers(Si, t1, t2, override) == 1
    p_t1 = in_t1 / N_MC
    r05, r95 = np.percentile(ranks, 5, axis=0).astype(int), np.percentile(ranks, 95, axis=0).astype(int)

    # sites.geojson, exactly the contract (docs/CONTRACTS.md, hop 2)
    feats = []
    for i, s in enumerate(sites):
        geom = transform(UTM_TO_LL, s["geom"]).simplify(0.00005)
        feats.append({"type": "Feature", "geometry": mapping(geom), "properties": {
            "site_id": f"S-{i + 1:03d}", "name": s["name"], "category": s["category"],
            "C": {"C1": round(C1[i], 3), "C2": C2[i], "C3": round(C3[i], 3), "C4": C4[i], "C5": round(T[i], 3),
                  "C6": C6[i], "C7": C7[i]},
            "score": round(float(S[i]), 2), "tier": int(tier[i]), "rank_p05": int(r05[i]), "rank_p95": int(r95[i]),
            "p_tier1": round(float(p_t1[i]), 3), "ring_m": {1: 5000, 2: 3000, 3: 1000}[int(tier[i])]}})
    fc = {"type": "FeatureCollection", "features": feats}
    validate(fc)
    (OUT / "sites.geojson").write_text(json.dumps(fc, ensure_ascii=False), encoding="utf-8")

    spill = spillover(places, grid, incidents, watch, hot)
    (OUT / "spillover.geojson").write_text(json.dumps(spill, ensure_ascii=False), encoding="utf-8")

    report = judges(sites, xy, C1, C2, C3, C4, C6, C7, S, tier, p_t1, threat, incidents, watch, hot, w, cr, n_ahp,
                    t1, t2, override, r05, r95)
    (OUT / "report.md").write_text(report, encoding="utf-8")
    make_map(fc, military, spill, watch, hot, incidents)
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


def spillover(places, grid, incidents, watch, hot):
    """Settlements near the Danube border scored by population x T (decision 0024)."""
    pts = [(p, Point(TO_UTM(p["lon"], p["lat"]))) for p in places]
    pts = [(p, q) for p, q in pts if BORDER_L.distance(q) <= 20_000 and p["tags"].get("place") in ("village", "town", "city")]
    if not pts:
        return {"type": "FeatureCollection", "features": []}
    xy = np.array([q.coords[0] for _, q in pts])
    T = Threat(xy, incidents, watch, hot)()
    pop = np.array([pop_within(q.buffer(1000), grid) for _, q in pts])
    sc = 100 * T * np.log1p(pop) / np.log1p(max(pop.max(), 1))
    feats = [{"type": "Feature", "geometry": {"type": "Point", "coordinates": [p["lon"], p["lat"]]},
              "properties": {"name": p["tags"]["name"], "place": p["tags"]["place"], "pop_1km": int(pop[i]),
                             "T": round(float(T[i]), 3), "spillover_score": round(float(sc[i]), 1),
                             "border_km": round(BORDER_L.distance(q) / 1e3, 1)}}
             for i, (p, q) in enumerate(pts)]
    feats.sort(key=lambda f: -f["properties"]["spillover_score"])
    return {"type": "FeatureCollection", "features": feats}


def judges(sites, xy, C1, C2, C3, C4, C6, C7, S, tier, p_t1, threat, incidents, watch, hot, w, cr, n_ahp, t1, t2, override,
           r05, r95):
    Tfull = threat()
    L = [f"# Module A run report\n\nSites: {len(sites)}. Tier thresholds (85th / 50th percentile of the base score): "
         f"{t1:.1f} / {t2:.1f}. Tiers: " + ", ".join(f"T{k}={int((tier == k).sum())}" for k in (1, 2, 3)) + ".\n"]
    # Judge 1: time-split back-test
    pre = [r for r in incidents if r[3] < CUTOFF]
    post = np.array([(x, y) for x, y, _, d in incidents if d >= CUTOFF])
    Tp = Threat(xy, pre, watch, hot, use_cells=False)()
    label = (np.sqrt(d2_km(xy, post)).min(1) <= 15).astype(int) if len(post) else np.zeros(len(xy), int)
    new, add = score(C1, C2, C3, C4, C6, C7, Tp, w), score_additive(C1, C2, C3, C4, C6, C7, Tp)
    a = {"new score (T x Cons)": auc(new, label), "additive §9.4 score": auc(add, label),
         "distance to border only": auc(-threat.db, label), "T alone (pre-cutoff)": auc(Tp, label)}
    L.append(f"## Judge 1: time-split back-test\n\nT built from {len(pre)} incidents before {CUTOFF}; label = a filtered "
             f"incident after the cutoff within 15 km ({len(post)} incidents, {label.sum()} of {len(label)} sites positive). "
             "C1 watchlist and hotspot cells are left out of T here, because they were built from the whole year.\n\n"
             "| Ranking | AUC |\n|---|---|\n" + "".join(f"| {k} | {v:.3f} |\n" for k, v in a.items()))
    passed = a["new score (T x Cons)"] > max(a["additive §9.4 score"], a["distance to border only"])
    L.append(f"\n**{'PASS' if passed else 'FAIL'}**: the new score {'beats' if passed else 'does not beat'} both baselines. "
             "The label measures where incidents happen, not what they would damage; the consequence term is not "
             "meant to predict location, so a gap between 'T alone' and the new score is expected.\n")
    # Judge 2
    t1m = tier == 1
    robust = float((p_t1[t1m] > 0.9).mean()) if t1m.any() else float("nan")
    L.append(f"## Judge 2: stability and consistency\n\nTier 1 sites with p_tier1 > 0.9: {robust:.0%} "
             f"({'PASS' if robust >= 0.8 else 'FAIL'}, target 80%).\n\n"
             + (f"AHP from {n_ahp} team matrices: CR = {cr:.3f} ({'PASS' if cr < 0.10 else 'FAIL'}).\n" if n_ahp else
                "AHP: no team matrix filled in yet (module_a/ahp/). PENDING; placeholder weights from plan §9.4 are used.\n")
             + "Weights C1-C4: " + ", ".join(f"{x:.3f}" for x in w) + "\n")
    # Judge 3: red team
    dl = np.minimum(threat.db, threat.dc)
    attack = (0.4 * C2 + 0.3 * C3 + 0.3 * C7) * np.exp(-dl / 40)
    at = tiers(attack, np.percentile(attack, 85), np.percentile(attack, 50), np.zeros(len(attack), bool))
    dis = [i for i in range(len(sites)) if abs(int(at[i]) - int(tier[i])) >= 2]
    L.append(f"## Judge 3: red team\n\nAttacker ranking = payoff (0.4 hazard + 0.3 value + 0.3 symbolic) x exp(-distance "
             f"to the border or coast / 40 km). Sites two tiers apart: {len(dis)}.\n\n"
             "| Site | Category | Our tier | Attacker tier | Why |\n|---|---|---|---|---|\n")
    for i in dis:
        pay = 0.4 * C2[i] + 0.3 * C3[i] + 0.3 * C7[i]
        why = (f"we rank it higher: T={Tfull[i]:.2f}, population C1={C1[i]:.2f}, cascade C4={C4[i]:.2f}; attacker payoff "
               f"only {pay:.2f} at {dl[i]:.0f} km from launch areas" if at[i] > tier[i] else
               f"attacker ranks it higher: payoff {pay:.2f} at {dl[i]:.0f} km; our T={Tfull[i]:.2f}, C1={C1[i]:.2f}")
        if override[i]:
            why = "override (nuclear or hazard+population)"
        L.append(f"| S-{i + 1:03d} {sites[i]['name']} | {sites[i]['category']} | {tier[i]} | {at[i]} | {why} |\n")
    L.append("\n## Judge 4: schema\n\nsites.geojson passed the contract check in build.py `validate()`.\n")
    L.append("\n## Top 15\n\n| Rank | Site | Category | Score | Tier | p_tier1 | Rank 5-95% |\n|---|---|---|---|---|---|---|\n")
    for r, i in enumerate(np.argsort(-S)[:15], 1):
        f = sites[i]
        L.append(f"| {r} | S-{i + 1:03d} {f['name']} | {f['category']} | {S[i]:.1f} | {tier[i]} | {p_t1[i]:.2f} | {r05[i]}-{r95[i]} |\n")
    return "".join(L)


def make_map(fc, military, spill, watch, hot, incidents):
    import folium
    import h3
    # OSM refuses file:// pages and CARTO now needs a key, so Esri light gray + imagery (decisions 0026, 0027)
    esri = "https://server.arcgisonline.com/ArcGIS/rest/services/{}/MapServer/tile/{{z}}/{{y}}/{{x}}"
    m = folium.Map(location=[44.6, 28.6], zoom_start=8, tiles=None)
    folium.TileLayer(esri.format("Canvas/World_Light_Gray_Base"), name="Light gray (Esri)", max_zoom=16,
                     attr="Tiles &copy; Esri, HERE, Garmin, &copy; OpenStreetMap contributors").add_to(m)
    folium.TileLayer(esri.format("Canvas/World_Light_Gray_Reference"), name="Place names", overlay=True, max_zoom=16,
                     attr="Esri").add_to(m)
    folium.TileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
                     name="Satellite (Esri)", attr="Tiles &copy; Esri, Maxar, Earthstar Geographics").add_to(m)
    poly = h3.LatLngPoly([(43.65, 27.2), (45.6, 27.2), (45.6, 29.9), (43.65, 29.9)])
    cells = list(h3.polygon_to_cells(poly, 6))
    cxy = np.array([TO_UTM(*h3.cell_to_latlng(c)[::-1]) for c in cells])
    T = Threat(cxy, incidents, watch, hot)()
    surf = folium.FeatureGroup("Threat surface T", show=True)
    for c, t in zip(cells, T):
        folium.Polygon([list(p) for p in h3.cell_to_boundary(c)], weight=0, fill=True, fill_color="#d7301f",
                       fill_opacity=float(0.45 * (t - T.min()) / (T.max() - T.min() + 1e-9))).add_to(surf)
    surf.add_to(m)
    colors = {1: "#b10026", 2: "#fd8d3c", 3: "#4575b4"}
    layer, rings = folium.FeatureGroup("Sites by tier"), folium.FeatureGroup("Protection rings (Tier 1-2)")
    for f in fc["features"]:
        p = f["properties"]
        robust = p["p_tier1"] > 0.9 or p["p_tier1"] < 0.1
        # plan asks for hatching; folium has no hatch fill, so unstable sites get a dashed outline instead
        folium.GeoJson(f, style_function=lambda _, p=p, robust=robust: {
            "color": colors[p["tier"]], "weight": 2, "fillOpacity": 0.6 if robust else 0.2,
            "dashArray": None if robust else "6 4"},
            tooltip=f"{p['site_id']} {p['name']}<br>{p['category']} | score {p['score']} | tier {p['tier']}"
                    f"<br>p_tier1 {p['p_tier1']} | rank {p['rank_p05']}-{p['rank_p95']}<br>C5 (T) {p['C']['C5']}").add_to(layer)
        if p["tier"] < 3:
            lon, lat = shape(f["geometry"]).centroid.coords[0]
            folium.Circle([lat, lon], radius=p["ring_m"], color=colors[p["tier"]], weight=1, fill=False).add_to(rings)
    layer.add_to(m)
    rings.add_to(m)
    mil = folium.FeatureGroup("Military (context only)", show=False)
    for g in military:
        folium.GeoJson(mapping(transform(UTM_TO_LL, g).simplify(0.0002)),
                       style_function=lambda _: {"color": "#555", "weight": 1, "fillOpacity": 0.2}).add_to(mil)
    mil.add_to(m)
    sp = folium.FeatureGroup("Spillover exposure (ISU)")
    for f in spill["features"]:
        p = f["properties"]
        lon, lat = f["geometry"]["coordinates"]
        folium.CircleMarker([lat, lon], radius=3 + p["spillover_score"] / 12, color="#6a3d9a", fill=True,
                            tooltip=f"{p['name']} | pop {p['pop_1km']} | spillover {p['spillover_score']}").add_to(sp)
    sp.add_to(m)
    folium.PolyLine([list(p) for p in BORDER], color="#000", weight=2, dash_array="4 4", tooltip="RO-UA border (approx.)").add_to(m)
    folium.LayerControl().add_to(m)
    m.save(OUT / "map.html")


if __name__ == "__main__":
    main()
