"""openEO (openeo.dataspace.copernicus.eu) helper for *server-side* temporal-median baselines.

Builds a cloud-side median composite (S1 sigma0 in dB, or SCL-masked S2 L2A) for one 2.56 km chip
and downloads only the small GeoTIFF - no raw `.SAFE` archives. Requires `pip install openeo`.
Auth: CDSE client credentials (CDSE_CLIENT_ID / CDSE_CLIENT_SECRET, provider `CDSE`), falling back
to the interactive device-code flow.

    python -m src.imagery.openeo_helper --sensor s1 --lat 46.49 --lon 30.74 \
        --start 2026-08-01 --end 2026-09-30 --out data/ml/baselines/odesa_s1_median.tif
"""
from __future__ import annotations

import argparse
import logging
from pathlib import Path

from src import config as C
from src.imagery.cdse_process import chip_geometry

log = logging.getLogger(__name__)


def connect():
    import openeo  # optional dependency (requirements-ml.txt)

    conn = openeo.connect(C.OPENEO_URL)
    cid, secret = C.secret("CDSE_CLIENT_ID"), C.secret("CDSE_CLIENT_SECRET")
    if cid and secret:
        try:
            return conn.authenticate_oidc_client_credentials(client_id=cid, client_secret=secret, provider_id="CDSE")
        except Exception as exc:  # noqa: BLE001 - client may not be openEO-enabled
            log.warning("openEO client-credentials auth failed (%s); falling back to device flow", exc)
    return conn.authenticate_oidc(provider_id="CDSE")


def temporal_median(sensor: str, lat: float, lon: float, start: str, end: str, out: Path) -> Path:
    conn = connect()
    epsg, bbox, _ = chip_geometry(lat, lon)
    extent = {"west": bbox[0], "south": bbox[1], "east": bbox[2], "north": bbox[3], "crs": epsg}
    if sensor == "s1":
        cube = conn.load_collection("SENTINEL1_GRD", spatial_extent=extent, temporal_extent=[start, end],
                                    bands=["VV", "VH"])
        cube = cube.sar_backscatter(coefficient="sigma0-ellipsoid")
        cube = cube.reduce_dimension(dimension="t", reducer="median")
        cube = cube.apply(lambda x: 10 * x.log(base=10))
    else:
        cube = conn.load_collection("SENTINEL2_L2A", spatial_extent=extent, temporal_extent=[start, end],
                                    bands=["B02", "B03", "B04", "B08", "B11", "B12", "SCL"])
        scl = cube.band("SCL")
        cloudy = (scl == 3) | (scl == 8) | (scl == 9) | (scl == 10)
        cube = cube.filter_bands(["B02", "B03", "B04", "B08", "B11", "B12"]).mask(cloudy)
        cube = cube.reduce_dimension(dimension="t", reducer="median")
    cube = cube.resample_spatial(resolution=C.CHIP_RES_M, projection=epsg)
    out.parent.mkdir(parents=True, exist_ok=True)
    cube.download(str(out), format="GTiff")
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sensor", choices=("s1", "s2"), default="s1")
    ap.add_argument("--lat", type=float, required=True)
    ap.add_argument("--lon", type=float, required=True)
    ap.add_argument("--start", required=True)
    ap.add_argument("--end", required=True)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO)
    print(temporal_median(args.sensor, args.lat, args.lon, args.start, args.end, args.out))


if __name__ == "__main__":
    main()
