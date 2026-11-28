"""Module A: maritime acoustic nodes on moored buoys (plan §9.6, decision 0069). Run from the repo root after
place_nodes.py:  python module_a/place_sea.py
Reads out/sites.geojson, out/nodes_plan.geojson and the offshore OSM features (raw/osm_sea.json), writes
out/sea_nodes.geojson (CONTRACTS hop 11, proposed), out/sea_assets.geojson and out/sea_report.md, then redraws
out/map.html. Judged by place_nodes.py's red team on the sea-side attacks only."""
import json, math, sys
from pathlib import Path

import numpy as np
import shapely
from scipy.special import gammainc
from shapely.geometry import Point, Polygon, shape
from shapely.ops import transform

sys.path.insert(0, str(Path(__file__).resolve().parent))
import place_nodes as P  # red team, sensor model, DEM and constants; place_nodes.py is not changed by this script
B = P.B

GRID_M = 1000.0          # buoy candidate grid (0069)
SHORE_GAP_M = 300.0      # candidates at least this far off the hand-traced coast (0069)
BUOY_MIC_M = 0.65        # microphone height above the water: Module B spar buoy, HARDWARE_DEVICE_PLAN §5.1 (0069)
P_CAPABLE = 0.95         # a node "can confirm" an attack when P(>= MIN_FRAMES frames before the 60 s mark) >= this
DESIGN = "loud"          # sea noise: design on the +10 dB curve, also judge on the normal one (0069)
# Offshore assets OSM lacks (decision 0070). Field-level points from third parties, not operator data: approximate.
SEA_ASSETS = [
    ("X-NEP", "Neptun Deep production platform (approx., at the Pelican South field)", 44.034, 30.533, "platform",
     "Global Energy Monitor / Ports Directory, Pelican South field point"),
    ("X-DOM", "Domino subsea wells, Neptun Deep (approx.)", 43.881, 30.717, "subsea", "Global Energy Monitor, Domino field point"),
    ("X-ANA", "Ana platform, Midia Gas Development (approx.)", 44.0717, 29.9699, "platform", "Global Energy Monitor, Ana field point"),
    ("X-ANC", "Constanța anchorage (approx.)", 44.1393, 28.7794, "anchorage", "MarineLink, CONSTANTA ANCH"),
]
BB = "(43.6,28.55,45.3,31.9)"
Q_SEA = f"""[out:json][timeout:180];(
 nwr["man_made"="offshore_platform"]{BB}; nwr["seamark:type"~"platform|anchorage|separation_lane|separation_zone|fairway|pipeline_submarine|cable_submarine"]{BB};
 way["man_made"="pipeline"]["location"~"underwater|underground|submarine"]{BB}; way["submarine"="yes"]{BB};
 way["power"="cable"]["location"~"underwater|submarine"]{BB}; way["telecom"]["location"~"underwater|submarine"]{BB};
 nwr["name"~"Neptun|Domino|Pelican|Lebăda|Lebada|Sinoe|Doina|Ana |Midia",i]["man_made"]{BB};
);out body geom;"""
RO_NORTH = 45.0          # offshore features north of this are in Ukrainian waters and are left out (0070)


def sea_polygon():
    """East of the hand-traced coast; the DEM (sea reads exactly 0 m) is checked per candidate as well."""
    pts = [(lon, lat) for lat, lon in B.COAST] + [(32.0, 43.6), (32.0, 45.43)]  # out to Neptun Deep (0070)
    return transform(B.TO_UTM, Polygon(pts))


def bearings():
    return np.radians(np.arange(0, 360, P.RT_STEP_DEG))


def sea_dirs(s, sea):
    """Attacks that start over the sea (RT_START_KM out). Not 0053's last-3-km rule: on the hand-traced coast that rule
    misses Sulina and Petromidia, which are about 3.6-3.8 km from the traced line (decision 0069)."""
    th, r = bearings(), P.RT_START_KM * 1e3
    return shapely.contains_xy(sea, s["c"][0] + r * np.sin(th), s["c"][1] + r * np.cos(th))


def sea_assets():
    """Offshore platforms from OSM (Romanian side) plus SEA_ASSETS; and the subsea pipelines and traffic lanes as lines."""
    els = B.overpass(Q_SEA, B.RAW / "osm_sea.json")
    pts = [dict(site_id=i, name=n, lat=la, lon=lo, kind=k, source=src) for i, n, la, lo, k, src in SEA_ASSETS]
    lines = []
    for e in els:
        t, g = e.get("tags", {}), e.get("geometry")
        if t.get("man_made") == "offshore_platform" or t.get("seamark:type") == "platform":
            la, lo = ((e["lat"], e["lon"]) if e["type"] == "node"
                      else (np.mean([q["lat"] for q in g]), np.mean([q["lon"] for q in g])))
            if la < RO_NORTH:
                pts.append(dict(site_id=f"X-P{sum(q['site_id'].startswith('X-P') for q in pts) + 1}",
                                name=t.get("name") or "offshore platform", lat=round(float(la), 5),
                                lon=round(float(lo), 5), kind="platform", source=f"OSM {e['type']}/{e['id']}"))
        elif g and ((t.get("man_made") == "pipeline" and t.get("location") != "underground")  # onshore lines out
                    or "separation" in t.get("seamark:type", "")):
            if min(q["lat"] for q in g) < RO_NORTH:
                lines.append({"type": "Feature", "geometry": {"type": "LineString",
                                                              "coordinates": [[q["lon"], q["lat"]] for q in g]},
                              "properties": {"kind": "pipeline" if t.get("man_made") == "pipeline" else "shipping_lane",
                                             "name": t.get("name", ""), "source": f"OSM way/{e['id']}"}})
    for q in pts:
        q["c"] = B.TO_UTM(q["lon"], q["lat"])
    return pts, lines


def capable(sites, dirs, nxy, m):
    """Boolean [nodes x attacks]: the node alone sends >= MIN_FRAMES frames with P >= P_CAPABLE before the attack is
    60 s from impact. Shortcut: frames are independent seconds, counted with a Poisson tail; the red team checks it."""
    T = int(P.RT_START_KM * 1e3 / P.RT_SPEED)
    t = np.arange(T - int(P.WARN_S) + 1)
    cols, keys = [], []
    for s, dm in zip(sites, dirs):
        c = np.array(s["c"])
        near = np.hypot(*(nxy - c).T) < P.RT_START_KM * 1e3 + m["r"][-1]  # nobody farther can hear the path
        for a, th in enumerate(bearings()):
            if not dm[a]:
                continue
            u = np.array([math.sin(th), math.cos(th)])
            pos = c + u * (P.RT_START_KM * 1e3 - P.RT_SPEED * t)[:, None]
            dh = np.hypot(*(pos[:, None, :] - nxy[near][None, :, :]).transpose(2, 0, 1))
            for alt in P.RT_ALTS:
                col = np.zeros(len(nxy), bool)
                col[near] = gammainc(P.MIN_FRAMES, P.p_frame(np.sqrt(dh ** 2 + alt ** 2), m).sum(0)) >= P_CAPABLE
                cols.append(col)
                keys.append((s["site_id"], a, alt))
    return np.array(cols).T, keys


def share(res, dm):
    return float((res[dm] >= P.WARN_S).mean())


def main():
    fc = json.loads((B.OUT / "sites.geojson").read_text(encoding="utf-8"))
    sites = [{**{k: f["properties"][k] for k in ("site_id", "name", "category", "tier", "ring_m")},
              "c": transform(B.TO_UTM, shape(f["geometry"])).centroid.coords[0]} for f in fc["features"]]
    land = json.loads((B.OUT / "nodes_plan.geojson").read_text(encoding="utf-8"))["features"]
    lxy = np.array([B.TO_UTM(f["properties"]["lon"], f["properties"]["lat"]) for f in land])
    sea = sea_polygon()
    # every Tier 1 site and every critical site with at least one attack that starts over the sea
    targets = [s for s in sites if (s["tier"] == 1 or P.CRITICAL(s)) and sea_dirs(s, sea).any()]
    n_sites = len(targets)
    assets, lines = sea_assets()
    targets += [a for a in assets if a["kind"] != "subsea"]  # platforms and the anchorage: attacked from every side
    dirs = [sea_dirs(s, sea) for s in targets]
    print(f"{n_sites} sea-facing sites + {len(targets) - n_sites} sea assets, "
          f"{sum(d.sum() for d in dirs)} sea-side directions", flush=True)

    cache = B.RAW / "pd_shahed.json"  # place_nodes.py's code and seeds, Shahed only: a few minutes, first run only (0069)
    if not cache.exists():
        cache.write_text(json.dumps({
            "normal": {"shahed": P.curve(P.measure_pd({"shahed": P.PD_EVENTS["shahed"]})["shahed"])},
            "loud": {"shahed": P.curve(P.measure_pd({"shahed": P.PD_EVENTS_LOUD["shahed"]}, seed=8,
                                                    boost_db=P.PD_LOUD_DB)["shahed"])}}, indent=1))
    mod = json.loads(cache.read_text())
    M = {k: mod[k]["shahed"] for k in ("normal", "loud")}

    # candidates: open water within reach of the attack paths
    reach_max = M[DESIGN]["r"][-1]
    zone = shapely.unary_union([Point(s["c"]).buffer(P.RT_START_KM * 1e3 + reach_max) for s in targets]).intersection(sea)
    x0, y0, x1, y1 = zone.bounds
    gx, gy = np.meshgrid(np.arange(x0, x1, GRID_M), np.arange(y0, y1, GRID_M))
    cand = np.column_stack([gx.ravel(), gy.ravel()])
    cand = cand[shapely.contains_xy(zone, cand[:, 0], cand[:, 1])]
    cand = cand[shapely.distance(shapely.points(cand), B.COAST_L) >= SHORE_GAP_M]
    lon, lat = B.UTM_TO_LL(cand[:, 0], cand[:, 1])
    dem = P.Dem(int(np.min(lat)), int(np.max(lat)), int(np.min(lon)), int(np.max(lon)))
    cand = cand[P.ground(dem, cand) == 0]  # GLO-90 reads exactly 0 m over the sea (0047)
    plat = [a for a in assets if a["kind"] == "platform"]
    cand = np.vstack([np.array([a["c"] for a in plat]), cand])  # platform decks first: a node there needs no buoy
    mount = ["platform"] * len(plat) + ["moored_buoy"] * (len(cand) - len(plat))
    print(f"{len(cand)} candidates ({len(plat)} platforms)", flush=True)

    A, keys = capable(targets, dirs, cand, M[DESIGN])
    L, _ = capable(targets, dirs, lxy, M[DESIGN])
    rng = np.random.default_rng(11)

    def plan(k):
        """Greedy multi-cover: every sea-side attack needs k capable nodes; land nodes count first."""
        need = np.maximum(0, k - L.sum(0))
        need[~(A.sum(0) + L.sum(0) >= k)] = 0  # attacks no buoy layout can cover k times are reported, not chased
        short = int((A.sum(0) + L.sum(0) < k).sum())
        sel, free = list(range(len(plat))), np.ones(len(cand), bool)  # every platform carries a node (0070)
        free[:len(plat)] = False
        for j in sel:
            need = np.maximum(need - A[j], 0)
        while (need > 0).any():
            gain = (A & (need > 0)).sum(1) * free  # one buoy per point
            j = int(np.argmax(gain))
            if gain[j] == 0:
                break
            sel.append(j)
            free[j] = False
            need = np.maximum(need - A[j], 0)
        sxy = cand[sel]
        allxy = np.vstack([lxy, sxy]) if len(sxy) else lxy
        n1 = {}
        for s, dm in zip(targets, dirs):  # N-1 at 500 m, design sea: drop each buoy near this site's paths in turn
            near = [len(lxy) + i for i, q in enumerate(sxy) if math.dist(q, s["c"]) < P.RT_START_KM * 1e3 + reach_max]
            rs = [P.redteam([s], None, allxy, M[DESIGN], rng, drop=d, alts=(500.0,))[s["site_id"]] for d in near]
            n1[s["site_id"]] = min(share(r, dm) for r in rs) if rs else None
        after = P.redteam(targets, None, allxy, M[DESIGN], rng)
        ok = {s["site_id"]: share(after[s["site_id"]], dm) >= 0.95 and (n1[s["site_id"]] or 1.0) >= 0.90
              for s, dm in zip(targets, dirs)}
        print(f"k={k}: {len(sel)} buoys, {sum(ok.values())} of {len(targets)} sites pass", flush=True)
        return dict(k=k, sel=sel, sxy=sxy, allxy=allxy, n1=n1, after=after, ok=ok, short=short)

    # sparse to dense, as place_nodes.py does (decision 0053): keep the first k that passes at every site
    plans = []
    for k in (P.CONFIRM_K, P.CONFIRM_K + 1):
        plans.append(plan(k))
        if all(plans[-1]["ok"].values()):
            break
    Q = next((q for q in plans if all(q["ok"].values())), plans[-1])
    sel, sxy, allxy, n1, unreachable = Q["sel"], Q["sxy"], Q["allxy"], Q["n1"], Q["short"]
    rows = [("loud", P.redteam(targets, None, lxy, M["loud"], rng), Q["after"]),
            ("normal", None, P.redteam(targets, None, allxy, M["normal"], rng))]

    # sea_nodes.geojson (CONTRACTS hop 11, proposed)
    h_design = P.H_DESIGN
    horizon = round(math.sqrt(max(P.slant_for(0.5, M[DESIGN]) ** 2 - h_design ** 2, 0.0)), -1)
    feats = []
    for k, (x, y) in enumerate(sxy):
        lo, la = (round(float(v), 5) for v in B.UTM_TO_LL(x, y))
        cov = sorted({keys[i][0] for i in np.where(A[sel[k]])[0]})
        names = [next(s["name"] for s in targets if s["site_id"] == sid) for sid in cov]
        mt = mount[sel[k]]
        feats.append({"type": "Feature", "geometry": {"type": "Point", "coordinates": [lo, la]},
                      "properties": {"node_id": f"SN-{k + 1:02d}", "role": "sea_detect", "mount": mt,
                                     "sensors": ["air_mic", "hydrophone"] if mt == "platform" else ["air_mic"],
                                     "lat": la, "lon": lo, "alt_m": BUOY_MIC_M, "acoustic_horizon_m": horizon,
                                     "offshore_m": int(round(float(B.COAST_L.distance(Point(x, y))), -1)),
                                     "covered_sites": cov, "covered_site_names": names}})
    for a in assets:  # subsea wells: a hydrophone on the template, for drone boats and divers; no curve, not judged
        if a["kind"] == "subsea":
            feats.append({"type": "Feature", "geometry": {"type": "Point", "coordinates": [a["lon"], a["lat"]]},
                          "properties": {"node_id": f"SN-{len(feats) + 1:02d}", "role": "underwater_watch",
                                         "mount": "subsea_template", "sensors": ["hydrophone"], "lat": a["lat"],
                                         "lon": a["lon"], "alt_m": None, "acoustic_horizon_m": None,
                                         "offshore_m": int(round(float(B.COAST_L.distance(Point(a["c"]))), -1)),
                                         "covered_sites": [a["site_id"]], "covered_site_names": [a["name"]]}})
    (B.OUT / "sea_assets.geojson").write_text(json.dumps({"type": "FeatureCollection", "features": [
        {"type": "Feature", "geometry": {"type": "Point", "coordinates": [a["lon"], a["lat"]]},
         "properties": {k: a[k] for k in ("site_id", "name", "kind", "source")}} for a in assets] + lines},
        ensure_ascii=False, indent=1), encoding="utf-8")
    (B.OUT / "sea_nodes.geojson").write_text(json.dumps({"type": "FeatureCollection", "features": feats},
                                                        ensure_ascii=False, indent=1), encoding="utf-8")

    # report
    R = ["# Module A: maritime nodes (decision 0069)\n\n",
         "Written by `module_a/place_sea.py`. **Synthetic:** Module C's sensor model and simulated attacks; no sea "
         "measurement exists. Legality and moorings are not modelled (decision 0069).\n\n",
         f"- Sea-facing sites: {n_sites} (Tier 1 or critical, with an attack that starts over the sea, "
         f"{P.RT_START_KM:g} km out), plus {len(targets) - n_sites} sea assets (platforms and the anchorage, attacked "
         f"from every side; decision 0070). Sea-side attacks: {len(keys)} (direction × altitude).\n",
         f"- Candidates: the {len(plat)} platform decks (always used) and {len(cand) - len(plat)} open-water points on a {GRID_M / 1e3:g} km grid, ≥ {SHORE_GAP_M:g} m off the coast.\n",
         f"- Design sea: Shahed-class curve with the background {P.PD_LOUD_DB:g} dB louder (wind and waves on a buoy). "
         f"Reach at {h_design:g} m altitude, frame in ≥ 50 % of seconds: {horizon:g} m.\n",
         "- Design sweep (each sea-side attack must be heard well enough by k nodes, land nodes first):\n"
         + "".join(f"  - k = {q['k']}: {len(q['sel'])} buoys, {sum(q['ok'].values())} of {len(targets)} sites pass\n"
                   for q in plans) +
         f"- **Kept: k = {Q['k']}, {len(sel)} buoys.** Sea-side attacks no layout can cover k times: {unreachable}.\n\n",
         "Red team (place_nodes.py's, 5 draws), **sea-side attacks only**, confirmed ≥ 60 s before impact. "
         "Pass (the land bar of decision 0053): ≥ 95 % per site in the design sea, and ≥ 90 % with any one buoy lost (N-1, 500 m; land nodes are not dropped).\n\n",
         "| Site | Name | Sea dirs | Loud sea: land only | Loud sea: + buoys | Normal sea: + buoys | N-1 (loud, 500 m) | Pass |\n",
         "|---|---|---|---|---|---|---|---|\n"]
    (_, bl, al), (_, _, an) = rows
    n_pass = 0
    for s, dm in zip(targets, dirs):
        sid = s["site_id"]
        a = share(al[sid], dm)
        ok = a >= 0.95 and (n1[sid] is None or n1[sid] >= 0.90)
        n_pass += ok
        R.append(f"| {sid} | {s['name']} | {int(dm.sum())} | {share(bl[sid], dm):.1%} | {a:.1%} | "
                 f"{share(an[sid], dm):.1%} | {'-' if n1[sid] is None else f'{n1[sid]:.1%}'} | "
                 f"{'yes' if ok else '**no**'} |\n")
    R.append("\n## Sea assets (decision 0070)\n\n| Id | Name | Kind | Position | Source |\n|---|---|---|---|---|\n"
             + "".join(f"| {a['site_id']} | {a['name']} | {a['kind']} | {a['lat']}, {a['lon']} | {a['source']} |\n"
                       for a in assets))
    R.append(f"\n**{n_pass} of {len(targets)} sea-facing sites and assets pass.** Gerbera-class decoys and drone boats "
             "(underwater sound) are not modelled: no curve for them was measured at sea.\n\n## Buoys\n\n"
             "| Node | Mount | Lat | Lon | Offshore | Hears attacks on |\n|---|---|---|---|---|---|\n")
    for f in feats:
        p = f["properties"]
        R.append(f"| {p['node_id']} | {p['mount']} | {p['lat']} | {p['lon']} | {p['offshore_m'] / 1e3:.1f} km | "
                 f"{', '.join(p['covered_site_names'][:5])}{' ...' if len(p['covered_site_names']) > 5 else ''} |\n")
    (B.OUT / "sea_report.md").write_text("".join(R), encoding="utf-8")
    print("".join(R))
    B.refresh_map()


if __name__ == "__main__":
    main()
