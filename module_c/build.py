"""Train and evaluate Module C2/C3 end to end (plan §11.4-11.6, §15), write the models and the report.

    python -I module_c/build.py                 # from the repo root; ~5-10 min on a laptop
    python -I module_c/build.py --events 30     # quicker, fewer synthetic events per kind

Pipeline: audio -> reference node DSP (edge.py, gates 1-2) -> 23-byte frame -> decode -> causal features per event
(features.py) -> head 1 (DroneClass) -> gates 3-4 (gates.py) -> head 2 (PayloadStatus) for drones.
Data: physics synthesiser (synth.py; train and test from different seeds), ESC-50 and the Svanström recordings
(datasets.py). Outputs: module_c/models/ (head1.joblib, head2.joblib, meta.json), module_c/out/eval/ (report.md,
metrics.json, charts). Every number in the report is measured by this script; none is typed in.
"""
from __future__ import annotations

import argparse
import json
import pickle
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

if __package__ in (None, ""):                       # `python -I module_c/build.py`: make the repo root importable
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import joblib  # noqa: E402
import numpy as np  # noqa: E402
from sklearn.ensemble import HistGradientBoostingClassifier  # noqa: E402
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score, precision_recall_fscore_support, roc_auc_score  # noqa: E402

from module_c import datasets, gates, synth  # noqa: E402
from module_c.edge import FS, NodeDSP, WindowContext, to_fs  # noqa: E402
from module_c.features import FEATURES, EventState, frame_features  # noqa: E402
from module_c.frame import quantize  # noqa: E402

ROOT = Path(__file__).resolve().parent
CACHE = ROOT / "raw" / "cache"
MODELS = ROOT / "models"
OUT = ROOT / "out" / "eval"
CLASSES = ["drone_fixed_wing", "drone_multirotor", "aircraft_helicopter", "vehicle_road", "background_wind"]
DRONE_KINDS = ("shahed", "gerbera", "multirotor_loaded", "multirotor_empty")
PAYLOAD_MIN_CONF = 0.60         # below this head 2 says `unknown` (decision 0034)


# ---------------------------------------------------------------- full-audio baseline (plan §11.4 "Mode B")
def _mel_bank(n_fft: int = 2000, n_mels: int = 64, fmin: float = 70.0, fmax: float = 4000.0) -> np.ndarray:
    hz = lambda m: 700 * (10 ** (m / 2595) - 1)  # noqa: E731
    mel = lambda f: 2595 * np.log10(1 + f / 700)  # noqa: E731
    edges = hz(np.linspace(mel(fmin), mel(fmax), n_mels + 2))
    f = np.fft.rfftfreq(n_fft, 1 / FS)
    bank = np.zeros((n_mels, len(f)))
    for i in range(n_mels):
        lo, c, hi = edges[i], edges[i + 1], edges[i + 2]
        bank[i] = np.clip(np.minimum((f - lo) / (c - lo), (hi - f) / (hi - c)), 0, None)
    return bank


MEL = _mel_bank()


def logmel_stats(seg: np.ndarray) -> np.ndarray:
    """64 log-mel bands over 8 sub-frames of 125 ms, level-normalised; mean and std per band (128 values)."""
    fr = seg[: 8 * 2000].reshape(8, 2000) * np.hanning(2000)
    p = np.abs(np.fft.rfft(fr, axis=1)) ** 2
    lm = np.log10(p @ MEL.T + 1e-12)
    lm = lm - lm.mean()
    return np.concatenate([lm.mean(axis=0), lm.std(axis=0)]).astype(np.float32)


# ---------------------------------------------------------------- frames from synthetic events and real clips
def synth_rows(kind: str, seed: int, split: str) -> list[dict]:
    rng = np.random.default_rng(seed)
    ev = synth.render(kind, rng)
    dsp = NodeDSP()
    n = dsp.n
    env = ev.env
    for i in range(int(ev.pre_roll_s)):
        dsp.window(ev.audio[i * n:(i + 1) * n], WindowContext(t_s=float(i), **env))
    rows = []
    for w in ev.windows:
        i = int(w["t_s"])
        seg = ev.audio[i * n:(i + 1) * n]
        if "azimuth_deg" in w:
            sigma = float(np.clip(15 - 0.5 * w["snr_db"], 2, 15))
            az, el = (w["azimuth_deg"] + rng.normal(0, sigma)) % 360, w["elevation_deg"] + rng.normal(0, sigma / 2)
        else:
            sigma, az, el = 15.0, float(rng.uniform(0, 360)), float(rng.uniform(0, 60))
        ctx = WindowContext(t_s=float(i), azimuth_deg=az, elevation_deg=el, bearing_sigma_deg=sigma,
                            vibration_g=w["vibration_g"], tdoa_ref=seed % 64, **env)
        r = dsp.window(seg, ctx)
        rows.append({"source": "synth", "kind": kind, "event": f"{kind}-{seed}", "label": ev.drone_class,
                     "payload": ev.payload, "split": split, "t_s": float(i), "gate": r.gate, "frame": r.frame,
                     "has_doa": True, "snr_db": w["snr_db"], "dist_m": w.get("dist_m"), "v_radial_mps": w.get("v_radial_mps"),
                     "rpm_true": (ev.source.meta.get("rpm") if ev.source else None),
                     "logmel": logmel_stats(seg) if r.frame is not None else None})
    return rows


def real_rows(clip: datasets.Clip) -> list[dict]:
    x, fs = datasets.read_wav(clip.path)
    x = to_fs(x, fs)
    dsp = NodeDSP()
    rows = []
    for i in range(len(x) // dsp.n):
        seg = x[i * dsp.n:(i + 1) * dsp.n]
        r = dsp.window(seg, WindowContext(t_s=float(i)))
        rows.append({"source": clip.source, "kind": clip.category, "event": f"{clip.source}-{clip.clip_id}",
                     "label": clip.label, "payload": None, "split": clip.split, "fold": clip.fold, "t_s": float(i),
                     "gate": r.gate, "frame": r.frame, "has_doa": False, "snr_db": None, "dist_m": None,
                     "v_radial_mps": None, "rpm_true": None, "logmel": logmel_stats(seg) if r.frame is not None else None})
    return rows


def collect(n_train: int, n_test: int, jobs: int) -> list[dict]:
    CACHE.mkdir(parents=True, exist_ok=True)
    key = CACHE / f"rows_{n_train}_{n_test}.pkl"
    if key.exists():
        return pickle.loads(key.read_bytes())
    t0 = time.time()
    tasks = [(k, 10_000 + 100 * j + i, "train") for j, k in enumerate(synth.KINDS) for i in range(n_train)]
    tasks += [(k, 90_000 + 100 * j + i, "test") for j, k in enumerate(synth.KINDS) for i in range(n_test)]
    synth_out = joblib.Parallel(n_jobs=jobs)(joblib.delayed(synth_rows)(*t) for t in tasks)
    print(f"synthetic: {len(tasks)} events in {time.time() - t0:.0f} s", flush=True)
    t0 = time.time()
    real_out = joblib.Parallel(n_jobs=jobs)(joblib.delayed(real_rows)(c) for c in datasets.clips())
    print(f"real: {len(real_out)} clips in {time.time() - t0:.0f} s", flush=True)
    rows = [r for rs in synth_out + real_out for r in rs]
    key.write_bytes(pickle.dumps(rows))
    return rows


# ---------------------------------------------------------------- causal features per event
def _featurise_event(evs: list[dict]) -> list[dict]:
    evs = sorted(evs, key=lambda r: r["t_s"])
    st_q, st_raw = EventState(), EventState()
    out = []
    for r in evs:
        if r["frame"] is None:
            continue
        fq = quantize(r["frame"])
        st_q.update(r["t_s"], fq, r["has_doa"])
        st_raw.update(r["t_s"], r["frame"], r["has_doa"])
        r["x"], r["info"] = frame_features(fq, st_q)
        r["x_raw"], _ = frame_features(r["frame"], st_raw)
        r["x_iso"] = frame_features(fq, st_q, dist_m=r["dist_m"])[0] if r["dist_m"] is not None else r["x"]
        r["gate_stats"] = gates.stats(st_q)
        r["frame_q"] = fq
        out.append(r)
    return out


def featurise(rows: list[dict], jobs: int = -1) -> list[dict]:
    """Adds quantised features (x), unquantised features (x_raw), gate statistics and, for synthetic rows, the
    gate-4a features with the true distance (x_iso). Frames of one event are processed in time order (causal)."""
    by_event = defaultdict(list)
    for r in rows:
        by_event[r["event"]].append(r)
    parts = joblib.Parallel(n_jobs=jobs)(joblib.delayed(_featurise_event)(evs) for evs in by_event.values())
    return [r for p in parts for r in p]


# ---------------------------------------------------------------- models
def head_model(seed: int = 42) -> HistGradientBoostingClassifier:
    return HistGradientBoostingClassifier(max_iter=300, learning_rate=0.08, max_leaf_nodes=31, l2_regularization=1.0,
                                          class_weight="balanced", random_state=seed)


REAL_WEIGHTS = (1.0, 3.0, 10.0, 30.0)


def fit_head1(rows: list[dict], feat: str = "x", real_weight: float = 1.0):
    """Real recordings can be weighted up against the far more numerous synthetic frames (decision 0035)."""
    m = head_model()
    w = np.array([1.0 if r["source"] == "synth" else real_weight for r in rows])
    m.fit(np.stack([r[feat] for r in rows]), [r["label"] for r in rows], sample_weight=w)
    return m


def _clip_no(r: dict) -> int:
    return int(r["event"].rsplit("_", 1)[1])


def select_real_weight(syn_tr: list[dict], real_tr: list[dict]) -> tuple[float, list[dict]]:
    """Pick the real-sample weight on a validation split carved out of the TRAINING recordings only:
    fit on ESC-50 folds 1-3 + Svanström clips 001-010 (+ all synthetic train), score on fold 4 + clips 011-020."""
    is_val = lambda r: (r["source"] == "esc50" and r["fold"] == 4) or (r["source"] == "svanstrom" and _clip_no(r) > 10)  # noqa: E731
    fit_part = syn_tr + [r for r in real_tr if not is_val(r)]
    val = [r for r in real_tr if is_val(r)]
    table = []
    for w in REAL_WEIGHTS:
        m = fit_head1(fit_part, real_weight=w)
        predict_head1(m, val)
        yt, yp = [r["label"] for r in val], [r["pred"] for r in val]
        d = drone_binary(val)
        table.append({"real_weight": w, "val_macro_f1": round(f1_score(yt, yp, labels=sorted(set(yt)), average="macro"), 3),
                      "val_drone_recall": d["drone_recall"], "val_drone_frames": d["drone_frames"],
                      "val_false_drone_frames": d["false_drone_frames"], "val_non_drone_frames": d["non_drone_frames"]})
    best = max(table, key=lambda t: (t["val_macro_f1"], -t["real_weight"]))
    return best["real_weight"], table


def head2_x(rows: list[dict], feat: str = "x", cls_key: str = "label") -> np.ndarray:
    return np.stack([np.append(r[feat], 1.0 if r[cls_key] == "drone_fixed_wing" else 0.0) for r in rows])


def fit_head2(rows: list[dict], feat: str = "x"):
    m = head_model()
    m.fit(head2_x(rows, feat), [1 if r["payload"] == "armed_or_loaded" else 0 for r in rows])
    return m


def predict_head1(m, rows: list[dict], feat: str = "x") -> None:
    if not rows:
        return
    p = m.predict_proba(np.stack([r[feat] for r in rows]))
    for r, pr in zip(rows, p):
        k = int(np.argmax(pr))
        r["pred_raw"], r["conf"] = m.classes_[k], float(pr[k])
        r["pred"], r["gate_fired"] = gates.decide(r["pred_raw"], r["gate_stats"], r["has_doa"])


# ---------------------------------------------------------------- metrics helpers
def class_table(rows: list[dict], pred_key: str = "pred") -> tuple[list[dict], np.ndarray, list[str]]:
    y = [r["label"] for r in rows]
    p = [r[pred_key] for r in rows]
    labels = [c for c in CLASSES if c in set(y) | set(p)]
    pr, rc, f1, sup = precision_recall_fscore_support(y, p, labels=labels, zero_division=0)
    tab = [{"class": c, "precision": round(float(a), 3), "recall": round(float(b), 3), "f1": round(float(d), 3), "frames": int(s)}
           for c, a, b, d, s in zip(labels, pr, rc, f1, sup)]
    return tab, confusion_matrix(y, p, labels=labels), labels


def drone_binary(rows: list[dict], pred_key: str = "pred") -> dict:
    y = np.array([r["label"] in gates.DRONES for r in rows])
    p = np.array([r[pred_key] in gates.DRONES for r in rows])
    tp, fn, fp = int((y & p).sum()), int((y & ~p).sum()), int((~y & p).sum())
    return {"drone_frames": int(y.sum()), "drone_recall": round(tp / max(tp + fn, 1), 3),
            "non_drone_frames": int((~y).sum()), "drone_precision": round(tp / max(tp + fp, 1), 3),
            "false_drone_frames": fp}


def payload_eval(m2, rows: list[dict], cls_key: str, feat: str = "x") -> dict:
    if not rows:
        return {}
    p = m2.predict_proba(head2_x(rows, feat, cls_key))[:, 1]
    y = np.array([1 if r["payload"] == "armed_or_loaded" else 0 for r in rows])
    conf = np.maximum(p, 1 - p)
    cover = conf >= PAYLOAD_MIN_CONF
    yhat = (p >= 0.5).astype(int)
    return {"frames": int(len(y)), "accuracy": round(accuracy_score(y, yhat), 3),
            "roc_auc": round(roc_auc_score(y, p), 3) if len(set(y)) == 2 else None,
            "decided_share": round(float(cover.mean()), 3),
            "accuracy_when_decided": round(accuracy_score(y[cover], yhat[cover]), 3) if cover.any() else None,
            "_p": p, "_y": y}


# ---------------------------------------------------------------- charts
BLUE, ORANGE, INK, INK2, GRID = "#257de0", "#f47230", "#191919", "#666666", "#e7e7e7"


def charts(res: dict) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.family": ["Helvetica", "Arial", "DejaVu Sans"], "font.size": 9})
    short = {"drone_fixed_wing": "fixed-wing drone", "drone_multirotor": "multirotor", "aircraft_helicopter": "aircraft/heli",
             "vehicle_road": "ground engine", "background_wind": "background"}
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.6), facecolor="white")
    for ax, key, title in zip(axes, ("real_test", "synth_test"), ("Real recordings never seen in training", "Synthetic test events (new seeds)")):
        cm, labels = np.array(res[key]["confusion"]), res[key]["confusion_labels"]
        norm = cm / np.maximum(cm.sum(axis=1, keepdims=True), 1)
        ax.imshow(norm, cmap="Blues", vmin=0, vmax=1)
        for i in range(len(labels)):
            for j in range(len(labels)):
                if cm[i, j]:
                    ax.text(j, i, f"{norm[i, j]:.0%}\n({cm[i, j]})", ha="center", va="center", fontsize=7,
                            color="white" if norm[i, j] > 0.55 else INK)
        ax.set_xticks(range(len(labels)), [short[c] for c in labels], rotation=30, ha="right")
        ax.set_yticks(range(len(labels)), [short[c] for c in labels])
        ax.set_xlabel("predicted (after gates 3-4)", color=INK2)
        ax.set_ylabel("true", color=INK2)
        ax.set_title(title, loc="left", fontsize=10, color=INK)
    fig.suptitle("Head 1 - what made the sound (share of each true class; frame counts in brackets)", x=0.01, ha="left", fontsize=11)
    fig.tight_layout()
    fig.savefig(OUT / "confusion.png", dpi=130)
    plt.close(fig)

    bins = res["payload_by_snr"]
    fig, ax = plt.subplots(figsize=(8, 4.2), facecolor="white")
    xs = np.arange(len(bins["labels"]))
    for k, (name, color) in enumerate((("fixed_wing", BLUE), ("multirotor", ORANGE))):
        vals = [v if v is not None else 0 for v in bins[name]]
        b = ax.bar(xs + (k - 0.5) * 0.38, vals, width=0.36, color=color, label={"fixed_wing": "Fixed-wing: Shahed-class vs Gerbera-class",
                   "multirotor": "Multirotor: loaded vs empty"}[name], edgecolor="white", linewidth=2, zorder=3)
        for rect, v, n in zip(b, bins[name], bins[name + "_n"]):
            if v is not None:
                ax.text(rect.get_x() + rect.get_width() / 2, v + 0.01, f"{v:.0%}\nn={n}", ha="center", va="bottom", fontsize=7, color=INK)
    ax.axhline(0.85, color=INK2, lw=1, ls=(0, (3, 2)), zorder=4)
    ax.text(len(xs) - 0.5, 0.86, "plan target 85 %", fontsize=7, color=INK2, ha="right")
    ax.set_xticks(xs, bins["labels"])
    ax.set_xlabel("signal-to-noise ratio of the window, 70-4000 Hz", color=INK2)
    ax.set_ylim(0, 1.12)
    ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
    ax.set_ylabel("head 2 accuracy (synthetic test)", color=INK2)
    ax.grid(axis="y", color=GRID, zorder=0)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.legend(frameon=False, loc="lower right", fontsize=8)
    ax.set_title("Head 2 - armed / loaded vs decoy / empty, by SNR (synthetic only: no public recordings exist)", loc="left", fontsize=10)
    fig.tight_layout()
    fig.savefig(OUT / "payload_by_snr.png", dpi=130)
    plt.close(fig)

    rng_ = res["detection_by_distance"]
    fig, ax = plt.subplots(figsize=(8, 4.2), facecolor="white")
    for name, color in (("shahed", BLUE), ("gerbera", "#00a37a"), ("multirotor", ORANGE)):
        d = rng_[name]
        ok = [i for i, v in enumerate(d["detected"]) if v is not None]
        ax.plot([d["centers_m"][i] for i in ok], [d["detected"][i] for i in ok], marker="o", ms=6, lw=2, color=color,
                label={"shahed": "Shahed-class", "gerbera": "Gerbera-class", "multirotor": "multirotor"}[name])
    ax.set_xscale("log")
    ax.set_xlabel("slant distance from the node (m)", color=INK2)
    ax.set_ylabel("share of 1-s windows: frame sent and classified as drone", color=INK2)
    ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
    ax.set_ylim(0, 1.05)
    ax.grid(color=GRID)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.legend(frameon=False, fontsize=8)
    ax.set_title("End to end (node gates 1-2 + cloud): detection by distance, synthetic test, coastal background 35-55 dB", loc="left", fontsize=10)
    fig.tight_layout()
    fig.savefig(OUT / "detection_by_distance.png", dpi=130)
    plt.close(fig)


# ---------------------------------------------------------------- main
def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--events", type=int, default=60, help="synthetic training events per kind")
    ap.add_argument("--test-events", type=int, default=25, help="synthetic test events per kind")
    ap.add_argument("--jobs", type=int, default=-1)
    args = ap.parse_args()
    MODELS.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    t_start = time.time()

    rows_all = collect(args.events, args.test_events, args.jobs)
    windows = Counter((r["source"], r["split"]) for r in rows_all)
    sent = Counter((r["source"], r["split"]) for r in rows_all if r["frame"] is not None)
    rows = featurise(rows_all, args.jobs)
    print(f"frames sent by the node: {len(rows)} of {len(rows_all)} windows", flush=True)

    syn_tr = [r for r in rows if r["source"] == "synth" and r["split"] == "train"]
    syn_te = [r for r in rows if r["source"] == "synth" and r["split"] == "test"]
    real_tr = [r for r in rows if r["source"] != "synth" and r["split"] == "train"]
    real_te = [r for r in rows if r["source"] != "synth" and r["split"] == "test"]
    res: dict = {"windows": {f"{a}/{b}": n for (a, b), n in windows.items()},
                 "frames_sent": {f"{a}/{b}": n for (a, b), n in sent.items()}}

    # ---- head 1 (real-sample weight chosen on a validation split of the training recordings)
    real_w, sel = select_real_weight(syn_tr, real_tr)
    res["real_weight_selection"] = {"chosen": real_w, "table": sel}
    print(f"real-sample weight chosen on validation: {real_w}", flush=True)
    m1 = fit_head1(syn_tr + real_tr, real_weight=real_w)
    for name, part in (("real_test", real_te), ("synth_test", syn_te)):
        predict_head1(m1, part)
        tab, cm, labels = class_table(part)
        tab_raw, _, _ = class_table(part, "pred_raw")
        res[name] = {"per_class": tab, "per_class_before_gates": tab_raw, "confusion": cm.tolist(), "confusion_labels": labels,
                     "macro_f1": round(f1_score([r["label"] for r in part], [r["pred"] for r in part],
                                                labels=sorted({r["label"] for r in part}), average="macro"), 3),
                     "drone": drone_binary(part), "drone_before_gates": drone_binary(part, "pred_raw"),
                     "gates_fired": dict(Counter(r["gate_fired"] for r in part if r["gate_fired"]))}
    # real test by source (Svanström drones are the only real drone recordings)
    sv = [r for r in real_te if r["source"] == "svanstrom"]
    res["real_test_svanstrom"] = {"per_class": class_table(sv)[0], "drone": drone_binary(sv)}

    # synthetic-only head 1 tested on real recordings: does the synthesiser transfer?
    m1_syn = fit_head1(syn_tr)
    predict_head1(m1_syn, real_te)
    res["synth_only_on_real"] = {"per_class": class_table(real_te)[0], "drone": drone_binary(real_te)}
    predict_head1(m1, real_te)                                  # restore the deployed predictions

    # ---- false drone alarms per hour of real non-drone audio: 5-fold cross-validation over the ESC-50 folds
    esc_all = [r for r in rows if r["source"] == "esc50"]
    kind_of = {r["event"]: r["kind"] for r in esc_all}
    sv_tr = [r for r in rows if r["source"] == "svanstrom" and r["split"] == "train"]
    fp_frames, fp_clips, clips_n = 0, Counter(), 0
    for fold in range(1, 6):
        m = fit_head1(syn_tr + sv_tr + [r for r in esc_all if r["fold"] != fold], real_weight=real_w)
        part = [r for r in esc_all if r["fold"] == fold]
        predict_head1(m, part)
        for r in part:
            if r["pred"] in gates.DRONES:
                fp_frames += 1
                fp_clips[r["event"]] += 1
        clips_n += sum(1 for r in rows_all if r["source"] == "esc50" and r["fold"] == fold and r["t_s"] == 0)
    hours = clips_n * 5 / 3600
    res["false_alarms"] = {"audio_hours": round(hours, 2), "clips": clips_n, "drone_frames": fp_frames,
                           "drone_frames_per_hour": round(fp_frames / hours, 1), "clips_with_a_drone_frame": len(fp_clips),
                           "clips_with_2plus_drone_frames": sum(v >= 2 for v in fp_clips.values()),
                           "clips_with_3plus_drone_frames": sum(v >= 3 for v in fp_clips.values()),
                           "clips_per_hour_2plus": round(sum(v >= 2 for v in fp_clips.values()) / hours, 1),
                           "clips_per_hour_3plus": round(sum(v >= 3 for v in fp_clips.values()) / hours, 1),
                           "categories": dict(Counter(kind_of[e] for e in fp_clips).most_common(10))}
    predict_head1(m1, real_te)                                  # back to the deployed model's predictions

    # ---- head 2 (synthetic only)
    d_tr = [r for r in syn_tr if r["kind"] in DRONE_KINDS]
    d_te = [r for r in syn_te if r["kind"] in DRONE_KINDS]
    m2 = fit_head2(d_tr)
    for r in d_te:
        r["label_pred"] = r["pred"]
    ev_true = payload_eval(m2, d_te, "label")
    ev_pred = payload_eval(m2, d_te, "label_pred")
    res["payload"] = {"with_true_class": {k: v for k, v in ev_true.items() if not k.startswith("_")},
                      "with_head1_class": {k: v for k, v in ev_pred.items() if not k.startswith("_")}}
    for fam, kinds in (("fixed_wing", ("shahed", "gerbera")), ("multirotor", ("multirotor_loaded", "multirotor_empty"))):
        part = [r for r in d_te if r["kind"] in kinds]
        res["payload"][fam] = {k: v for k, v in payload_eval(m2, part, "label").items() if not k.startswith("_")}
    # by SNR and by radial speed (Doppler invariance)
    edges = [-99, 0, 5, 10, 20, 99]
    lab = ["< 0 dB", "0-5 dB", "5-10 dB", "10-20 dB", "> 20 dB"]
    snr_bins = {"labels": lab}
    for fam, kinds in (("fixed_wing", ("shahed", "gerbera")), ("multirotor", ("multirotor_loaded", "multirotor_empty"))):
        accs, ns = [], []
        for lo, hi in zip(edges[:-1], edges[1:]):
            part = [r for r in d_te if r["kind"] in kinds and lo <= r["snr_db"] < hi]
            e = payload_eval(m2, part, "label") if len(part) >= 10 and len({r["payload"] for r in part}) == 2 else None
            accs.append(e["accuracy"] if e else None)
            ns.append(len(part))
        snr_bins[fam], snr_bins[fam + "_n"] = accs, ns
    res["payload_by_snr"] = snr_bins
    vb = []
    for lo, hi in ((0, 10), (10, 25), (25, 40), (40, 60)):
        part = [r for r in d_te if r["kind"] in ("shahed", "gerbera") and lo <= abs(r["v_radial_mps"]) < hi]
        e = payload_eval(m2, part, "label") if len(part) >= 10 and len({r["payload"] for r in part}) == 2 else None
        vb.append({"radial_speed_mps": f"{lo}-{hi}", "frames": len(part), "accuracy": e["accuracy"] if e else None})
    res["payload_fixed_wing_by_radial_speed"] = vb
    # gate 4a: what knowing the distance would buy (WEAKNESSES W4)
    db = []
    m2_iso = fit_head2(d_tr, "x_iso")
    for lo, hi in ((0, 300), (300, 800), (800, 3000)):
        part = [r for r in d_te if r["kind"] in ("shahed", "gerbera") and lo <= r["dist_m"] < hi]
        if len(part) >= 10 and len({r["payload"] for r in part}) == 2:
            db.append({"distance_m": f"{lo}-{hi}", "frames": len(part), "accuracy": payload_eval(m2, part, "label")["accuracy"],
                       "accuracy_with_distance_known": payload_eval(m2_iso, part, "label", "x_iso")["accuracy"]})
    res["payload_fixed_wing_by_distance"] = db

    # ---- what the 23-byte frame costs (plan §11.6: < 3 % drop against full audio)
    abl = {}
    for name, feat in (("23-byte frame", "x"), ("same features, not quantised", "x_raw")):
        m = fit_head1(syn_tr + real_tr, feat, real_weight=real_w)
        out = {}
        for part_name, part in (("real_test", real_te), ("synth_test", syn_te)):
            yp = m.predict(np.stack([r[feat] for r in part]))
            out[part_name] = round(f1_score([r["label"] for r in part], yp, labels=sorted({r["label"] for r in part}), average="macro"), 3)
        m2a = fit_head2(d_tr, feat)
        out["payload_accuracy"] = payload_eval(m2a, d_te, "label", feat)["accuracy"]
        abl[name] = out
    mf = head_model().fit(np.stack([r["logmel"] for r in syn_tr + real_tr]), [r["label"] for r in syn_tr + real_tr],
                          sample_weight=np.array([1.0 if r["source"] == "synth" else real_w for r in syn_tr + real_tr]))
    m2f = head_model().fit(np.stack([np.append(r["logmel"], 1.0 if r["label"] == "drone_fixed_wing" else 0.0) for r in d_tr]),
                           [1 if r["payload"] == "armed_or_loaded" else 0 for r in d_tr])
    abl["full audio (log-mel, 128 values)"] = {
        "real_test": round(f1_score([r["label"] for r in real_te], mf.predict(np.stack([r["logmel"] for r in real_te])),
                                    labels=sorted({r["label"] for r in real_te}), average="macro"), 3),
        "synth_test": round(f1_score([r["label"] for r in syn_te], mf.predict(np.stack([r["logmel"] for r in syn_te])),
                                     labels=sorted({r["label"] for r in syn_te}), average="macro"), 3),
        "payload_accuracy": round(accuracy_score([1 if r["payload"] == "armed_or_loaded" else 0 for r in d_te],
                                                 m2f.predict(np.stack([np.append(r["logmel"], 1.0 if r["label"] == "drone_fixed_wing" else 0.0) for r in d_te]))), 3)}
    res["ablation"] = abl

    # ---- end to end by distance (all windows of synthetic test events, sent or not)
    by_ev = defaultdict(list)
    for r in rows_all:
        if r["source"] == "synth" and r["split"] == "test":
            by_ev[r["event"]].append(r)
    pred_by_key = {(r["event"], r["t_s"]): r["pred"] for r in syn_te}
    dist_edges = np.array([10, 30, 100, 300, 1000, 3000])
    det = {}
    for name, kinds in (("shahed", ("shahed",)), ("gerbera", ("gerbera",)), ("multirotor", ("multirotor_loaded", "multirotor_empty"))):
        ok_n, tot_n = np.zeros(len(dist_edges) - 1), np.zeros(len(dist_edges) - 1)
        for evr in by_ev.values():
            for r in evr:
                if r["kind"] not in kinds or r["dist_m"] is None:
                    continue
                b = np.searchsorted(dist_edges, r["dist_m"]) - 1
                if 0 <= b < len(tot_n):
                    tot_n[b] += 1
                    ok_n[b] += pred_by_key.get((r["event"], r["t_s"])) in gates.DRONES
        det[name] = {"centers_m": [round(float(np.sqrt(a * b))) for a, b in zip(dist_edges[:-1], dist_edges[1:])],
                     "windows": tot_n.astype(int).tolist(),
                     "detected": [round(float(o / t), 3) if t >= 10 else None for o, t in zip(ok_n, tot_n)]}
    res["detection_by_distance"] = det

    # ---- why gates 3-4 rarely act on the real test clips: they need history
    ev_frames = defaultdict(list)
    for r in real_te:
        ev_frames[r["event"]].append(r["t_s"])
    res["gate_coverage_real_test"] = {"events_with_sent_frames": len(ev_frames),
                                      "events_with_4plus_frames_gate3a": sum(len(v) >= 4 for v in ev_frames.values()),
                                      "events_spanning_5s_gate3b": sum(max(v) - min(v) >= 5 for v in ev_frames.values())}
    # ---- est_rpm against the synthetic truth (rpm = 60 f0 at the source, decision 0035)
    rpm_acc = {}
    for kind in DRONE_KINDS:
        part = [r for r in syn_te if r["kind"] == kind and r.get("rpm_true")]
        if part:
            ratio = np.array([60 * r["info"]["f0_dedoppler_hz"] / r["rpm_true"] for r in part])
            rpm_acc[kind] = {"frames": len(part), "within_10pct": round(float(np.mean(np.abs(ratio - 1) <= 0.10)), 3),
                             "twice_too_high": round(float(np.mean(np.abs(ratio - 2) <= 0.2)), 3)}
    res["est_rpm_accuracy"] = rpm_acc

    # ---- save the deployed models
    joblib.dump(m1, MODELS / "head1.joblib")
    joblib.dump(m2, MODELS / "head2.joblib")
    import sklearn
    meta = {"features": FEATURES, "head2_extra_feature": "is_fixed_wing", "head1_classes": list(map(str, m1.classes_)),
            "real_sample_weight": real_w,
            "payload_min_conf": PAYLOAD_MIN_CONF, "sklearn": sklearn.__version__, "trained_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "training_frames": {"synthetic": len(syn_tr), "real": len(real_tr), "head2_synthetic_drones": len(d_tr)},
            "synthetic_events_per_kind": {"train": args.events, "test": args.test_events}}
    (MODELS / "meta.json").write_text(json.dumps(meta, indent=1))
    res["meta"] = meta
    res["runtime_s"] = round(time.time() - t_start)
    (OUT / "metrics.json").write_text(json.dumps(res, indent=1, default=lambda o: None))
    charts(res)
    write_report(res)
    print(f"done in {res['runtime_s']} s -> {OUT}", flush=True)


def _md(rows: list[dict], cols: list[str]) -> str:
    head = "| " + " | ".join(cols) + " |\n|" + "---|" * len(cols) + "\n"
    return head + "\n".join("| " + " | ".join("" if r.get(c) is None else str(r.get(c)) for c in cols) + " |" for r in rows)


def write_report(res: dict) -> None:
    fa = res["false_alarms"]
    rt, st = res["real_test"], res["synth_test"]
    p = {k: defaultdict(lambda: None, v) for k, v in res["payload"].items()}
    lines = [
        "# Module C2/C3 evaluation (written by `module_c/build.py`)", "",
        f"Trained {res['meta']['trained_utc']}. Numbers below are measured, not typed in; rerun the script to reproduce them.", "",
        "## Data", "",
        "| Source | Windows (1 s) | Frames sent by the node (gates 1-2) |", "|---|---|---|",
        *[f"| {k} | {res['windows'][k]} | {res['frames_sent'].get(k, 0)} |" for k in sorted(res["windows"])], "",
        "Real recordings: ESC-50 (folds 1-4 train, 5 test) and the Svanström outdoor clips (001-020 train, 021-030 test). "
        "Synthetic events: physics synthesiser, test events from other seeds. Fixed-wing drones and every payload label "
        "exist only in synthetic data.", "",
        "## Head 1: what made the sound", "",
        f"Real recordings never seen in training: macro-F1 {rt['macro_f1']} over the classes they contain (no real fixed-wing drone exists). Drone recall {rt['drone']['drone_recall']} "
        f"on {rt['drone']['drone_frames']} real drone frames (Svanström multirotors); "
        f"{rt['drone']['false_drone_frames']} of {rt['drone']['non_drone_frames']} non-drone frames called a drone.", "",
        _md(rt["per_class"], ["class", "precision", "recall", "f1", "frames"]), "",
        f"Synthetic test: macro-F1 {st['macro_f1']}, drone recall {st['drone']['drone_recall']} on {st['drone']['drone_frames']} frames.", "",
        _md(st["per_class"], ["class", "precision", "recall", "f1", "frames"]), "",
        f"Gates 3-4 changed {sum(st['gates_fired'].values()) if st['gates_fired'] else 0} synthetic test frames "
        f"({st['gates_fired']}) and {sum(rt['gates_fired'].values()) if rt['gates_fired'] else 0} real ones ({rt['gates_fired']}). "
        f"Drone recall before / after the gates: synthetic {st['drone_before_gates']['drone_recall']} / {st['drone']['drone_recall']}, "
        f"false drone frames {st['drone_before_gates']['false_drone_frames']} / {st['drone']['false_drone_frames']}.", "",
        f"Trained on synthetic data only and tested on the real recordings: drone recall {res['synth_only_on_real']['drone']['drone_recall']}, "
        f"precision {res['synth_only_on_real']['drone']['drone_precision']}. This measures how far the synthesiser alone carries.", "",
        "![confusion](confusion.png)", "",
        "Model selection: real recordings are outnumbered by synthetic frames, so they get a sample weight chosen on a "
        "validation split of the training recordings (ESC-50 fold 4, Svanström clips 011-020), never on the test set. "
        f"Chosen: **{res['real_weight_selection']['chosen']}**.", "",
        _md(res["real_weight_selection"]["table"], ["real_weight", "val_macro_f1", "val_drone_recall", "val_drone_frames",
                                                     "val_false_drone_frames", "val_non_drone_frames"]), "",
        f"Gates 3-4 need an event's history: of the {res['gate_coverage_real_test']['events_with_sent_frames']} real test "
        f"clips with a frame, {res['gate_coverage_real_test']['events_with_4plus_frames_gate3a']} have the 4 frames gate 3a "
        f"needs and {res['gate_coverage_real_test']['events_spanning_5s_gate3b']} span the 5 s gate 3b needs. The 5-10 s "
        "public clips are too short for them; on real passes of 20-60 s they apply.", "",
        "## False drone alarms on real non-drone audio", "",
        f"5-fold cross-validation over all ESC-50 folds ({fa['clips']} clips, {fa['audio_hours']} h): {fa['drone_frames']} frames "
        f"called a drone, **{fa['drone_frames_per_hour']} per hour**, in {fa['clips_with_a_drone_frame']} clips. "
        f"Requiring 2 drone frames in the same 5-s clip leaves {fa['clips_with_2plus_drone_frames']} clips "
        f"({fa['clips_per_hour_2plus']} per hour); requiring 3 leaves {fa['clips_with_3plus_drone_frames']} "
        f"({fa['clips_per_hour_3plus']} per hour). "
        f"Most frequent sources: {fa['categories']}. ESC-50 is a library of loud, distinct sound events, much denser than "
        "a quiet coastline, so this is a pessimistic rate. It is still far from the plan's target of under one false alarm "
        "per node per day for single frames; module E's rule of two confirming nodes (plan §13.1) is what has to close the gap.", "",
        "## Head 2: armed or loaded vs decoy or empty (synthetic only)", "",
        f"With the true class: accuracy {p['with_true_class']['accuracy']}, ROC-AUC {p['with_true_class']['roc_auc']} on "
        f"{p['with_true_class']['frames']} frames. With the class from head 1: accuracy {p['with_head1_class']['accuracy']}. "
        f"Fixed-wing (Shahed-class vs Gerbera-class): {p['fixed_wing']['accuracy']} (AUC {p['fixed_wing']['roc_auc']}). "
        f"Multirotor (loaded vs empty): {p['multirotor']['accuracy']} (AUC {p['multirotor']['roc_auc']}). "
        f"Frames under {PAYLOAD_MIN_CONF} confidence are reported as `unknown`: {1 - (p['with_true_class']['decided_share'] or 0):.0%} of them; "
        f"on the rest accuracy is {p['with_true_class']['accuracy_when_decided']}.", "",
        "These numbers test the model against the same physics that generated its training data. They show the "
        "pipeline works and how it degrades with noise and speed; they do not show it would recognise a real Shahed.", "",
        "![payload](payload_by_snr.png)", "",
        "Engine speed (`est_rpm` = 60 x f0 at the source) against the synthetic truth:", "",
        _md([{"kind": k, **v} for k, v in res["est_rpm_accuracy"].items()], ["kind", "frames", "within_10pct", "twice_too_high"]), "",
        "Fixed-wing engines: the node reports the shaft rate (lowest-fundamental rule). Multirotors: the shaft order is "
        "often too weak to hear, so the blade rate is reported and the estimate reads twice too high.", "",
        "By radial speed (fixed-wing; Doppler shifts f0 by up to 15 %):", "",
        _md(res["payload_fixed_wing_by_radial_speed"], ["radial_speed_mps", "frames", "accuracy"]), "",
        "By distance, and what gate 4a would add if the distance were known (WEAKNESSES W4):", "",
        _md(res["payload_fixed_wing_by_distance"], ["distance_m", "frames", "accuracy", "accuracy_with_distance_known"]), "",
        "## What the 23-byte frame costs", "",
        "Macro-F1 of head 1 and accuracy of head 2 when the same models see the 23-byte frame, the same features "
        "before quantisation, or the full 1-s audio (128 log-mel statistics, plan §11.4 'Mode B'):", "",
        _md([{"input": k, **v} for k, v in res["ablation"].items()], ["input", "real_test", "synth_test", "payload_accuracy"]), "",
        "## End to end: detection by distance", "",
        "Share of 1-s windows of synthetic test passes in which the node sends a frame and the cloud calls it a drone:", "",
        _md([{"kind": k, **{f"{c} m": v for c, v in zip(d["centers_m"], d["detected"])}} for k, d in res["detection_by_distance"].items()],
            ["kind"] + [f"{c} m" for c in res["detection_by_distance"]["shahed"]["centers_m"]]), "",
        "![range](detection_by_distance.png)", "",
        f"Runtime {res['runtime_s']} s.",
    ]
    (OUT / "report.md").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
