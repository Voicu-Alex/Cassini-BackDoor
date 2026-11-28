"""Event-level deduplication against news-amplification bias.

GDELT records (DOC articles, GEO points, Events rows) are clustered when they share
`named_zone` + `threat_category`, fall within DEDUPE_WINDOW_H (48 h) of the cluster's first record
and their titles are similar: sim = 0.5 * Jaccard + 0.5 * overlap-coefficient on stemmed content
tokens, threshold DEDUPE_SIM_THRESHOLD (0.35). NAVAREA/NAVTEX warnings re-broadcast by several
stations are collapsed the same way on their text (72 h, 0.60). Each cluster becomes one canonical
incident; `mention_count` = sum of member mentions, so both *unique incidents* and *media volume*
survive. Other sources (GPSJam hex-days, GFW, ACLED, ASAM) are already event-level and pass through.

Cross-source: a verified ACLED event and a GDELT incident with the same zone + category, within 48 h and 30 km,
are the same event - the GDELT one is dropped and its mention_count added to the ACLED record (ACLED is canonical).
"""
from __future__ import annotations

import re
from collections import Counter
from datetime import timedelta
from urllib.parse import urlparse

import pandas as pd

from src import config as C
from src import geo
from src.gazetteer import normalize_text
from src.schema import GDELT_FAMILY, sha256_id

_STOP = frozenset("""a about after against all also amid an and are as at be been before being between both but by
can could did do does during for from had has have he her his how in into is it its last more new news no not of
off on one or other over said says she so some than that the their them then there these they this to under up us
was we were what when where which while who will with would you your report reports update live video photos""".split())
_PRECISION_RANK = {"exact": 0, "h3_cell": 1, "port_level": 2, "zone_centroid": 3}


def tokens(text: str) -> frozenset[str]:
    words = re.findall(r"[a-z][a-z0-9]{2,}", normalize_text(text))
    return frozenset(w[:-1] if w.endswith("s") and len(w) > 4 else w for w in words if w not in _STOP)


def similarity(a: frozenset[str], b: frozenset[str]) -> float:
    if not a or not b:
        return 0.0
    inter = len(a & b)
    return 0.5 * inter / len(a | b) + 0.5 * inter / min(len(a), len(b))


def _cluster_members(group: pd.DataFrame, text_col: str, window: timedelta, threshold: float) -> list[list[int]]:
    open_, closed = [], []
    for idx, ts, text in zip(group.index, group["timestamp_utc"], group[text_col]):
        still_open = []
        for cl in open_:
            (still_open if ts - cl["start"] <= window else closed).append(cl)
        open_ = still_open
        tok = tokens(text)
        best, best_sim = None, 0.0
        for cl in open_:
            sim = max(similarity(tok, t) for t in cl["tokens"][-25:])
            if sim > best_sim:
                best, best_sim = cl, sim
        if best is not None and best_sim >= threshold:
            best["members"].append(idx)
            best["tokens"].append(tok)
        else:
            open_.append({"start": ts, "members": [idx], "tokens": [tok]})
    return [c["members"] for c in closed + open_]


def _canonical(members: pd.DataFrame) -> dict:
    first = members.iloc[0]
    best_geo = members.assign(_r=members["geo_precision"].map(_PRECISION_RANK).fillna(9)).sort_values(
        ["_r", "timestamp_utc"]).iloc[0]
    domains = {urlparse(u).netloc for u in members["source_url"].dropna()}
    mentions = int(members["mention_count"].sum())
    row = first.to_dict()
    row.update({k: best_geo[k] for k in ("lat", "lon", "geo_precision", "h3_res4", "named_zone")})
    row["incident_id"] = sha256_id("cluster", first["incident_id"])
    row["mention_count"] = mentions
    if first["source"] in GDELT_FAMILY:
        row["confidence"] = "medium" if (mentions >= 5 and len(domains) >= 3) or "medium" in set(members["confidence"]) else "low"
    meta = dict(first["raw_metadata"])
    meta.update({"cluster_size": len(members), "n_domains": len(domains),
                 "first_seen": members["timestamp_utc"].min().strftime("%Y-%m-%dT%H:%M:%SZ"),
                 "last_seen": members["timestamp_utc"].max().strftime("%Y-%m-%dT%H:%M:%SZ"),
                 "member_sources": sorted(set(members["source"])),
                 "member_ids": list(members["incident_id"].iloc[:25]),
                 "member_urls": list(members["source_url"].dropna().iloc[:10])})
    row["raw_metadata"] = meta
    return row


def merge_cross_source(corpus: pd.DataFrame, primary: str = "acled", window_h: int = 48,
                       max_km: float = 30.0) -> tuple[pd.DataFrame, int]:
    """Fold GDELT incidents into the matching verified `primary` event. Returns (corpus, n_merged)."""
    prim = corpus.index[corpus["source"] == primary]
    if not len(prim):
        return corpus, 0
    corpus = corpus.copy()
    sec = corpus[corpus["source"].isin(GDELT_FAMILY) & corpus["named_zone"].notna()]
    window, drop = timedelta(hours=window_h), set()
    for i in prim:
        r = corpus.loc[i]
        cand = sec[(sec["named_zone"] == r["named_zone"]) & (sec["threat_category"] == r["threat_category"])
                   & ((sec["timestamp_utc"] - r["timestamp_utc"]).abs() <= window) & ~sec.index.isin(drop)]
        if pd.notna(r["lat"]) and len(cand):
            near = [geo.haversine_km(r["lat"], r["lon"], la, lo) <= max_km if pd.notna(la) else False
                    for la, lo in zip(cand["lat"], cand["lon"])]
            cand = cand[near]
        if cand.empty:
            continue
        drop |= set(cand.index)
        corpus.at[i, "mention_count"] = int(r["mention_count"] + cand["mention_count"].sum())
        meta = dict(r["raw_metadata"])
        meta["merged_gdelt_ids"] = list(cand["incident_id"].iloc[:25])
        corpus.at[i, "raw_metadata"] = meta
    return corpus.drop(index=list(drop)), len(drop)


def dedupe(df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    if df.empty:
        return df.copy(), {}
    df = df.sort_values("timestamp_utc").reset_index(drop=True)
    df["_text"] = (df["title"].fillna("") + " " + df["summary"].fillna("").str[:400]).str.strip()
    df["_zone"] = df["named_zone"].fillna("__unmapped__")
    rules = (
        (df["source"].isin(GDELT_FAMILY), timedelta(hours=C.DEDUPE_WINDOW_H), C.DEDUPE_SIM_THRESHOLD),
        (df["source"].eq("navarea_iii"), timedelta(hours=C.NAVAREA_DEDUPE_WINDOW_H), C.NAVAREA_DEDUPE_SIM_THRESHOLD),
    )
    out, stats, handled = [], {}, pd.Series(False, index=df.index)
    for mask, window, threshold in rules:
        subset = df[mask]
        handled |= mask
        for _, group in subset.groupby(["_zone", "threat_category"], sort=False):
            for members in _cluster_members(group, "_text", window, threshold):
                out.append(_canonical(df.loc[members]))
    passthrough = df[~handled].drop(columns=["_text", "_zone"]).to_dict("records")
    corpus = pd.DataFrame(out + passthrough).drop(columns=["_text", "_zone"], errors="ignore")
    corpus = corpus[df.drop(columns=["_text", "_zone"]).columns]
    corpus, n_cross = merge_cross_source(corpus)
    corpus = corpus.sort_values(["timestamp_utc", "incident_id"]).reset_index(drop=True)
    for src, n_in in df["source"].value_counts().items():
        n_out = int((corpus["source"] == src).sum())
        stats[src] = {"records_in": int(n_in), "incidents_out": n_out,
                      "amplification_ratio": round(n_in / n_out, 2) if n_out else None}
    stats["cross_source"] = {"gdelt_merged_into_acled": n_cross}
    return corpus, stats
