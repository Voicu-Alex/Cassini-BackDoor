"""Module A: acoustic node placement (plan §9.6). Run from the repo root after build.py:
    python module_a/place_nodes.py
Reads out/sites.geojson, writes out/nodes_plan.geojson (CONTRACTS hop 1), out/coverage_curve.png,
out/nodes_report.md and out/nodes_preview.html. Every parameter below is a decision in docs/decisions/0041-0053."""
import json, math, sys
from pathlib import Path

import numpy as np
import requests
import scipy.sparse as sp
from shapely.geometry import Point, Polygon, shape
from shapely.ops import transform, unary_union
import shapely
import warnings

warnings.filterwarnings("ignore", "The 'shapely.ops.transform", DeprecationWarning)

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build as B  # helpers and threat inputs only; build.py is not changed

OUT, RAW = B.OUT, B.RAW / "dem"

HORIZON_M = 2000.0         # overwritten in main() from the measured curve (decision 0052; was 0041)
HORIZON_SENS_M = 500.0     # overwritten in main(): the Gerbera-class decoy's reach (0052)
PLAN_LEVELS = (0.5, 0.6, 0.7, 0.8)  # planning reach: where a frame is sent in >= this share of seconds; the
                                   # sparsest level the red team passes is kept (0052, 0053)
H_DESIGN = 500.0           # design altitude of the attacker above ground (0052)
PD_EVENTS = {"shahed": 220, "gerbera": 160, "multirotor_loaded": 120}  # synthetic passes measured (0052)
PD_EVENTS_LOUD, PD_LOUD_DB = {"shahed": 160, "gerbera": 120}, 10.0  # stress case: the coast 10 dB louder (0052)
PD_BIN_M, PD_MAX_M = 250.0, 6000.0  # curve bins; nothing is assumed beyond the last measured bin (0052)
CONFIRM_K, MIN_FRAMES = 2, 4   # Module E confirms with 2 nodes; gate 3 needs ~4 frames of history (0053)
BORDER_KM = 30.0           # Tier 1 sites this close to the Danube border are focus sites, like the critical ones (0053)
WARN_S = 60.0              # target: confirmed at least 60 s before impact (0053)
RT_START_KM, RT_SPEED, RT_STEP_DEG, RT_ALTS, RT_DRAWS = 15.0, 47.0, 10, (50.0, 500.0, 1000.0), 5  # red team (0053)
RT_SEA_M = 3000.0          # an attack is sea-side when the point this far out from the site is at sea (0053)
MAST_M, TARGET_AGL_M = 3.0, 50.0  # line of sight from a 3 m mast to a target 50 m above ground (0042)
LOS_STEP_M = 90.0          # one sample per GLO-90 cell (0042)
RING_STEP_DEG = 10         # ring points every 10° (0043)
TIER_W = {1: 3.0, 2: 1.0}  # placeholder, not CONTRACTS open point 11 (0044)
COAST_LOBE, HOT_DECAY_KM, HOT_MAX_KM, DIR_FLOOR = 0.6, 30.0, 100.0, 0.2  # build.py's own constants (0043)
GRID_M, COAST_GAP_M = 500.0, 1000.0  # candidate grid; drop candidates within 1 km of the hand-traced coast (0045)
KNEE = 0.01                # stop when one more node adds < 1 % of the total weight (0046)
FRAME_NODE_LIMIT = 16      # 4-bit node_id in the 23-byte frame (CONTRACTS open point 7)
THREAT_SIDE = 0.5          # a ring point faces the threat when its direction weight is at least this (0050)
LOCATE_K, LOCATE_SPAN_DEG = 3, 60.0  # TDOA needs 3 nodes, seen from the point at least 60 deg apart (0050)
CRITICAL = lambda s: (s["category"] in ("nuclear_plant", "refinery")  # Cernavoda, Petromidia (OSM: Rompetrol Rafinare)
                      or "Portul Constan" in s["name"] or "Oil Terminal" in s["name"])  # decision 0022's named sites (0050)
HIDE_INSIDE = 0.9          # map: hide a Tier 2 ring when this share of it lies inside the Tier 1 area (0051)
N_NUMBERED = 18            # map: number the first-plan dots only (0051)
DEM_URL = ("https://copernicus-dem-90m.s3.amazonaws.com/Copernicus_DSM_COG_30_{t}_00_DEM/"
           "Copernicus_DSM_COG_30_{t}_00_DEM.tif")  # public, no login (decision 0047)


# ---------------------------------------------------------------- DEM (Copernicus GLO-90)
class Dem:
    """Mosaic of 1°x1° GLO-90 tiles. Heights in metres above the EGM2008 geoid. Tiles that don't exist (open sea) read 0."""

    def __init__(self, lat0, lat1, lon0, lon1):
        import tifffile
        RAW.mkdir(parents=True, exist_ok=True)
        self.lat0, self.lon0, self.n = lat0, lon0, 1200  # 3 arcsec below 50° N
        self.z = np.zeros(((lat1 - lat0 + 1) * self.n, (lon1 - lon0 + 1) * self.n), np.float32)
        self.tiles = []
        for lat in range(lat0, lat1 + 1):
            for lon in range(lon0, lon1 + 1):
                t = f"N{lat:02d}_00_E{lon:03d}"
                path = RAW / f"{t}.tif"
                if not path.exists():
                    r = requests.get(DEM_URL.format(t=t), timeout=300)
                    if r.status_code in (403, 404):
                        continue  # no tile: open sea
                    r.raise_for_status()
                    path.write_bytes(r.content)
                with tifffile.TiffFile(path) as tf:
                    page = tf.pages[0]
                    a = page.asarray().astype(np.float32)
                    tie = page.tags["ModelTiepointTag"].value
                    assert a.shape == (self.n, self.n) and abs(tie[3] - lon) < 1e-3 and abs(tie[4] - (lat + 1)) < 1e-3, t
                r0 = (lat1 - lat) * self.n
                c0 = (lon - lon0) * self.n
                self.z[r0:r0 + self.n, c0:c0 + self.n] = a
                self.tiles.append(t)
        self.lat_top = lat1 + 1

    def __call__(self, lon, lat):
        r = np.clip(((self.lat_top - lat) * self.n).astype(int), 0, self.z.shape[0] - 1)
        c = np.clip(((lon - self.lon0) * self.n).astype(int), 0, self.z.shape[1] - 1)
        return self.z[r, c]


def ground(dem, xy):
    lon, lat = B.UTM_TO_LL(xy[:, 0], xy[:, 1])
    return dem(np.asarray(lon), np.asarray(lat))


# ---------------------------------------------------------------- demand: ring points weighted by threat direction
def lobe(theta, phi):
    return np.maximum(0.0, np.cos(theta - phi)) ** 2


def bearing(c, p):  # math angle (from east, counter-clockwise) of p seen from c, in UTM
    return math.atan2(p[1] - c[1], p[0] - c[0])


def ring_points(sites, watch, hot):
    """One row per ring point: x, y, weight, site index. Direction weights per decision 0043."""
    cells = np.vstack([watch, hot])
    th = np.deg2rad(np.arange(0, 360, RING_STEP_DEG))
    rows = []
    for i, s in enumerate(sites):
        c = s["c"]
        r = s["ring_m"]
        pc = Point(c)
        nb = B.BORDER_L.interpolate(B.BORDER_L.project(pc)).coords[0]
        nc = B.COAST_L.interpolate(B.COAST_L.project(pc)).coords[0]
        w = np.maximum(lobe(th, bearing(c, nb)), COAST_LOBE * lobe(th, bearing(c, nc)))
        d = np.hypot(cells[:, 0] - c[0], cells[:, 1] - c[1])
        # a cell closer than the ring itself has no meaningful direction from the site
        for (x, y, cw), dk in zip(cells, d):
            if r < dk <= HOT_MAX_KM * 1e3 and cw > 0:
                w = np.maximum(w, cw * math.exp(-dk / 1e3 / HOT_DECAY_KM) * lobe(th, bearing(c, (x, y))))
        w = np.maximum(w, DIR_FLOOR) * TIER_W.get(s["tier"], 0.0)
        for t, wt in zip(th, w):
            rows.append((c[0] + r * math.cos(t), c[1] + r * math.sin(t), wt, i))
    return np.array(rows)


# ---------------------------------------------------------------- candidates
def land_polygon():
    """Romania side of the hand-traced border and coast (decision 0045). Shortcut: the Bulgarian border is not traced."""
    pts = [(27.0, 45.47)] + [(lon, lat) for lat, lon in B.BORDER] + [(lon, lat) for lat, lon in B.COAST[1:]]
    pts += [(28.58, 43.6), (27.0, 43.6)]
    return transform(B.TO_UTM, Polygon(pts))


def candidates(sites):
    zone = unary_union([Point(s["c"]).buffer(s["ring_m"] + HORIZON_M) for s in sites if s["tier"] <= 2])
    x0, y0, x1, y1 = zone.bounds
    gx, gy = np.meshgrid(np.arange(x0, x1, GRID_M), np.arange(y0, y1, GRID_M))
    xy = np.column_stack([gx.ravel(), gy.ravel()])
    keep = shapely.contains_xy(zone, xy[:, 0], xy[:, 1]) & shapely.contains_xy(land_polygon(), xy[:, 0], xy[:, 1])
    xy = xy[keep]
    far = shapely.distance(shapely.points(xy), B.COAST_L) > COAST_GAP_M
    return xy[far]


# ---------------------------------------------------------------- coverage
def coverage(cand, zc, dem_pts, zd, dem, horizon, los=True):
    """Sparse candidates x demand matrix: True when in range and (if los) the terrain doesn't block the path."""
    from scipy.spatial import cKDTree
    pairs = cKDTree(cand).query_ball_tree(cKDTree(dem_pts), horizon)
    ci = np.repeat(np.arange(len(cand)), [len(p) for p in pairs])
    di = np.concatenate([np.array(p, int) for p in pairs]) if len(ci) else np.zeros(0, int)
    n_range = len(ci)
    if los and n_range:
        ok = np.ones(n_range, bool)
        a, b = cand[ci], dem_pts[di]
        h0, h1 = zc[ci] + MAST_M, zd[di] + TARGET_AGL_M
        dist = np.hypot(*(b - a).T)
        k = int(horizon // LOS_STEP_M)
        for j in range(1, k + 1):
            f = j * LOS_STEP_M / np.maximum(dist, 1.0)
            inside = f < 1.0
            if not inside.any():
                break
            p = a + (b - a) * f[:, None]
            zt = ground(dem, p)
            ok &= ~(inside & (zt > h0 + (h1 - h0) * f))
        ci, di = ci[ok], di[ok]
    A = sp.csr_matrix((np.ones(len(ci), bool), (ci, di)), shape=(len(cand), len(dem_pts)))
    return A, n_range


def greedy(A, w):
    """Greedy MCLP (decision 0046). Returns the picks in order and the covered weight after each."""
    Af = A.astype(np.float64).tocsr()
    AT = Af.T.tocsr()
    unc = w.astype(np.float64).copy()
    picks, cum, got = [], [], 0.0
    gain = Af @ unc
    while True:
        j = int(np.argmax(gain))
        if gain[j] <= 1e-12:
            break
        picks.append(j)
        got += gain[j]
        cum.append(got)
        newly = A[j].indices[unc[A[j].indices] > 0]
        delta = np.zeros_like(unc)
        delta[newly] = unc[newly]
        unc[newly] = 0.0
        gain -= Af @ delta  # only candidates sharing the newly covered points change
    return picks, np.array(cum)


def knee(picks, cum, total):
    gains = np.diff(np.concatenate([[0.0], cum]))
    for n in range(len(gains)):
        if n + 1 >= len(gains) or gains[n + 1] < KNEE * total:
            return n + 1
    return len(gains)


# ---------------------------------------------------------------- layers 2 and 3 (decision 0050)
def detect_fill(A, w, mask, start):
    """Add nodes until every point in mask that any candidate hears is heard at least once."""
    Ar = A.astype(np.float64).tocsr()
    heard = np.asarray(A[start].sum(0)).ravel() > 0 if start else np.zeros(A.shape[1], bool)
    reach = np.asarray(A.sum(0)).ravel() > 0
    picks = []
    while True:
        unmet = mask & reach & ~heard
        if not unmet.any():
            return picks
        g = Ar @ unmet.astype(np.float64)  # set cover: fewest nodes, so count points rather than weigh them (0050)
        j = int(np.argmax(g))
        picks.append(j)
        heard[A[j].indices] = True


def kcover(A, mask, start, k):
    """Greedy set cover: add nodes until every point in mask is heard by min(k, nodes that could hear it) nodes."""
    Ar = A.astype(np.float64).tocsr()
    reach = np.asarray(A.sum(0)).ravel()
    need = np.where(mask, np.minimum(k, reach), 0)
    have = np.asarray(A[start].sum(0)).ravel() if start else np.zeros(A.shape[1])
    picks, used = [], set(start)
    while True:
        unmet = (have < need).astype(np.float64)
        if not unmet.any():
            return picks
        g = Ar @ unmet
        g[list(used)] = -1
        j = int(np.argmax(g))
        if g[j] <= 0:
            return picks
        picks.append(j)
        used.add(j)
        have[A[j].indices] += 1


def span_deg(ang):
    a = np.sort(np.mod(ang, 360.0))
    return 360.0 - np.diff(np.concatenate([a, [a[0] + 360.0]])).max()


def locate_fill(A, cand, D, mask, start):
    """Add nodes until every point in mask that 3 candidates hear is heard by 3 nodes spanning >= LOCATE_SPAN_DEG.
    Returns the picks and, after each pick, the share of mask points that are located."""
    Ac = A.tocsc()
    reach = np.diff(Ac.indptr)
    pts = np.where(mask & (reach >= LOCATE_K))[0]
    heard = {p: [j for j in start if A[j, p]] for p in pts}

    def deficit(p, nodes):
        if len(nodes) < LOCATE_K:
            return LOCATE_K - len(nodes) + 1
        ang = np.degrees(np.arctan2(cand[nodes, 1] - D[p, 1], cand[nodes, 0] - D[p, 0]))
        return 0 if span_deg(ang) >= LOCATE_SPAN_DEG else 1

    picks, share, used = [], [], set(start)
    while True:
        unmet = [p for p in pts if deficit(p, heard[p]) > 0]
        share.append((len(pts) - len(unmet)) / mask.sum())
        best, bj = 0, None
        for j in sorted(set(np.concatenate([Ac[:, p].indices for p in unmet])) - used) if unmet else []:
            g = sum(deficit(p, heard[p]) - deficit(p, heard[p] + [j]) for p in unmet if A[j, p])
            if g > best:
                best, bj = g, j
        if bj is None:  # what is left can't reach the spread from any candidate
            return picks, share, len(unmet), len(pts)
        picks.append(bj)
        used.add(bj)
        for p in pts:
            if A[bj, p]:
                heard[p].append(bj)


# ---------------------------------------------------------------- measured sensor model (decision 0052)
def measure_pd(events, seed=7, boost_db=0.0):
    """P(node sends a frame | slant distance), measured by flying synthetic passes through Module C's own synthesiser
    and node DSP (gates 1-2) over its coastal backgrounds, made boost_db louder for the stress case.
    Module C is imported, not changed. A few minutes per condition."""
    sys.path.insert(0, str(B.ROOT))
    from module_c import synth
    from module_c.edge import NodeDSP, WindowContext
    orig = synth.background
    if boost_db:
        synth.background = lambda n, rng: (lambda x, v: (x * 10 ** (boost_db / 20), v))(*orig(n, rng))
    rng = np.random.default_rng(seed)
    lu = lambda lo, hi: float(np.exp(rng.uniform(np.log(lo), np.log(hi))))  # noqa: E731
    rows = {k: [] for k in events}
    try:
        for kind, n_ev in events.items():
            for _ in range(n_ev):
                src = synth.sample_source(kind, rng)
                if kind.startswith("multirotor"):
                    v, alt, cpa = rng.uniform(5, 20), lu(10, 150), lu(20, 1500)
                else:
                    v, alt, cpa = rng.uniform(40, 52), lu(50, 2000), lu(30, 5000)
                head = rng.uniform(0, 360)
                side = np.radians(head + 90 * rng.choice([-1, 1]))
                path = synth.Path(v, head, alt, cpa * np.sin(side), cpa * np.cos(side), t_cpa_s=6.0 + rng.uniform(4, 20))
                ev = synth.render(kind, rng, pre_roll_s=6.0, event_s=24.0, source=src, path=path)
                dsp, env = NodeDSP(), {k: ev.env[k] for k in ("temp_c", "humidity_pct", "pressure_mbar")}
                n = dsp.n
                for i in range(6):
                    dsp.window(ev.audio[i * n:(i + 1) * n], WindowContext(t_s=i, **env))
                for w in ev.windows:
                    i = int(w["t_s"])
                    r = dsp.window(ev.audio[i * n:(i + 1) * n],
                                   WindowContext(t_s=i, vibration_g=w["vibration_g"], **env))
                    rows[kind].append((w["dist_m"], int(r.frame is not None)))
            print(f"measured {kind} (+{boost_db:g} dB)", file=sys.stderr)
    finally:
        synth.background = orig
    return rows


def curve(rows):
    """Binned P(frame) every PD_BIN_M, never rising with distance, held to the last measured bin edge and 0 beyond it
    (no extrapolation: decision 0052)."""
    d = np.array([r[0] for r in rows])
    y = np.array([r[1] for r in rows])
    edges = np.arange(0, PD_MAX_M + PD_BIN_M, PD_BIN_M)
    rc, pc, ns = [], [], []
    for a, b in zip(edges[:-1], edges[1:]):
        m = (d >= a) & (d < b)
        if m.sum() >= 15:
            rc.append((a + b) / 2)
            pc.append(float(y[m].mean()))
            ns.append(int(m.sum()))
    pm = np.minimum.accumulate(pc).tolist()
    last = rc[-1] + PD_BIN_M / 2
    return {"r": rc + [last, last + 1.0], "p": pm + [pm[-1], 0.0], "p_raw": pc, "n": ns, "n_windows": int(len(d))}


def pd_model():
    cache = B.RAW / "pd_curve.json"
    if cache.exists():
        m = json.loads(cache.read_text())
        if "normal" in m:
            return m
    print("measuring the node's detection curve with module_c (first run only, ~10 min)", file=sys.stderr)
    model = {"normal": {k: curve(v) for k, v in measure_pd(PD_EVENTS).items()},
             "loud": {k: curve(v) for k, v in measure_pd(PD_EVENTS_LOUD, seed=8, boost_db=PD_LOUD_DB).items()}}
    B.RAW.mkdir(exist_ok=True)
    cache.write_text(json.dumps(model, indent=1))
    return model


def p_frame(r, m):
    return np.interp(r, m["r"], m["p"], right=0.0)


def slant_for(p, m):
    """Largest slant distance at which a window is still sent with probability >= p (0 if never)."""
    ok = [r for r, q in zip(m["r"], m["p"]) if q >= p]
    return max(ok) if ok else 0.0


# ---------------------------------------------------------------- red team (decision 0053)
def redteam(focus, D_focus_dir, nxy, model, rng, drop=None, alts=None, draws=None):
    """Straight attacks on each focus site from every direction (every RT_STEP_DEG), starting RT_START_KM out, at each
    altitude in RT_ALTS, at RT_SPEED. Each second, each node sends a frame with the measured probability. Confirmed when
    CONFIRM_K nodes have each sent MIN_FRAMES. Returns per site an array [direction, altitude, draw] of warning seconds."""
    out = {}
    alts, draws = alts or RT_ALTS, draws or RT_DRAWS
    T = int(RT_START_KM * 1e3 / RT_SPEED)
    for s in focus:
        c = np.array(s["c"])
        near = np.where(np.hypot(*(nxy - c).T) < RT_START_KM * 1e3 + 3e3)[0]
        if drop is not None:
            near = near[near != drop]
        res = np.zeros((360 // RT_STEP_DEG, len(alts), draws))
        for a, th in enumerate(np.radians(np.arange(0, 360, RT_STEP_DEG))):
            u = np.array([math.sin(th), math.cos(th)])          # compass bearing from the site to where it starts
            t = np.arange(T)
            pos = c + u * (RT_START_KM * 1e3 - RT_SPEED * t)[:, None]
            dh = np.hypot(*(pos[:, None, :] - nxy[near][None, :, :]).transpose(2, 0, 1))  # T x nodes
            for b, alt in enumerate(alts):
                p = p_frame(np.sqrt(dh ** 2 + alt ** 2), model)
                for k in range(draws):
                    sent = rng.random(p.shape) < p
                    ok = (np.cumsum(sent, 0) >= MIN_FRAMES).sum(1) >= CONFIRM_K
                    res[a, b, k] = (T - np.argmax(ok)) if ok.any() else 0.0
        out[s["site_id"]] = res
    return out


# ---------------------------------------------------------------- outputs
def chart(curves, stages, locate_share, n_crit, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    ink, ink2, grid = "#191919", "#666666", "#e5e5e5"
    colors = {HORIZON_M: "#257de0", HORIZON_SENS_M: "#f47230"}
    fig, (ax, bx) = plt.subplots(1, 2, figsize=(11, 4.8), dpi=150, gridspec_kw={"width_ratios": [3, 1.2]})
    nmax = int(max(len(curves[HORIZON_M][0]), stages[-1][0]) * 1.12)  # the curve's saturation and every stage
    for h, (cum, total) in curves.items():
        n = np.arange(0, len(cum) + 1)
        y = 100 * np.concatenate([[0.0], cum]) / total
        ax.plot(n, y, color=colors[h], lw=2, ls="-" if h == HORIZON_M else "--",
                label=(f"Shahed-class, {h:g} m reach (plan)" if h == HORIZON_M
                       else f"Gerbera-class decoy, {h:g} m reach (sensitivity)"))
        if n[-1] <= nmax:
            ax.annotate(f"{y[-1]:.1f} % max", (n[-1], y[-1]), xytext=(4, 0),
                        textcoords="offset points", color=ink, fontsize=8, va="center")
        else:
            ax.annotate(f"{h / 1000:g} km: {y[-1]:.1f} % max at {n[-1]} nodes", (nmax, y[nmax]), xytext=(-4, 8),
                        textcoords="offset points", color=ink, fontsize=8, ha="right")
    offsets = [((8, -4), "left", "top"), ((6, -12), "left", "top"), ((10, 2), "left", "bottom")]
    for (n, y, text), (xy, ha, va) in zip(stages, offsets):
        ax.plot([n], [y], "o", ms=7, color=ink, mec="white", mew=2, zorder=5)
        ax.annotate(f"{n}: {text}, {y:.1f} %", (n, y), xytext=xy, textcoords="offset points",
                    color=ink, fontsize=8, ha=ha, va=va)
    ax.axvline(FRAME_NODE_LIMIT, color=ink2, lw=1, ls=":")
    ax.annotate("16 = 4-bit node_id limit", (FRAME_NODE_LIMIT, 97), xytext=(4, 0), textcoords="offset points",
                color=ink2, fontsize=7, va="top")
    ax.set_xlim(0, nmax)
    ax.set_ylim(0, 100)
    ax.set_xlabel("Number of acoustic nodes", color=ink)
    ax.set_ylabel("Tier-weighted ring weight heard (%)", color=ink)
    ax.set_title("Detection: coverage vs. number of nodes, Tier 1-2 rings", color=ink, fontsize=10, loc="left")
    ax.legend(frameon=False, loc="lower right", fontsize=8, labelcolor=ink)
    n0 = stages[1][0]
    xs = np.arange(n0, n0 + len(locate_share))
    bx.step(xs, 100 * np.array(locate_share), where="post", color=colors[HORIZON_M], lw=2)
    bx.annotate(f"{100 * locate_share[-1]:.1f} %", (xs[-1], 100 * locate_share[-1]), xytext=(4, 0),
                textcoords="offset points", color=ink, fontsize=8, va="center")
    bx.set_xlim(n0 - 1, xs[-1] + 5)
    bx.set_ylim(0, 100)
    bx.set_xlabel("Number of acoustic nodes", color=ink)
    bx.set_ylabel("Focus-site threat-side points located (%)", color=ink)
    bx.set_title(f"Triangulation, {n_crit} focus sites", color=ink, fontsize=10, loc="left")
    for a in (ax, bx):
        a.grid(color=grid, lw=0.8)
        for s in ("top", "right"):
            a.spines[s].set_visible(False)
        for s in ("left", "bottom"):
            a.spines[s].set_color(grid)
        a.tick_params(colors=ink2)
    fig.text(0.01, 0.01, "Greedy MCLP with terrain line of sight. DEM: Copernicus GLO-90 (© DLR e.V., © Airbus DS, "
             "provided under COPERNICUS by the EU and ESA). Sites © OpenStreetMap contributors.", fontsize=6, color=ink2)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(path)
    plt.close(fig)


def to_ll(g):
    return transform(B.UTM_TO_LL, g)


def zone_layer(group, geom, sites_in, color, label, fill_opacity=0.0, weight=2):
    import folium
    from shapely.geometry import mapping
    for part in getattr(geom, "geoms", [geom]):
        inside = [s for s in sites_in if part.contains(Point(s["c"]))]
        names = ", ".join(s["name"] for s in inside[:6]) + (f" and {len(inside) - 6} more" if len(inside) > 6 else "")
        folium.GeoJson(mapping(to_ll(part.simplify(20))), tooltip=f"{label}: {len(inside)} sites<br>{names}",
                       style_function=lambda _, c=color, o=fill_opacity, wt=weight: {
                           "color": c, "weight": wt, "fill": o > 0, "fillColor": c, "fillOpacity": o}).add_to(group)


def preview(sites, dem_pts, covered, nodes, path):
    """Readable map (decision 0051): merged zones, hidden Tier 2 rings inside Tier 1, merged sensor reach."""
    import folium
    from shapely.geometry import mapping
    esri = "https://server.arcgisonline.com/ArcGIS/rest/services/{}/MapServer/tile/{{z}}/{{y}}/{{x}}"  # decision 0027
    m = folium.Map(tiles=None)
    folium.TileLayer(esri.format("Canvas/World_Light_Gray_Base"), name="Light gray (Esri)", max_zoom=16,
                     attr="Tiles &copy; Esri | Sites &copy; OpenStreetMap contributors | DEM &copy; Copernicus").add_to(m)
    folium.TileLayer(esri.format("World_Imagery"), name="Satellite (Esri)", max_zoom=18, show=False,
                     attr="Tiles &copy; Esri, Maxar, Earthstar Geographics").add_to(m)
    ring = lambda s: Point(s["c"]).buffer(s["ring_m"], 64)
    t1 = [s for s in sites if s["tier"] == 1]
    t2 = [s for s in sites if s["tier"] == 2]
    red = unary_union([ring(s) for s in t1])
    t2_shown = [s for s in t2 if ring(s).intersection(red).area / ring(s).area < HIDE_INSIDE]
    orange = unary_union([ring(s) for s in t2_shown]) if t2_shown else None
    reach = unary_union([Point(B.TO_UTM(f["properties"]["lon"], f["properties"]["lat"])).buffer(HORIZON_M, 48)
                         for f in nodes])

    g = folium.FeatureGroup(f"Sensor reach ({HORIZON_M / 1000:.2f} km, merged)")
    folium.GeoJson(mapping(to_ll(reach.simplify(20))), style_function=lambda _: {
        "color": "#257de0", "weight": 1, "fillColor": "#257de0", "fillOpacity": 0.25}).add_to(g)
    g.add_to(m)
    g = folium.FeatureGroup("Tier 1 area, red fill", show=False)
    zone_layer(g, red, t1, "#b10026", "Tier 1 zone", fill_opacity=0.15, weight=0)
    g.add_to(m)
    g = folium.FeatureGroup("Protection zones (Tier 1 red, Tier 2 orange)")
    if orange is not None:
        zone_layer(g, orange, t2_shown, "#fd8d3c", "Tier 2 zone")
    zone_layer(g, red, t1 + [s for s in t2 if s not in t2_shown], "#b10026", "Tier 1 zone")
    g.add_to(m)
    g = folium.FeatureGroup("Ring points: green heard, red not heard", show=False)
    for (x, y, wt, _), cv in zip(dem_pts, covered):
        lon, lat = B.UTM_TO_LL(x, y)
        folium.CircleMarker([lat, lon], radius=2.5, weight=0, fill=True, fill_opacity=0.9,
                            fill_color="#1a9850" if cv else "#d73027", tooltip=f"weight {wt:.2f}").add_to(g)
    g.add_to(m)
    g = folium.FeatureGroup("Sensors")
    for k, f in enumerate(nodes):
        p = f["properties"]
        tip = (f"<b>{p['node_id']}</b> ({p['role']}) | mic {p['alt_m']} m above sea<br>hears: "
               + ", ".join(p["covered_site_names"][:8]) + (" ..." if len(p["covered_site_names"]) > 8 else ""))
        if k < N_NUMBERED:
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
    folium.PolyLine([list(p) for p in B.BORDER], color="#000", weight=2, dash_array="4 4",
                    tooltip="RO-UA border (approx.)").add_to(m)
    x0, y0, x1, y1 = red.union(orange).bounds if orange is not None else red.bounds
    (lo0, la0), (lo1, la1) = B.UTM_TO_LL(x0, y0), B.UTM_TO_LL(x1, y1)
    m.fit_bounds([[la0, lo0], [la1, lo1]])
    n_det = sum(f["properties"]["role"] == "detect" for f in nodes)
    dot = lambda bg, border: (f'<span style="display:inline-block;width:10px;height:10px;border-radius:5px;'
                              f'background:{bg};border:2px solid {border};vertical-align:middle"></span>')
    legend = (
        '<div style="position:fixed;bottom:24px;left:12px;z-index:9999;background:#fff;padding:10px 12px;'
        'border-radius:6px;box-shadow:0 1px 4px rgba(0,0,0,.3);font:12px/1.6 sans-serif;max-width:320px">'
        f'<b>Acoustic sensor plan: {len(nodes)} sensors</b><br>'
        f'{dot("#257de0", "#fff")} numbered 01-{N_NUMBERED}: first plan, most useful first<br>'
        f'{dot("#257de0", "#fff")} small: extra detection sensor ({n_det - N_NUMBERED})<br>'
        f'{dot("#fff", "#257de0")} ringed: triangulation sensor ({len(nodes) - n_det})<br>'
        f'<span style="color:#257de0">&#9632;</span> light blue: where a sensor hears a Shahed-class drone at {H_DESIGN:g} m '
        f'({HORIZON_M / 1000:.2f} km, measured)<br>'
        '<span style="color:#b10026">&#9711;</span> red outline: Tier 1 protection zone (5 km rings, merged)<br>'
        '<span style="color:#fd8d3c">&#9711;</span> orange outline: Tier 2 zone (3 km), hidden where inside red<br>'
        'Hover an outline for its sites, a dot for what it hears.</div>')
    m.get_root().html.add_child(folium.Element(legend))
    folium.LayerControl(collapsed=False).add_to(m)
    m.save(path)


# ---------------------------------------------------------------- main
def main():
    fc = json.loads((OUT / "sites.geojson").read_text(encoding="utf-8"))
    sites = []
    for f in fc["features"]:
        p = f["properties"]
        g = transform(B.TO_UTM, shape(f["geometry"]))
        sites.append({**{k: p[k] for k in ("site_id", "name", "category", "tier", "ring_m")}, "c": g.centroid.coords[0]})
    watch, hot = B.load_cells()[:2]  # watchlist and hotspot cells (decision 0043); build.py also returns dark vessels
    t12 = [s for s in sites if s["tier"] <= 2]
    t3 = [s for s in sites if s["tier"] == 3]

    D = ring_points(t12, watch, hot)
    D3 = ring_points(t3, watch, hot)  # Tier 3: weight 0, only counted (decision 0044)
    cand = candidates(sites)
    allxy = np.vstack([cand, D[:, :2], D3[:, :2]])
    lon, lat = B.UTM_TO_LL(allxy[:, 0], allxy[:, 1])
    lon, lat = np.asarray(lon), np.asarray(lat)
    dem = Dem(int(lat.min()), int(lat.max()), int(lon.min()), int(lon.max()))
    zc = ground(dem, cand)
    cand, zc = cand[zc != 0], zc[zc != 0]  # the DEM sets the sea to exactly 0 m: drop those candidates (decision 0045)
    zd, zd3 = ground(dem, D[:, :2]), ground(dem, D3[:, :2])
    w = D[:, 2]
    total = w.sum()
    tier = np.array([t12[int(i)]["tier"] for i in D[:, 3]])
    threat = D[:, 2] / np.vectorize(TIER_W.get)(tier) >= THREAT_SIDE  # direction weight alone
    site_of = np.array([t12[int(i)]["site_id"] for i in D[:, 3]])
    crit5 = np.isin(site_of, sorted({s["site_id"] for s in t12 if s["tier"] == 1 and CRITICAL(s)})) & threat
    focus = [s for s in t12 if s["tier"] == 1 and (CRITICAL(s) or B.BORDER_L.distance(Point(s["c"])) <= BORDER_KM * 1e3)]
    focus_ids = {s["site_id"] for s in focus}
    in_focus = np.isin(site_of, sorted(focus_ids))
    crit, crit_ids = in_focus & threat, focus_ids              # layer 3 targets (decision 0053)
    print(f"{len(t12)} Tier 1-2 sites, {len(D)} ring points, {len(cand)} candidates, DEM tiles {dem.tiles}; "
          f"{len(focus)} focus sites")

    global HORIZON_M, HORIZON_SENS_M, TARGET_AGL_M, N_NUMBERED
    model = pd_model()                                          # measured sensor (decision 0052)
    M, ML = model["normal"], model["loud"]
    reach_of = lambda p, m: math.sqrt(max(slant_for(p, m) ** 2 - H_DESIGN ** 2, 0.0))  # noqa: E731

    def build(reach, agl, k, fill_mask, loc_mask):
        global TARGET_AGL_M
        TARGET_AGL_M = agl
        A, n_range = coverage(cand, zc, D[:, :2], zd, dem, reach)
        picks, cum = greedy(A, w)
        base = picks[:knee(picks, cum, total)]
        fill = kcover(A, fill_mask, base, k)
        loc, share, left, pts = locate_fill(A, cand, D, loc_mask, base + fill)
        return dict(reach=reach, A=A, n_range=n_range, picks=picks, cum=cum, base=base, fill=fill, loc=loc,
                    loc_share=share, loc_left=left, loc_pts=pts, sel=base + fill + loc)

    rt_rng = np.random.default_rng(11)
    # an attack whose last RT_SEA_M before the site lies over the sea can only be heard from the shore: a physical
    # limit of land nodes, reported apart and not used to choose the plan (decision 0053)
    land = land_polygon()
    land_dir = {s["site_id"]: np.array([shapely.contains_xy(land, s["c"][0] + RT_SEA_M * math.sin(t),
                                                            s["c"][1] + RT_SEA_M * math.cos(t))
                                        for t in np.radians(np.arange(0, 360, RT_STEP_DEG))]) for s in focus}
    site_share = lambda res: {k: float((v[land_dir[k]] >= WARN_S).mean()) if land_dir[k].any() else 1.0  # noqa: E731
                              for k, v in res.items()}
    # the previous plan's method, rebuilt for the before/after comparison (decisions 0041-0050)
    old = build(2000.0, 50.0, 1, (tier == 1) & threat, crit5)
    rt_old = redteam(focus, None, cand[old["sel"]], M["shahed"], rt_rng)
    print(f"previous method: {len(old['sel'])} nodes")
    # sweep the design level from sparse to dense; keep the sparsest plan whose land-side attacks pass (decision 0053)
    def n_minus_1(plan):
        out = {}
        for s in focus:  # drop each node that hears this site's ring, in turn; keep the worst
            near = [j for j in range(len(plan["sel"]))
                    if math.dist(cand[plan["sel"][j]], s["c"]) < s["ring_m"] + plan["reach"]]
            v = [site_share(redteam([s], None, cand[plan["sel"]], M["shahed"], rt_rng, drop=j, alts=(H_DESIGN,),
                                    draws=2))[s["site_id"]] for j in near]
            out[s["site_id"]] = min(v) if v else 0.0
        return out

    sweep, plans = [], []
    for lvl in PLAN_LEVELS:
        reach = round(reach_of(lvl, M["shahed"]), -1)
        plan = build(reach, H_DESIGN, CONFIRM_K, ((tier == 1) & threat) | in_focus, crit)
        res = redteam(focus, None, cand[plan["sel"]], M["shahed"], rt_rng)
        sh = site_share(res)
        plan.update(res=res, lvl=lvl, worst=min(sh.values()), mean=float(np.mean(list(sh.values()))), n1={})
        if plan["worst"] >= 0.95:
            plan["n1"] = n_minus_1(plan)
        ok = plan["worst"] >= 0.95 and bool(plan["n1"]) and min(plan["n1"].values()) >= 0.90
        plans.append(plan)
        sweep.append((lvl, reach, len(plan["sel"]), plan["worst"], plan["mean"],
                      min(plan["n1"].values()) if plan["n1"] else None, ok))
        print(f"level {lvl}: reach {reach:g} m, {len(plan['sel'])} nodes, worst site (land side) {plan['worst']:.1%}, "
              f"N-1 {sweep[-1][5]}, pass {ok}", flush=True)
        if ok:
            break
    passing = [p for p, row in zip(plans, sweep) if row[6]]
    # if none passes, keep the sparsest plan within 2 points of the best worst site: more nodes would not buy more
    P = passing[0] if passing else min((p for p in plans if p["worst"] >= max(q["worst"] for q in plans) - 0.02),
                                       key=lambda p: len(p["sel"]))
    if not P["n1"]:
        P["n1"] = n_minus_1(P)
    A, n_range, picks, cum, base, fill, loc = (P[k] for k in ("A", "n_range", "picks", "cum", "base", "fill", "loc"))
    loc_share, loc_left, loc_pts, sel, n1 = P["loc_share"], P["loc_left"], P["loc_pts"], P["sel"], P["n1"]
    HORIZON_M = P["reach"]
    HORIZON_SENS_M = round(reach_of(P["lvl"], M["gerbera"]), -1)
    N_NUMBERED = len(base)
    TARGET_AGL_M = H_DESIGN
    A_flat, _ = coverage(cand, zc, D[:, :2], zd, dem, HORIZON_M, los=False)
    _, cum_flat = greedy(A_flat, w)
    As, _ = coverage(cand, zc, D[:, :2], zd, dem, HORIZON_SENS_M)
    picks_s, cum_s = greedy(As, w)
    roles = ["detect"] * (len(base) + len(fill)) + ["locate"] * len(loc)
    rt = {"previous": rt_old, "shahed": P["res"],
          "shahed_loud": redteam(focus, None, cand[sel], ML["shahed"], rt_rng),
          "gerbera": redteam(focus, None, cand[sel], M["gerbera"], rt_rng),
          "gerbera_loud": redteam(focus, None, cand[sel], ML["gerbera"], rt_rng)}
    meta = {"sweep": sweep, "n_old": len(old["sel"]), "land_dir": land_dir, "lvl": P["lvl"]}
    print(f"chosen level {P['lvl']}: {len(sel)} nodes; red team done", flush=True)

    def stats(nodes):
        h = np.asarray(A[nodes].sum(0)).ravel()
        return h, w[h > 0].sum() / total
    hits, _ = stats(sel)
    cov = hits > 0
    for i, s in enumerate(t12):
        m = D[:, 3] == i
        s["share"] = float(w[m][cov[m]].sum() / w[m].sum())
    A3, _ = coverage(cand[sel], zc[sel], D3[:, :2], zd3, dem, HORIZON_M)
    t3_hit = sorted({t3[int(i)]["site_id"] for i in D3[np.asarray(A3.sum(0)).ravel() > 0, 3]})
    stages = [(len(base), "first plan", 100 * stats(base)[1]),
              (len(base) + len(fill), "2 nodes confirm", 100 * stats(base + fill)[1]),
              (len(sel), "+ triangulation", 100 * stats(sel)[1])]

    nodes = []
    for k, (j, role) in enumerate(zip(sel, roles)):
        lo, la = B.UTM_TO_LL(*cand[j])
        lo, la = round(float(lo), 5), round(float(la), 5)
        ids = sorted({int(i) for i in D[A[j].indices, 3]}, key=lambda i: t12[i]["site_id"])
        nodes.append({"type": "Feature", "geometry": {"type": "Point", "coordinates": [lo, la]},
                      "properties": {"node_id": f"AC-{k + 1:02d}", "role": role, "lat": la, "lon": lo,
                                     "alt_m": round(float(zc[j]) + MAST_M, 1), "acoustic_horizon_m": HORIZON_M,
                                     "covered_sites": [t12[i]["site_id"] for i in ids],
                                     "covered_site_names": [t12[i]["name"] for i in ids]}})
    (OUT / "nodes_plan.geojson").write_text(
        json.dumps({"type": "FeatureCollection", "features": nodes}, ensure_ascii=False, indent=1), encoding="utf-8")

    chart({HORIZON_M: (cum, total), HORIZON_SENS_M: (cum_s, total)}, [(n, y, t) for n, t, y in stages], loc_share,
          len(crit_ids), OUT / "coverage_curve.png")
    preview(sites, D, cov, nodes, OUT / "nodes_preview.html")
    report(t12, D, w, tier, threat, crit, crit_ids, hits, total, cum, cum_flat, cum_s, stages, loc_share, loc_left,
           loc_pts, picks, picks_s, n_range, A, t3, t3_hit, dem, len(sel), model, rt, n1, focus, meta)


def pct(a, b):
    return f"{100 * a / b:.1f} %"


def rt_summary(res):
    """res: site -> [direction, altitude, draw] warning seconds. Returns (share >= WARN_S, worst-direction median per alt)."""
    allw = np.concatenate([r.ravel() for r in res.values()])
    return float((allw >= WARN_S).mean())


def report(t12, D, w, tier, threat, crit, crit_ids, hits, total, cum, cum_flat, cum_s, stages, loc_share, loc_left,
           loc_pts, picks, picks_s, n_range, A, t3, t3_hit, dem, n_all, model, rt, n1, focus, meta):
    at = lambda c, n: c[min(n, len(c)) - 1] if n and len(c) else 0.0  # noqa: E731
    n1st = stages[0][0]
    t1t = (tier == 1) & threat
    reach = np.asarray(A.sum(0)).ravel() > 0
    names = {s["site_id"]: s["name"] for s in t12}
    L = ["# Module A: acoustic node placement (plan §9.6)", "",
         "Written by `module_a/place_nodes.py`. Decisions 0041-0053. All numbers are from this run, not rounded up. "
         "**The sensor model and the attacks are synthetic** (Module C's physics and node DSP); no field measurement exists yet.", "",
         "## Our sensor, measured (decision 0052)",
         "P(the node sends a frame in a 1-s window) against slant distance, from synthetic passes through Module C's "
         "synthesiser and node DSP (gates 1-2) over its coastal backgrounds (35-55 dB, wind, waves, port hum).", "",
         f"Bins of {PD_BIN_M:g} m, forced never to rise with distance, 0 beyond the last measured bin (no extrapolation). "
         f"Background alone: 0 frames in 4,800 s. Stress case: the same background {PD_LOUD_DB:g} dB louder.", "",
         "| Target, condition | Windows | ≥ 80 % up to | ≥ 50 % up to | Last bin with data |", "|---|---|---|---|---|"]
    for cond, mm in model.items():
        for k, m in mm.items():
            L.append(f"| {k}, {cond} | {m['n_windows']} | {slant_for(0.8, m):.0f} m | {slant_for(0.5, m):.0f} m | "
                     f"{m['r'][-2]:.0f} m |")
    L += ["", "Shahed-class, normal, by bin: " + "; ".join(f"{r - PD_BIN_M / 2:.0f}-{r + PD_BIN_M / 2:.0f} m {q:.2f}"
                                                         for r, q in zip(model["normal"]["shahed"]["r"],
                                                                         model["normal"]["shahed"]["p_raw"])), "",
          "## Red team: can an attack reach a focus site without a confirmed alert? (decision 0053)",
          f"{len(focus)} focus sites (the critical sites and every Tier 1 site within {BORDER_KM:g} km of the Danube border). "
          f"Straight attacks from every {RT_STEP_DEG}° direction, starting {RT_START_KM:g} km out at {RT_SPEED:g} m/s "
          f"({RT_START_KM * 1e3 / RT_SPEED:.0f} s of flight), at {', '.join(f'{a:g}' for a in RT_ALTS)} m, {RT_DRAWS} random "
          f"draws each. Each second each node sends a frame with the measured probability. **Confirmed** = {CONFIRM_K} nodes "
          f"have each sent {MIN_FRAMES} frames (Module E rule, gate 3 history). Warning = flight time left to the site. "
          "Terrain is not in the judge; nor is the alert transport delay (WEAKNESSES W1).", "",
          "Design sweep (sparse to dense; the first level that passes is kept):", "",
          "| Planning level | Reach at 500 m altitude | Nodes | Worst site ≥ 60 s | Mean site | N-1 worst | Pass |",
          "|---|---|---|---|---|---|---|"]
    for lvl, rch, nn, worst, mean, n1w, ok in meta["sweep"]:
        L.append(f"| frame in ≥ {lvl:.0%} of seconds | {rch:g} m | {nn} | {worst:.1%} | {mean:.1%} | "
                 f"{'-' if n1w is None else f'{n1w:.1%}'} | {'yes' if ok else 'no'} |")
    L += ["", f"| Plan | Attacks confirmed ≥ {WARN_S:g} s before impact (all focus sites) |", "|---|---|"]
    for k, lab in (("previous", f"Previous method ({meta['n_old']} nodes: 2 km disc, 1 node counts), Shahed"),
                   ("shahed", f"This plan ({n_all} nodes), Shahed-class"),
                   ("shahed_loud", f"This plan, Shahed-class, coast {PD_LOUD_DB:g} dB louder"),
                   ("gerbera", "This plan, Gerbera-class decoy"),
                   ("gerbera_loud", f"This plan, Gerbera-class decoy, coast {PD_LOUD_DB:g} dB louder")):
        L.append(f"| {lab} | **{100 * rt_summary(rt[k]):.1f} %** |")
    L += ["", f"Target: ≥ 95 % per site, and ≥ 90 % with any one node lost (N-1, at {H_DESIGN:g} m).", "",
          f"Sea-side attacks (the point {RT_SEA_M / 1e3:g} km out toward the attacker is at sea) can only be heard from "
          "the shore; they are reported apart and are not used to pass or fail a site.", "",
          "| Site | Name | Land-side confirmed ≥ 60 s | Sea-side confirmed ≥ 60 s | Worst land direction, median "
          "warning (50 / 500 / 1000 m) | N-1 worst (land) | Pass |", "|---|---|---|---|---|---|---|"]
    n_pass = 0
    for s in focus:
        r = rt["shahed"][s["site_id"]]
        ld = meta["land_dir"][s["site_id"]]
        share = float((r[ld] >= WARN_S).mean()) if ld.any() else 1.0
        sea = f"{(r[~ld] >= WARN_S).mean():.1%} ({(~ld).sum() * RT_STEP_DEG}°)" if (~ld).any() else "-"
        worst = [float(np.median(r[ld][:, b, :], axis=1).min()) if ld.any() else 0.0 for b in range(r.shape[1])]
        v1 = n1.get(s["site_id"])
        ok = share >= 0.95 and v1 is not None and v1 >= 0.90
        n_pass += ok
        L.append(f"| {s['site_id']} | {s['name']} | {share:.1%} | {sea} | {' / '.join(f'{x:.0f} s' for x in worst)} | "
                 f"{'-' if v1 is None else f'{v1:.1%}'} | {'yes' if ok else '**no**'} |")
    L += ["", f"**{n_pass} of {len(focus)} focus sites pass.**", "",
          f"## The plan: {n_all} nodes in three layers (decisions 0050, 0053)", "",
          "| Layer | Nodes | Total | Tier-weighted ring weight heard |", "|---|---|---|---|",
          f"| 1. Detection, greedy to the knee (`detect`) | AC-01 to AC-{n1st:02d} | {n1st} | {stages[0][2]:.1f} % |",
          f"| 2. Confirmation fill: {CONFIRM_K} nodes on every Tier 1 threat-side point and all round the focus sites "
          f"(`detect`) | AC-{n1st + 1:02d} to AC-{stages[1][0]:02d} | {stages[1][0]} | {stages[1][2]:.1f} % |",
          f"| 3. Triangulation of the focus sites, threat side (`locate`) | AC-{stages[1][0] + 1:02d} to AC-{n_all:02d} | "
          f"{n_all} | {stages[2][2]:.1f} % |", "",
          f"- Tier 1 threat-side ring points: {t1t.sum()}. Heard by ≥ {CONFIRM_K}: {(hits[t1t] >= CONFIRM_K).sum()} "
          f"({pct((hits[t1t] >= CONFIRM_K).sum(), t1t.sum())}); by ≥ 1: {(hits[t1t] > 0).sum()}. "
          f"{(~reach[t1t]).sum()} can't be heard from any land candidate (at sea).",
          f"- Focus sites, threat side: {crit.sum()} points, {loc_pts} reachable by {LOCATE_K} candidates. Located "
          f"(≥ {LOCATE_K} nodes spanning ≥ {LOCATE_SPAN_DEG:g}°): **{pct(loc_share[-1] * crit.sum(), crit.sum())}**; "
          f"{loc_left} reachable point(s) can't get the spread.",
          f"- Whole plan, weight heard by ≥ 1 / ≥ 2 / ≥ 3 nodes: {pct(w[hits >= 1].sum(), total)} / "
          f"{pct(w[hits >= 2].sum(), total)} / {pct(w[hits >= 3].sum(), total)}.",
          f"- **Frame:** {n_all} nodes need a `node_id` of at least {math.ceil(math.log2(n_all + 1))} bits; the frame has 4 "
          "(CONTRACTS open point 7, Ciobo).", "",
          "## Greedy curve (detection only)",
          f"- Reach {HORIZON_M:g} m. Best achievable: {pct(cum[-1], total)} with {len(picks)} nodes (the rest is at sea "
          "or behind terrain).",
          f"- First {FRAME_NODE_LIMIT} nodes: {pct(at(cum, FRAME_NODE_LIMIT), total)}. Terrain blocks "
          f"{pct(n_range - A.nnz, n_range)} of in-range pairs; flat terrain, {n1st} nodes: {pct(at(cum_flat, n1st), total)}.",
          f"- Gerbera-class decoy (reach {HORIZON_SENS_M:g} m), {n1st} nodes: {pct(at(cum_s, n1st), total)}; best "
          f"{pct(cum_s[-1], total) if len(cum_s) else '0 %'} with {len(picks_s)} nodes.", "",
          "## Tier 3 (weight 0)",
          f"- {len(t3_hit)} of {len(t3)} Tier 3 sites have at least one ring point heard by the plan's nodes.", "",
          "## Per site (share of the ring weight heard, whole plan)", "",
          "| Site | Name | Tier | Heard |", "|---|---|---|---|"]
    for s in sorted(t12, key=lambda s: (s["tier"], -s["share"], s["site_id"])):
        L.append(f"| {s['site_id']} | {s['name']} | {s['tier']} | {s['share']:.1%} |")
    zero = [s for s in t12 if s["share"] == 0]
    L += ["", f"{len(zero)} Tier 1-2 sites have no ring point heard.", "",
          "Data: sites © OpenStreetMap contributors (ODbL). DEM: Copernicus GLO-90, © DLR e.V. 2010-2014 and "
          "© Airbus Defence and Space GmbH 2014-2018, provided under COPERNICUS by the European Union and ESA."]
    (OUT / "nodes_report.md").write_text("\n".join(L) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
