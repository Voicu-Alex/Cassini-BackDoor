"""Copernicus Data Space Ecosystem public OData catalogue (no auth needed for discovery).

Indexes Sentinel-1 IW GRDH and Sentinel-2 L2A (cloudCover < 20 %) acquisitions intersecting each
hotspot centroid over the run window, so scene availability is known before Tier 3 credentials
exist. Duplicate product flavours (S1 `_COG` copies, S2 multi-tile datatakes) are collapsed to one
acquisition per sensing start time. Responses are trimmed (no footprints) before caching.
"""
from __future__ import annotations

import logging

import pandas as pd

from src import config as C
from src.config import RunConfig
from src.net import FetchError, HttpClient, RawCache

log = logging.getLogger(__name__)
SOURCE = "cdse_catalog"
COLLECTIONS = ("S1_GRD", "S2_L2A")


def _filter(collection: str, lat: float, lon: float, cfg: RunConfig) -> str:
    where = (f"OData.CSC.Intersects(area=geography'SRID=4326;POINT({lon:.4f} {lat:.4f})') and "
             f"ContentDate/Start ge {cfg.start:%Y-%m-%dT%H:%M:%S.000Z} and ContentDate/Start lt {cfg.end:%Y-%m-%dT%H:%M:%S.000Z}")
    if collection == "S1_GRD":
        return f"Collection/Name eq 'SENTINEL-1' and contains(Name,'IW_GRDH') and {where}"
    return ("Collection/Name eq 'SENTINEL-2' and Attributes/OData.CSC.StringAttribute/any(a:a/Name eq 'productType' "
            "and a/OData.CSC.StringAttribute/Value eq 'S2MSI2A') and Attributes/OData.CSC.DoubleAttribute/any("
            f"a:a/Name eq 'cloudCover' and a/OData.CSC.DoubleAttribute/Value lt {C.S2_CATALOG_MAX_CLOUD}) and {where}")


def _key(cell: str, collection: str, cfg: RunConfig) -> str:
    return f"{cell}_{collection}_{cfg.start:%Y%m%d}_{cfg.end:%Y%m%d}.json"


def fetch(cfg: RunConfig, points: list[tuple[str, float, float]]) -> dict:
    cache = RawCache(SOURCE)
    client = HttpClient(SOURCE, min_interval=0.5, max_retries=3, backoff_base=4, timeout=90)
    done = failed = 0
    for cell, lat, lon in points:
        for coll in COLLECTIONS:
            key = _key(cell, coll, cfg)
            if cache.has(key):
                continue
            products, url = [], C.CDSE_ODATA_URL
            params: dict | None = {"$filter": _filter(coll, lat, lon, cfg), "$top": 1000,
                                   "$orderby": "ContentDate/Start asc"}
            try:
                while url:
                    resp = client.request("GET", url, params=params)
                    if resp.status_code != 200:
                        raise FetchError(f"HTTP {resp.status_code}: {resp.text[:160]}")
                    page = resp.json()
                    products += [{"Id": p["Id"], "Name": p["Name"], "Start": p["ContentDate"]["Start"],
                                  "Online": p.get("Online")} for p in page.get("value", [])]
                    url, params = page.get("@odata.nextLink"), None
            except FetchError as exc:
                log.warning("CDSE catalogue %s %s failed: %s", cell, coll, exc)
                failed += 1
                continue
            cache.write_json(key, {"cell": cell, "lat": lat, "lon": lon, "collection": coll, "products": products})
            done += 1
    return {"status": "ok" if not failed else "partial", "queries": done, "failed": failed}


def load(cfg: RunConfig, cells: list[str] | None = None) -> pd.DataFrame:
    """One row per unique acquisition: h3_res4, collection, product_name, start_utc."""
    cache, rows = RawCache(SOURCE), []
    for path in cache.keys(f"*_{cfg.start:%Y%m%d}_{cfg.end:%Y%m%d}.json"):
        data = cache.read_json(path.name)
        if cells is not None and data["cell"] not in cells:
            continue
        for p in data["products"]:
            rows.append({"h3_res4": data["cell"], "collection": data["collection"], "product_name": p["Name"],
                         "start_utc": p["Start"], "acq_key": p["Start"][:19]})
    df = pd.DataFrame(rows, columns=["h3_res4", "collection", "product_name", "start_utc", "acq_key"])
    return df.drop_duplicates(["h3_res4", "collection", "acq_key"]).reset_index(drop=True)


def scene_counts(scenes: pd.DataFrame) -> pd.DataFrame:
    if scenes.empty:
        return pd.DataFrame(columns=["h3_res4", "cdse_s1_scenes", "cdse_s2_scenes_cc20"])
    counts = scenes.groupby(["h3_res4", "collection"]).size().unstack(fill_value=0)
    return pd.DataFrame({"h3_res4": counts.index,
                         "cdse_s1_scenes": counts.get("S1_GRD", 0),
                         "cdse_s2_scenes_cc20": counts.get("S2_L2A", 0)}).reset_index(drop=True)
