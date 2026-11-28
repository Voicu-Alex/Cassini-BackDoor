"""Rebuild the README figures in docs/img from the pipeline outputs (run after run_pipeline.py and the vessel scan).

    python docs/make_figures.py            # forecast skill + forecast map + map copies
    python docs/make_figures.py --gallery  # also the Sentinel-1 scan gallery (Sentinel Hub cache; free when cached)
    python docs/make_figures.py --cv       # also the CV images: label sheet from data/cv + Kaggle plots from runs_plots/
"""
from __future__ import annotations

import argparse
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Patch, Polygon as MplPolygon  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src import config as C, geo  # noqa: E402
from src.analyze.visualize import SURFACE, INK, INK_2, _draw_base  # noqa: E402

IMG, OUT = ROOT / "docs" / "img", C.OUTPUTS_DIR
plt.rcParams["font.family"] = ["Helvetica", "Arial", "DejaVu Sans"]
BLUE, ORANGE, GRID, BASE = "#257de0", "#f47230", "#e7e7e7", "#c2c2c2"
RULE_LABEL = {"persistence": "same as this week", "recent_mean": "4-week average", "history": "cell's own history",
              "rebound": "rebound rule"}


def forecast_skill() -> None:
    """Model vs the best simple rule per target on the held-out test weeks (precision@20)."""
    ev = pd.read_csv(OUT / "forecast_eval.csv")
    ev = ev[ev.split == "test"]
    targets = [("incident", "Any incident"), ("drone", "Drone incident"), ("jamming_spike", "GNSS jamming spike"),
               ("jammed", "GNSS jammed (>= 10 %)")]
    model = ev[~ev.method.isin(RULE_LABEL)].method.iloc[0]
    fig, ax = plt.subplots(figsize=(10.5, 5.4), facecolor=SURFACE)
    x, w = np.arange(len(targets)), 0.36
    labels = []
    for i, (t, name) in enumerate(targets):
        e = ev[ev.target == t]
        fair = e[e.method.isin(["history", "rebound"] if t == "jamming_spike" else list(RULE_LABEL))]
        rule = fair.sort_values("precision_at_20", ascending=False).iloc[0]
        m = e[e.method == model].precision_at_20.iloc[0]
        for k, (v, color) in enumerate(((m, BLUE), (rule.precision_at_20, ORANGE))):
            b = ax.bar(i + (k - 0.5) * w, v, width=w - 0.03, color=color, edgecolor=SURFACE, linewidth=2, zorder=3)[0]
            ax.text(b.get_x() + b.get_width() / 2, v + 0.012, f"{v:.0%}", ha="center", va="bottom", fontsize=9, color=INK)
        base = e.base_rate.iloc[0]
        ax.plot([i - w, i + w], [base, base], color=INK_2, lw=1.2, ls=(0, (3, 2)), zorder=4)
        ax.text(i + w + 0.02, base, "chance", va="center", fontsize=8, color=INK_2)
        labels.append(f"{name}\nbest rule: {RULE_LABEL[rule.method]}")
    ax.set_xticks(x, labels, fontsize=9.5, color=INK)
    ax.set_ylim(0, 1.12)
    ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
    ax.set_ylabel("precision@20 (share of the 20 flagged cells that had the event)", fontsize=9, color=INK_2)
    ax.tick_params(axis="y", labelsize=9, colors=INK_2)
    ax.tick_params(axis="x", length=0)
    ax.grid(axis="y", color=GRID, lw=0.8, zorder=0)
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color(BASE)
    ax.legend(handles=[Patch(facecolor=BLUE, label="Gradient-boosting model"), Patch(facecolor=ORANGE, label="Best simple rule")],
              frameon=False, fontsize=9, loc="upper left", labelcolor=INK)
    weeks = int(ev.weeks.iloc[0])
    ax.set_title(f"Next-week forecast vs the best simple rule - {weeks} held-out test weeks, 368 H3 cells",
                 fontsize=11, color=INK, loc="left")
    fig.tight_layout()
    fig.savefig(IMG / "forecast_skill.png", dpi=130, facecolor=SURFACE)
    plt.close(fig)


def _fmt(d: str) -> str:
    return datetime.strptime(d, "%Y-%m-%d").strftime("%-d %b %Y")


def forecast_map() -> None:
    wl = pd.read_csv(OUT / "next_week_watchlist.csv")
    col = {"incident": BLUE, "jamming_spike": ORANGE}
    fig, ax = plt.subplots(figsize=(12.5, 7), facecolor=SURFACE, layout="constrained")
    _draw_base(ax)
    ax.set_xlim(C.BBOX[0], C.BBOX[2] + 0.45)          # Georgian-coast cells straddle the bbox edge
    for target in ("jamming_spike", "incident"):
        for r in wl[wl.target == target].head(10).itertuples():
            ring = np.asarray(geo.cell_polygon(r.h3_res4).exterior.coords)
            ax.add_patch(MplPolygon(ring, closed=True, facecolor=col[target], edgecolor=SURFACE, linewidth=1.2, alpha=0.9, zorder=6))
            ax.text(r.centroid_lon, r.centroid_lat, str(r.rank), color=SURFACE, fontsize=8, fontweight="bold",
                    ha="center", va="center", zorder=7)
            if r.rank <= 5:
                dy = 0.32 if target == "incident" else -0.32
                ax.annotate(r.nearest_landmark, (r.centroid_lon, r.centroid_lat), xytext=(r.centroid_lon, r.centroid_lat + dy),
                            fontsize=8, color=INK, ha="center", va="center", zorder=8,
                            bbox={"boxstyle": "round,pad=0.15", "facecolor": SURFACE, "edgecolor": "none", "alpha": 0.85})
    ax.legend(handles=[Patch(facecolor=BLUE, label="Top 10 cells: incident risk (drones, attacks, mines...)"),
                       Patch(facecolor=ORANGE, label="Top 10 cells: GNSS jamming spike risk")],
              loc="lower center", frameon=True, facecolor=SURFACE, edgecolor=BASE, fontsize=9)
    f0, f1 = wl.forecast_week_utc.iloc[0].split(" to ")
    o0, o1 = wl.features_week_utc.iloc[0].split(" to ")
    ax.set_title(f"Forecast - where to look {_fmt(f0)} to {_fmt(f1)}\n"
                 f"numbers = risk rank; each hexagon ~1,800 km2; based on data from {_fmt(o0)} to {_fmt(o1)}",
                 fontsize=11, color=INK, loc="left")
    for p in (IMG / "next_week_forecast_map.png", OUT / "next_week_forecast_map.png"):
        fig.savefig(p, dpi=130, facecolor=SURFACE)
    plt.close(fig)


GALLERY_POINTS = {"Sevastopol approaches": (44.62, 33.40), "Odesa approaches": (46.42, 30.85),
                  "Novorossiysk / CPC": (44.62, 37.65), "Kerch Strait south": (45.15, 36.55),
                  "Constanta anchorage (control)": (44.10, 28.80), "Bosphorus N anchorage (control)": (41.32, 29.17)}


def gallery() -> None:
    """One pass per scan point: radar image, detections ringed by AIS status (land masked)."""
    from pyproj import Transformer
    from src.cv.detect import TILE_PX
    from src.imagery.cdse_process import CDSEAuth, SentinelHub, chip_geometry
    det, tiles = pd.read_csv(OUT / "sar_vessel_scan.csv"), pd.read_csv(OUT / "sar_scan_tiles.csv")
    sh = SentinelHub(CDSEAuth(C.secret("CDSE_CLIENT_ID"), C.secret("CDSE_CLIENT_SECRET")))
    start, end = pd.to_datetime(tiles.acq_utc).min(), pd.to_datetime(tiles.acq_utc).max()
    fig, axes = plt.subplots(2, 3, figsize=(15, 10.6), facecolor=SURFACE, layout="constrained")
    for ax, (name, (lat, lon)) in zip(axes.flat, GALLERY_POINTS.items()):
        t, d_all = tiles[tiles.target == name], det[det.target == name]
        ok = t[t.status == "ok"]
        rfi = t[t.status == "rfi_suspected"]
        if len(rfi) and len(rfi) >= len(ok):
            row = rfi.sort_values(["valid_share", "sea_vv_median_db"], ascending=False).iloc[0]   # fullest image, no swath edge
        else:
            counts = d_all.groupby("acq_utc").size()
            row = ok.assign(n=ok.acq_utc.map(counts).fillna(0)).sort_values("n").iloc[-1]
        acq = datetime.strptime(row.acq_utc, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
        arr = sh.process("s1", lat, lon, acq, size_px=TILE_PX)
        land = sh.land_mask(lat, lon, TILE_PX, end.to_pydatetime())
        vv = np.where(land, np.nan, arr[0])
        ax.imshow(np.where(land, 0.85, np.clip((np.nan_to_num(vv, nan=-25) + 25) / 25, 0, 1)), cmap="gray", vmin=0, vmax=1,
                  extent=(0, 10.24, 10.24, 0), interpolation="bilinear")
        epsg, bbox, _ = chip_geometry(lat, lon, TILE_PX)
        fwd = Transformer.from_crs(4326, epsg, always_xy=True)
        d = d_all[d_all.acq_utc == row.acq_utc]
        steady = d["persistent"] if "persistent" in d else pd.Series(False, index=d.index)
        for matched, color in ((True, BLUE), (False, ORANGE)):
            for pers, ls in ((False, "-"), (True, (0, (2, 1.5)))):
                sel = d[(d.ais_matched == matched) & (steady == pers)]
                if len(sel):
                    x, y = fwd.transform(sel.lon.values, sel.lat.values)
                    ax.scatter((x - bbox[0]) / 1000, (bbox[3] - y) / 1000, s=150, facecolors="none", edgecolors=color,
                               linewidths=2.2, linestyles=ls)
        if row.status == "rfi_suspected":
            sub = f"RFI-blinded image: {len(rfi)} of {len(t)} passes this week (sea VV {row.sea_vv_median_db:+.1f} dB)"
            txt = INK
        else:
            objs = d_all.groupby("object_id").agg(ais=("ais_matched", "max"), steady=("persistent", "max")) \
                if "object_id" in d_all else d_all.assign(ais=d_all.ais_matched, steady=False)
            sub = f"{len(objs)} objects in {len(ok)} passes, {int((~objs.ais).sum())} without AIS"
            if objs.steady.any():
                sub += f" ({int(objs.steady.sum())} at the same spot all week)"
            txt = SURFACE
        ax.set_title(f"{name}\n{sub}", fontsize=10, color=INK, loc="left")
        ax.text(0.15, 10.0, f"Sentinel-1 VV  {row.acq_utc[:16].replace('T', ' ')} UTC", fontsize=7.5, color=txt)
        ax.set_xticks([])
        ax.set_yticks([])
        for sp in ax.spines.values():
            sp.set_color(BASE)
    handles = [Line2D([], [], marker="o", ls="", markerfacecolor="none", markeredgecolor=c, markeredgewidth=2.2, markersize=11, label=lbl)
               for c, lbl in ((ORANGE, "vessel seen by radar, no AIS within 1 h / 1.5 km"),
                              (BLUE, "vessel seen by radar, broadcasting AIS"))]
    handles.append(Line2D([], [], marker="o", ls="", markerfacecolor="none", markeredgecolor=INK_2, markeredgewidth=1.6,
                          markersize=11, label="dashed = same spot all week (moored ship or fixed structure, e.g. pier / boom)"))
    fig.legend(handles=handles, loc="lower center", ncol=3, frameon=False, fontsize=10)
    fig.suptitle(f"Black Sea: vessels detected by our Sentinel-1 model (YOLO11) vs AIS, {start:%-d} - {end:%-d %b %Y} - "
                 "each panel 10 x 10 km, one pass shown, land masked", fontsize=12, color=INK, x=0.01, ha="left")
    fig.get_layout_engine().set(h_pad=0.25)
    for p in (OUT / "sar_dark_vessels_gallery.png", IMG / "dark_vessels_gallery.png"):
        fig.savefig(p, dpi=110, facecolor=SURFACE, bbox_inches="tight")
    plt.close(fig)


def cv_images() -> None:
    """Label QA sheet from the current dataset + training/test plots downloaded from Kaggle (runs_plots/)."""
    from PIL import Image, ImageDraw
    root = ROOT / "data" / "cv" / "blacksea_s1_vessels"
    md = pd.read_csv(root / "metadata.csv")
    ok = md[md.status == "ok"]
    sample = pd.concat([ok[(ok.kind == "pos") & (ok.split == "train")].sample(8, random_state=1),
                        ok[(ok.kind == "pos") & (ok.split == "test")].sample(6, random_state=2),
                        ok[ok.kind == "neg"].sample(2, random_state=3)])
    sheet = Image.new("RGB", (263 * 4, 263 * 4), "white")
    for k, r in enumerate(sample.itertuples()):
        im = Image.open(root / "images" / r.split / f"{r.sample_id}.png").convert("RGB")
        d = ImageDraw.Draw(im)
        for line in (root / "labels" / r.split / f"{r.sample_id}.txt").read_text().splitlines():
            _, cx, cy, w, h = map(float, line.split())
            d.rectangle([(cx - w / 2) * 256, (cy - h / 2) * 256, (cx + w / 2) * 256, (cy + h / 2) * 256],
                        outline=(255, 140, 0), width=2)
        d.text((4, 4), f"{r.split} {r.kind} {r.named_zone[:12]}", fill=(255, 255, 255))
        sheet.paste(im, ((k % 4) * 263, (k // 4) * 263))
    sheet.save(root.parent / "qa_sample.png")
    shutil.copy(root.parent / "qa_sample.png", IMG / "cv_training_labels.png")
    plots = ROOT / "runs_plots"
    for src, dst in (("test/val_batch0_pred.jpg", "cv_test_predictions.jpg"), ("test/val_batch0_labels.jpg", "cv_test_labels.jpg"),
                     ("blacksea_s1/results.png", "cv_training_curves.png")):
        if (plots / src).exists():
            shutil.copy(plots / src, IMG / dst)
        else:
            print("missing", plots / src)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--gallery", action="store_true")
    ap.add_argument("--cv", action="store_true")
    args = ap.parse_args()
    IMG.mkdir(parents=True, exist_ok=True)
    forecast_skill()
    forecast_map()
    shutil.copy(OUT / "s1_rfi_map.png", IMG / "rfi_frequency_map.png")
    shutil.copy(OUT / "black_sea_hotspots.png", IMG / "hotspots_map.png")
    if args.gallery:
        gallery()
    if args.cv:
        cv_images()
    print("figures written to", IMG)


if __name__ == "__main__":
    main()
