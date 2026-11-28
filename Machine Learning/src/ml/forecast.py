"""Next-week "where to look" forecaster on the H3 weekly panel.

Targets (one gradient-boosted classifier each - LightGBM when importable, else scikit-learn
HistGradientBoosting, same histogram-GBDT family; fixed hyper-parameters, no tuning on val/test):
  incident       any incident in the cell next week
  drone          a drone incident next week
  jammed         >= 10 % of aircraft GNSS-degraded next week (level, chronic cells included)
  jamming_spike  a sudden rise: >= 10 % and >= 5 points above the cell's last-4-weeks mean

Every target is compared with simple rules that need no model, on the chronologically last weeks:
  persistence   same as this week               (incidents_t0, drone_incidents_t0, jamming_ratio_t0)
  recent_mean   4-week level                    (incidents_roll4w, jamming_roll4w_mean)
  history       how often this cell had the event before (expanding mean of its own past targets)
  rebound       spikes only: cell currently below its long-run jamming level (long-run mean - this week)
For `jamming_spike`, persistence / recent_mean are NOT fair baselines: chronically jammed cells cannot spike by
construction, so ranking by current level puts the least eligible cells first (ROC-AUC < 0.5). `history` and
`rebound` are the honest comparisons for it.

Metrics: precision@K (share of the K flagged cells that had the event; K = 5, 10, 20 of 368 cells),
recall@20, PR-AUC, ROC-AUC. The watchlist uses, per target, whichever method was best on the validation weeks
(model or rule). Model scores are *rankings*: class weighting makes raw scores large (0.9+) even
when few flagged cells have the event, so the watchlist reports `risk_score` (for ordering only) and
`expected_hit_rate` = the observed hit rate of that rank band (1-5, 6-10, 11-20) on the test weeks.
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
BANDS = ((1, 5), (6, 10), (11, 20))
TARGETS = {  # name -> (target column, {baseline name: score column})
    "incident": ("target_any_incident_next_week",
                 {"persistence": "incidents_t0", "recent_mean": "incidents_roll4w", "history": "_hist"}),
    "drone": ("target_drone_next_week",
              {"persistence": "drone_incidents_t0", "recent_mean": "incidents_roll4w", "history": "_hist"}),
    "jammed": ("target_jammed_next_week",
               {"persistence": "jamming_ratio_t0", "recent_mean": "jamming_roll4w_mean", "history": "_hist"}),
    "jamming_spike": ("target_jamming_spike_next_week",
                      {"persistence": "jamming_ratio_t0", "recent_mean": "jamming_roll4w_mean", "history": "_hist",
                       "rebound": "_rebound"}),
}
COVERAGE_ONLY = {"jammed", "jamming_spike"}   # rank only cells with GPSJam coverage in the last 4 weeks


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
    """Features with at least one value in the training fold (all-NaN columns break histogram binning)."""
    return [f for f in PANEL_FEATURES if f not in drop and train[f].notna().any()]


def _with_baselines(panel: pd.DataFrame, target: str) -> pd.DataFrame:
    """Add leakage-free rule scores. Row t's target is the outcome of week t+1, so the outcome of week t is the
    target of row t-1: the cell's history at t is the mean of its targets up to row t-1."""
    p = panel.sort_values(["h3_res4", "week_start_utc"]).copy()
    g = p.groupby("h3_res4", sort=False)
    p["_hist"] = g[target].transform(lambda s: s.astype(float).shift(1).expanding().mean())
    long_run = g["jamming_ratio_t0"].transform(lambda s: s.expanding().mean())
    p["_rebound"] = long_run - p["jamming_ratio_t0"].fillna(0)
    return p


def _rank_hits(df: pd.DataFrame, score: str, target: str) -> dict:
    """Per week: rank cells by score (random tie-break), then average over weeks the hit rate of rank bands."""
    rng = np.random.default_rng(0)
    out: dict[str, list[float]] = {f"hit_rate_rank_{a}_{b}": [] for a, b in BANDS}
    out.update(precision_at_5=[], precision_at_10=[], precision_at_20=[], recall_at_20=[])
    for _, w in df.groupby("week_start_utc"):
        w = w.assign(_s=w[score].fillna(-1e9).to_numpy() + rng.uniform(0, 1e-6, len(w))).sort_values("_s", ascending=False)
        y = w[target].to_numpy()
        for a, b in BANDS:
            out[f"hit_rate_rank_{a}_{b}"].append(y[a - 1:b].mean())
        for k in (5, 10, 20):
            out[f"precision_at_{k}"].append(y[:k].mean())
        if y.sum() > 0:
            out["recall_at_20"].append(y[:K].sum() / y.sum())
    return {k: float(np.mean(v)) if v else np.nan for k, v in out.items()}


def _metrics(df: pd.DataFrame, score: str, target: str) -> dict:
    y, s = df[target].astype(int), df[score].fillna(-1e9)
    both = y.nunique() == 2
    return {**_rank_hits(df, score, target),
            "pr_auc": average_precision_score(y, s) if both else np.nan,
            "roc_auc": roc_auc_score(y, s) if both else np.nan,
            "base_rate": y.mean(), "positives": int(y.sum()), "rows": len(df), "weeks": df["week_start_utc"].nunique()}


def _candidates(df: pd.DataFrame, name: str) -> pd.DataFrame:
    return df[df["jamming_roll4w_mean"].notna()] if name in COVERAGE_ONLY else df


def evaluate(panel: pd.DataFrame, drop: tuple[str, ...] = ()) -> tuple[pd.DataFrame, dict]:
    """`drop`: feature names to leave out (ablation, e.g. measure what the RFI features add)."""
    rows, models = [], {}
    for name, (target, baselines) in TARGETS.items():
        data = _with_baselines(panel[panel[target].notna()].copy(), target)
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
            part = _candidates(data[data["split"] == split], name).copy()
            if part.empty:
                continue
            part["_model"] = model.predict_proba(part[feats].astype(float))[:, 1]
            for method, col in ((kind, "_model"), *baselines.items()):
                rows.append({"target": name, "split": split, "method": method, **_metrics(part, col, target)})
    out = pd.DataFrame(rows)
    num = out.select_dtypes("number").columns
    out[num] = out[num].round(4)
    return out, models


def _best_method(evaluation: pd.DataFrame | None, name: str, kind: str) -> str:
    """Method with the best precision@20 on the *validation* weeks (ties -> the model). Chosen on val, reported
    on test, so the watchlist does not cherry-pick on the weeks used to quote its accuracy."""
    if evaluation is None or evaluation.empty:
        return kind
    val = evaluation[(evaluation["target"] == name) & (evaluation["split"] == "val")]
    if val.empty:
        return kind
    val = val.assign(_is_model=(val["method"] == kind).astype(int))
    return str(val.sort_values(["precision_at_20", "pr_auc", "_is_model"], ascending=False)["method"].iloc[0])


def watchlist(panel: pd.DataFrame, evaluation: pd.DataFrame | None = None) -> pd.DataFrame:
    """Top-K cells per target for the 7 days after the window, from the latest complete 7-day block. Each target
    uses the method that was best on the validation weeks: the refit model, or a simple rule (e.g. the cell's own
    incident history) when the rule ranks better - an honest choice, not always the ML model."""
    latest = panel["week_start_utc"].max()
    lists = []
    for name, (target, baselines) in TARGETS.items():
        data = panel[panel[target].notna()]
        if data[target].astype(int).nunique() < 2:
            continue
        kind = _model(1.0)[0]
        method = _best_method(evaluation, name, kind)
        full = _with_baselines(panel, target)
        now = _candidates(full[full["week_start_utc"] == latest], name).copy()
        if method == kind:
            y, feats = data[target].astype(int), _usable(data)
            _, model = _model(pos_weight=(len(y) - y.sum()) / max(y.sum(), 1))
            model.fit(data[feats].astype(float), y)
            now["risk_score"] = model.predict_proba(now[feats].astype(float))[:, 1]
        else:
            now["risk_score"] = now[baselines[method]].astype(float)
        now["persistence_rank"] = now[baselines["persistence"]].rank(ascending=False, method="min")
        rng = np.random.default_rng(0)
        now["_s"] = now["risk_score"].fillna(-1e9) + rng.uniform(0, 1e-9, len(now))
        top = now.nlargest(K, "_s").copy()
        top.insert(0, "rank", range(1, len(top) + 1))
        top.insert(1, "target", name)
        top["expected_hit_rate"] = np.nan
        if evaluation is not None and not evaluation.empty:
            ev = evaluation[(evaluation["target"] == name) & (evaluation["split"] == "test") & (evaluation["method"] == method)]
            if len(ev):
                for a, b in BANDS:
                    top.loc[top["rank"].between(a, b), "expected_hit_rate"] = ev[f"hit_rate_rank_{a}_{b}"].iloc[0]
        top["method"] = method
        lists.append(top)
    if not lists:
        return pd.DataFrame()
    wl = pd.concat(lists, ignore_index=True)
    marks = [gazetteer.nearest_landmark(la, lo) for la, lo in zip(wl["centroid_lat"], wl["centroid_lon"])]
    wl["nearest_landmark"], wl["landmark_dist_km"] = [m[0] for m in marks], [m[1] for m in marks]
    wl["features_week_utc"] = f"{latest:%Y-%m-%d} to {latest + pd.Timedelta(days=6):%Y-%m-%d}"
    wl["forecast_week_utc"] = f"{latest + pd.Timedelta(days=7):%Y-%m-%d} to {latest + pd.Timedelta(days=13):%Y-%m-%d}"
    wl["risk_score"] = wl["risk_score"].round(4)
    wl["expected_hit_rate"] = wl["expected_hit_rate"].round(3)
    cols = ["rank", "target", "method", "h3_res4", "named_zone", "centroid_lat", "centroid_lon", "nearest_landmark",
            "landmark_dist_km", "risk_score", "expected_hit_rate", "persistence_rank", "incidents_t0",
            "incidents_roll4w", "jamming_ratio_t0", "jamming_roll4w_mean", "gfw_loitering_t0", "week_days_in_window",
            "features_week_utc", "forecast_week_utc"]
    return wl[cols]


def run(panel: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    evaluation, models = evaluate(panel)
    wl = watchlist(panel, evaluation)
    evaluation.to_csv(C.OUTPUTS_DIR / "forecast_eval.csv", index=False)
    wl.to_csv(C.OUTPUTS_DIR / "next_week_watchlist.csv", index=False)
    log.info("forecast: models %s -> forecast_eval.csv, next_week_watchlist.csv", models)
    return evaluation, wl
