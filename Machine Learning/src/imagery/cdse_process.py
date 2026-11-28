"""Tier 3 - CDSE Sentinel Hub Catalog + Process API clients producing ML-ready float32 chips.

Geometry: each chip is a 2560 m x 2560 m box in the local UTM zone (EPSG:326xx), snapped to the
10 m grid and requested at exactly 256 x 256 px -> native 10 m/px for S1 GRD (IW, high-res) and
S2 L2A 10 m bands (B11/B12 are 20 m, nearest-upsampled by Sentinel Hub). No `.SAFE` downloads.

S1 tensor  (3, 256, 256) float32: [VV_dB, VH_dB, VV_minus_VH_dB] from sigma0 (ellipsoid), orthorectified
           with COPERNICUS_30; NaN = no data.
S2 tensor  (7, 256, 256) float32: [B02, B03, B04, B08, B11, B12] surface reflectance + SCL class.
Processing-unit cost (CDSE rule): (256*256/512^2) x (bands/3) x 2 (FLOAT32) -> ~0.5 PU per S1 chip,
~1.3 PU per S2 chip. Raw TIFF responses are cached under data/raw/sentinelhub/ keyed by request hash.
"""
from __future__ import annotations

import io
import json
import logging
import time
from datetime import datetime, timedelta, timezone

import numpy as np
import tifffile
from pyproj import Transformer

from src import config as C
from src.net import FetchError, HttpClient, RawCache
from src.schema import sha256_id

log = logging.getLogger(__name__)

S1_CHANNELS = ("VV_dB", "VH_dB", "VV_minus_VH_dB")
S2_CHANNELS = ("B02", "B03", "B04", "B08", "B11", "B12", "SCL")
COLLECTION = {"s1": "sentinel-1-grd", "s2": "sentinel-2-l2a"}

EVALSCRIPT_S1 = """//VERSION=3
function setup() {
  return { input: [{ bands: ["VV", "VH", "dataMask"] }], output: { bands: 4, sampleType: "FLOAT32" } };
}
function toDb(x) { return 10 * Math.log(Math.max(x, 1e-5)) / Math.LN10; }
function evaluatePixel(s) {
  if (s.dataMask === 0) { return [NaN, NaN, NaN, 0]; }
  const vv = toDb(s.VV), vh = toDb(s.VH);
  return [vv, vh, vv - vh, 1];
}"""

EVALSCRIPT_S2 = """//VERSION=3
function setup() {
  return { input: [{ bands: ["B02", "B03", "B04", "B08", "B11", "B12", "SCL", "dataMask"] }],
           output: { bands: 8, sampleType: "FLOAT32" } };
}
function evaluatePixel(s) {
  return [s.B02, s.B03, s.B04, s.B08, s.B11, s.B12, s.SCL, s.dataMask];
}"""


class CDSEAuth:
    """OAuth2 client-credentials token for Sentinel Hub on CDSE (auto-refreshed)."""

    def __init__(self, client_id: str, client_secret: str) -> None:
        self.client_id, self.client_secret = client_id, client_secret
        self._token, self._expires = "", 0.0
        self._http = HttpClient("cdse_auth", max_retries=3, backoff_base=3, timeout=60)

    def token(self) -> str:
        if time.time() < self._expires - 60:
            return self._token
        resp = self._http.request("POST", C.CDSE_TOKEN_URL, data={
            "grant_type": "client_credentials", "client_id": self.client_id, "client_secret": self.client_secret})
        if resp.status_code != 200:
            raise FetchError(f"CDSE token request failed: HTTP {resp.status_code} {resp.text[:200]}")
        body = resp.json()
        self._token, self._expires = body["access_token"], time.time() + float(body.get("expires_in", 600))
        return self._token


def utm_epsg(lat: float, lon: float) -> int:
    return (32600 if lat >= 0 else 32700) + int((lon + 180) // 6) + 1


def chip_geometry(lat: float, lon: float, size_px: int = C.CHIP_SIZE_PX) -> tuple[int, list[float], list[float]]:
    """(epsg, utm_bbox[minx,miny,maxx,maxy], wgs84_bbox[minlon,minlat,maxlon,maxlat]) for one chip."""
    epsg = utm_epsg(lat, lon)
    fwd = Transformer.from_crs(4326, epsg, always_xy=True)
    inv = Transformer.from_crs(epsg, 4326, always_xy=True)
    x, y = fwd.transform(lon, lat)
    res, half = C.CHIP_RES_M, size_px * C.CHIP_RES_M / 2
    x, y = round(x / res) * res, round(y / res) * res
    bbox = [x - half, y - half, x + half, y + half]
    lons, lats = inv.transform([bbox[0], bbox[2], bbox[0], bbox[2]], [bbox[1], bbox[1], bbox[3], bbox[3]])
    return epsg, bbox, [min(lons), min(lats), max(lons), max(lats)]


def _iso(t: datetime) -> str:
    return t.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


PASS_HALF_WINDOW = timedelta(minutes=5)
PASS_GAP = timedelta(minutes=2)


def group_passes(feats: list[dict]) -> list[datetime]:
    """Collapse STAC features into satellite passes: GRD slices of one pass are ~25 s apart, ascending and
    descending passes ~12 h apart. Returns one representative (median) time per pass, sorted."""
    times = sorted(datetime.fromisoformat(f["datetime"].replace("Z", "+00:00")) for f in feats)
    passes: list[list[datetime]] = []
    for t in times:
        if passes and t - passes[-1][-1] <= PASS_GAP:
            passes[-1].append(t)
        else:
            passes.append([t])
    return [p[len(p) // 2] for p in passes]


class SentinelHub:
    def __init__(self, auth: CDSEAuth) -> None:
        self.auth = auth
        self.http = HttpClient("sentinelhub", min_interval=0.3, max_retries=4, backoff_base=3, timeout=180)
        self.cache = RawCache("sentinelhub")
        self.process_calls = 0

    def _post(self, url: str, body: dict, accept: str):
        return self.http.request("POST", url, json=body, headers={
            "Authorization": f"Bearer {self.auth.token()}", "Accept": accept})

    def search(self, sensor: str, wgs84_bbox: list[float], t0: datetime, t1: datetime,
               max_cloud: float | None = None) -> list[dict]:
        """Acquisitions (datetime, id, cloud) intersecting the chip, via the Catalog (STAC) API."""
        body: dict = {"collections": [COLLECTION[sensor]], "bbox": [round(v, 6) for v in wgs84_bbox],
                      "datetime": f"{_iso(t0)}/{_iso(t1)}", "limit": 100,
                      "fields": {"include": ["id", "properties.datetime", "properties.eo:cloud_cover"]}}
        if max_cloud is not None:
            body.update({"filter": f"eo:cloud_cover < {max_cloud}", "filter-lang": "cql2-text"})
        key = f"catalog/{sha256_id(json.dumps(body, sort_keys=True))[:32]}.json"
        if self.cache.has(key):
            return self.cache.read_json(key)
        feats: list[dict] = []
        while True:
            resp = self._post(C.SH_CATALOG_URL, body, "application/geo+json")   # STAC search: 406 on application/json
            if resp.status_code != 200:
                log.warning("SH catalog %s: HTTP %s %s", sensor, resp.status_code, resp.text[:200])
                return []
            data = resp.json()
            feats += [{"id": f["id"], "datetime": f["properties"]["datetime"],
                       "cloud": f["properties"].get("eo:cloud_cover")} for f in data.get("features", [])]
            nxt = (data.get("context") or {}).get("next")
            if nxt is None:
                break
            body["next"] = nxt
        self.cache.write_json(key, feats)
        return feats

    def land_mask(self, lat: float, lon: float, size_px: int, ref: datetime, lookback_days: int = 120,
                  max_scenes: int = 3) -> np.ndarray:
        """Boolean land mask (True = land) at 10 m from Sentinel-2 L2A SCL (20 m): water = class 6,
        land = vegetation / bare-built-up / dark area / unclassified / snow. Cloudy pixels of the least-cloudy
        scene are filled from up to `max_scenes` other scenes; still-unknown pixels count as water."""
        epsg, bbox, wbox = chip_geometry(lat, lon, size_px)
        scenes = sorted(self.search("s2", wbox, ref - timedelta(days=lookback_days), ref, max_cloud=30.0),
                        key=lambda f: f["cloud"] if f["cloud"] is not None else 100)
        land = np.zeros((size_px, size_px), bool)
        known = np.zeros((size_px, size_px), bool)
        script = ("//VERSION=3\nfunction setup(){return {input:['SCL','dataMask'], output:{bands:1, sampleType:'UINT8'}};}"
                  "\nfunction evaluatePixel(s){return [s.dataMask === 1 ? s.SCL : 0];}")
        seen: set[str] = set()
        for f in scenes:
            day = f["datetime"][:10]
            if day in seen:
                continue
            seen.add(day)
            t0 = datetime.fromisoformat(day).replace(tzinfo=timezone.utc)
            body = {"input": {"bounds": {"bbox": bbox, "properties": {"crs": f"http://www.opengis.net/def/crs/EPSG/0/{epsg}"}},
                              "data": [{"type": COLLECTION["s2"], "dataFilter": {"timeRange": {"from": _iso(t0),
                                        "to": _iso(t0 + timedelta(days=1))}, "mosaickingOrder": "leastCC"}}]},
                    "output": {"width": size_px, "height": size_px,
                               "responses": [{"identifier": "default", "format": {"type": "image/tiff"}}]},
                    "evalscript": script}
            key = f"landmask/{sha256_id(json.dumps(body, sort_keys=True))[:32]}.tif"
            if self.cache.has(key):
                blob = self.cache.read_bytes(key)
            else:
                resp = self._post(C.SH_PROCESS_URL, body, "image/tiff")
                self.process_calls += 1
                if resp.status_code != 200:
                    continue
                blob = resp.content
                self.cache.write_bytes(key, blob)
            scl = np.asarray(tifffile.imread(io.BytesIO(blob))).astype(int)
            fill = ~known & np.isin(scl, (2, 4, 5, 6, 7, 11))
            land[fill] = np.isin(scl[fill], (2, 4, 5, 7, 11))
            known |= fill
            if known.mean() > 0.98 or len(seen) >= max_scenes:
                break
        return land

    def process(self, sensor: str, lat: float, lon: float, when: datetime,
                size_px: int = C.CHIP_SIZE_PX) -> np.ndarray | None:
        """One acquisition -> float32 array (bands, size, size) incl. the trailing mask band.

        `when` with a time of day (a STAC acquisition time) selects exactly that pass: [when - 5 min, when + 5 min],
        which also mosaics the adjacent along-track slices of the same pass. A bare date (00:00) keeps the whole-day
        window. (A whole-day window with mostRecent silently returned the *evening* pass for a morning acquisition,
        double-counting vessels and shifting AIS checks by ~12 h.)"""
        epsg, bbox, _ = chip_geometry(lat, lon, size_px)
        when = when.astimezone(timezone.utc)
        if (when.hour, when.minute, when.second, when.microsecond) == (0, 0, 0, 0):
            t_from, t_to = when, when + timedelta(days=1)
        else:
            t_from, t_to = when - PASS_HALF_WINDOW, when + PASS_HALF_WINDOW
        data_filter: dict = {"timeRange": {"from": _iso(t_from), "to": _iso(t_to)}}
        if sensor == "s1":
            data_filter.update(acquisitionMode="IW", polarization="DV", resolution="HIGH", mosaickingOrder="mostRecent")
            source = {"type": COLLECTION["s1"], "dataFilter": data_filter,
                      "processing": {"backCoeff": "SIGMA0_ELLIPSOID", "orthorectify": True, "demInstance": "COPERNICUS_30"}}
            script, n_bands = EVALSCRIPT_S1, 4
        else:
            data_filter.update(mosaickingOrder="leastCC")
            source = {"type": COLLECTION["s2"], "dataFilter": data_filter}
            script, n_bands = EVALSCRIPT_S2, 8
        body = {"input": {"bounds": {"bbox": bbox, "properties": {"crs": f"http://www.opengis.net/def/crs/EPSG/0/{epsg}"}},
                          "data": [source]},
                "output": {"width": size_px, "height": size_px,
                           "responses": [{"identifier": "default", "format": {"type": "image/tiff"}}]},
                "evalscript": script}
        key = f"process/{sensor}/{sha256_id(json.dumps(body, sort_keys=True))[:32]}.tif"
        if self.cache.has(key):
            blob = self.cache.read_bytes(key)
        else:
            resp = self._post(C.SH_PROCESS_URL, body, "image/tiff")
            self.process_calls += 1
            if resp.status_code != 200:
                log.warning("SH process %s %.3f,%.3f %s: HTTP %s %s", sensor, lat, lon, _iso(when),
                            resp.status_code, resp.text[:200])
                return None
            blob = resp.content
            self.cache.write_bytes(key, blob)
        arr = np.asarray(tifffile.imread(io.BytesIO(blob)), dtype=np.float32)
        if arr.ndim == 3 and arr.shape[-1] == n_bands:
            arr = np.moveaxis(arr, -1, 0)
        return arr if arr.shape == (n_bands, size_px, size_px) else None
