"""Next-week "where to look" forecaster on the H3 weekly panel.

For each target - any incident, drone incident, GNSS jamming spike - a gradient-boosted classifier
(LightGBM when importable, else scikit-learn HistGradientBoosting: the same histogram-GBDT family, no
OpenMP system dependency) is trained on the chronological `train` weeks with fixed hyper-parameters
(no tuning on val/test) and scored on `val` and `test` against two non-learned baselines:
  persistence  - last week's level  (incidents_t0 / drone_incidents_t0 / jamming_ratio_t0)
  recent_mean  - 4-week level        (incidents_roll4w / jamming_roll4w_mean)
Operational metric: precision@K = share of the K cells flagged for next week that had the event,
recall@K = share of the week's events caught by those K cells (both averaged over weeks, K=20 of 368).
PR-AUC (average precision) is reported as a threshold-free check. The final model is refit on every
target-bearing week and scores the most recent week -> data/outputs/next_week_watchlist.csv (the jamming list
only ranks cells with GPSJam coverage in the last 4 weeks, so every flagged cell can be checked next week).
"""
from __future__ import annotations

import logging

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, roc_auc_score

from src import config as C
from src import gazetteer
from src.transform.build_panel import PANEL_FEATURES

log = logging.getLogger(__name__)
K = 20
TARGETS = {  # name -> (target column, persistence score, recent-mean score)
    "incident": ("target_any_incident_next_week", "incidents_t0", "incidents_roll4w"),
    "drone": ("target_drone_next_week", "drone_incidents_t0", "incidents_roll4w"),
    "jamming_spike": ("target_jamming_spike_next_week", "jamming_ratio_t0", "jamming_roll4w_mean"),
}


def _model(pos_weight: float):
    try:
        import lightgbm as lgb
        return "lightgbm", lgb.LGBMClassifier(n_estimators=300, learning_rate=0.03, num_leaves=15, min_child_samples=20,
                                              subsample=0.8, subsample_freq=1, colsample_bytree=0.8,
                                              scale_pos_weight=pos_weight, random_state=42, verbose=-1)
    except (ImportError, OSError):   # e.g. macOS without libomp
        from sklearn.ensemble import HistGradientBoostingClassifier
        return "sklearn_hgb", HistGradientBoostingClassifier(learning_rate=0.05, max_iter=250, max_leaf_nodes=15,
                                                             min_samples_leaf=20, l2_regularization=1.0,
                                                             class_weight="balanced", early_stopping=False,
                                                             random_state=42)


def _usable(train: pd.DataFrame, drop: tuple[str, ...] = ()) -> list[str]:
    """Features with at least one value in the training fold (all-NaN columns carry no signal and
    break histogram binning, e.g. `mean_eo_change_score` before any chips exist)."""
    return [f for f in PANEL_FEATURES if f not in drop and train[f].notna().any()]


def _at_k(df: pd.DataFrame, score: str, target: str) -> tuple[float, float]:
    """Mean precision@K over weeks and mean recall@K over weeks that had >= 1 event."""
    rng = np.random.default_rng(0)                    # random tie-break: zero scores must not favour row order
    prec, rec = [], []
    for _, g in df.groupby("week_start_utc"):
        g = g.assign(_s=g[score].fillna(-1e9).to_numpy() + rng.uniform(0, 1e-6, len(g)))
        hits = g.nlargest(K, "_s")[target].sum()
        prec.append(hits / K)
        if g[target].sum() > 0:
            rec.append(hits / g[target].sum())
    return float(np.mean(prec)) if prec else np.nan, float(np.mean(rec)) if rec else np.nan


def _metrics(df: pd.DataFrame, score: str, target: str) -> dict:
    y, s = df[target].astype(int), df[score].fillna(-1e9)
    p_at_k, r_at_k = _at_k(df, score, target)
    both = y.nunique() == 2
    return {"pr_auc": average_precision_score(y, s) if both else np.nan,
            "roc_auc": roc_auc_score(y, s) if both else np.nan,
            "precision_at_20": p_at_k, "recall_at_20": r_at_k, "base_rate": y.mean(),
            "positives": int(y.sum()), "rows": len(df), "weeks": df["week_start_utc"].nunique()}


def evaluate(panel: pd.DataFrame, drop: tuple[str, ...] = ()) -> tuple[pd.DataFrame, dict]:
    """`drop`: feature names to leave out (ablation, e.g. measure what the RFI features add)."""
    rows, models = [], {}
    for name, (target, persist, recent) in TARGETS.items():
        data = panel[panel[target].notna()].copy()
        data[target] = data[target].astype(int)
        train = data[data["split"] == "train"]
        if train[target].nunique() < 2:
            log.warning("forecast %s: no positives in train - skipped", name)
            continue
        feats = _usable(train, drop)
        kind, model = _model(pos_weight=(len(train) - train[target].sum()) / max(train[target].sum(), 1))
        model.fit(train[feats].astype(float), train[target])
        models[name] = kind
        for split in ("val", "test"):
            part = data[data["split"] == split].copy()
            if part.empty:
                continue
            part["_model"] = model.predict_proba(part[feats].astype(float))[:, 1]
            for method, col in ((kind, "_model"), ("persistence", persist), ("recent_mean", recent)):
                rows.append({"target": name, "split": split, "method": method, **_metrics(part, col, target)})
    out = pd.DataFrame(rows)
    num = out.select_dtypes("number").columns
    out[num] = out[num].round(4)
    return out, models


def watchlist(panel: pd.DataFrame) -> pd.DataFrame:
    """Refit on all target-bearing weeks, score the latest panel week, return the top-K cells per target."""
    latest = panel["week_start_utc"].max()
    now = panel[panel["week_start_utc"] == latest].copy()
    lists = []
    for name, (target, persist, _) in TARGETS.items():
        data = panel[panel[target].notna()]
        if data[target].astype(int).nunique() < 2:
            continue
        y, feats = data[target].astype(int), _usable(data)
        kind, model = _model(pos_weight=(len(y) - y.sum()) / max(y.sum(), 1))
        model.fit(data[feats].astype(float), y)
        cand = now
        if name == "jamming_spike":
            # Only cells with GPSJam coverage in the last 4 weeks: a jamming forecast for airspace nobody
            # flies over (Crimea, Azov) cannot be verified next week - those stay in the GNSS zone metrics.
            cand = now[now["jamming_roll4w_mean"].notna()]
        scored = cand.assign(probability=model.predict_proba(cand[feats].astype(float))[:, 1],
                             persistence_rank=cand[persist].rank(ascending=False, method="min"))
        top = scored.nlargest(K, "probability").copy()
        top.insert(0, "rank", range(1, len(top) + 1))
        top.insert(1, "target", name)
        top["model"] = kind
        lists.append(top)
    if not lists:
        return pd.DataFrame()
    wl = pd.concat(lists, ignore_index=True)
    marks = [gazetteer.nearest_landmark(la, lo) for la, lo in zip(wl["centroid_lat"], wl["centroid_lon"])]
    wl["nearest_landmark"], wl["landmark_dist_km"] = [m[0] for m in marks], [m[1] for m in marks]
    wl["features_week_utc"] = latest.strftime("%Y-%m-%d")
    wl["forecast_week_utc"] = (latest + pd.Timedelta(days=7)).strftime("%Y-%m-%d")
    cols = ["rank", "target", "h3_res4", "named_zone", "centroid_lat", "centroid_lon", "nearest_landmark",
            "landmark_dist_km", "probability", "persistence_rank", "incidents_t0", "incidents_roll4w",
            "jamming_ratio_t0", "jamming_roll4w_mean", "gfw_loitering_t0", "week_days_in_window",
            "features_week_utc", "forecast_week_utc", "model"]
    wl["probability"] = wl["probability"].round(4)
    return wl[cols]


def run(panel: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    evaluation, models = evaluate(panel)
    wl = watchlist(panel)
    evaluation.to_csv(C.OUTPUTS_DIR / "forecast_eval.csv", index=False)
    wl.to_csv(C.OUTPUTS_DIR / "next_week_watchlist.csv", index=False)
    log.info("forecast: models %s -> forecast_eval.csv, next_week_watchlist.csv", models)
    return evaluation, wl
