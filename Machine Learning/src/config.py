"""Central configuration: paths, geography, endpoints, tunables and credentials.

Every knob a teammate may want to change lives here; modules import from this file
instead of hard-coding values. Credentials are read from `.env` (see `.env.example`).
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")

# ------------------------------------------------------------------ paths
DATA_DIR = ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"
OUTPUTS_DIR = DATA_DIR / "outputs"
ML_DIR = DATA_DIR / "ml"
CHIPS_DIR = ML_DIR / "chips"
REFERENCE_DIR = DATA_DIR / "reference"

# ------------------------------------------------------------------ geography
BBOX = (27.3, 40.8, 42.0, 47.3)          # lon_min, lat_min, lon_max, lat_max
H3_RES = 4
SPLIT_BLOCK_RES = 3                      # H3 parent used as spatial block for leakage-free CV splits
COASTAL_BUFFER_DEG = 0.30                # marine/coastal mask = sea polygon + ~25-33 km strip
OPEN_SEA_MIN_COAST_KM = 5.0              # chip centres farther than this from shore are `open_sea`
COASTAL_CELL_MAX_KM = 30.0               # panel `is_coastal`: centroid within 30 km of the coastline

USER_AGENT = "blacksea-threat-pipeline/1.0 (research; CASSINI Hackathon Challenge 3)"

# ------------------------------------------------------------------ GDELT (Tier 1)
GDELT_DOC_URL = "https://api.gdeltproject.org/api/v2/doc/doc"
GDELT_GEO_URL = "https://api.gdeltproject.org/api/v2/geo/geo"
GDELT_EVENTS_URL = "https://data.gdeltproject.org/events/{day}.export.CSV.zip"   # GDELT daily Events export
GDELT_MIN_INTERVAL_S = 5.5               # hard constraint: >= 5 s between API requests
GDELT_BACKOFF_BASE_S = 10.0              # 429 backoff: 10, 20, 40, 80, 160 s (+ jitter)
GDELT_MAX_RETRIES = 5
GDELT_DOC_MAX_DAYS = 88                  # DOC API serves a rolling ~3-month window
GDELT_DOC_SLICE_DAYS = 7                 # initial slice; recursively halved when the 250 cap is hit
GDELT_DOC_MIN_SLICE_HOURS = 24          # below this a capped slice is accepted as truncated
GDELT_DOC_MAX_RECORDS = 250
GDELT_DOC_REQUEST_BUDGET = int(os.getenv("GDELT_DOC_REQUEST_BUDGET", "150"))   # per run; re-runs resume from cache
GDELT_SOURCE_LANG = os.getenv("GDELT_SOURCE_LANG", "english")
GDELT_EVENT_ROOT_CODES = frozenset({"18", "19", "20"})   # CAMEO assault / fight / mass violence
GDELT_EVENT_MAX_LAG_DAYS = 3             # drop retrospective mentions (SQLDATE far before DATEADDED)

# ------------------------------------------------------------------ GPSJam (Tier 1)
GPSJAM_DAY_URL = "https://gpsjam.org/data/{day}-h3_4.csv"
GPSJAM_MANIFEST_URL = "https://gpsjam.org/data/manifest.csv"
GPSJAM_MIN_AIRCRAFT = 3                  # hex-days with fewer aircraft are `low_coverage`, not evidence
GPSJAM_JAM_THRESHOLD = 0.10              # bad_ratio above which a hex-day counts as jammed
GPSJAM_MIN_ACTIVE_DAYS = 7               # hexes with fewer observed days get no chronic score (NaN)

# ------------------------------------------------------------------ SeaLagom NAVAREA III (Tier 1)
SEALAGOM_MESSAGES_URL = "https://www.sealagom.com/api/v2/messages/"
SEALAGOM_NAVAREA_IDS = ("3",)            # NAVAREA III (numeric id, verified via /api/v2/navarea/)
# Coastal regions verified via /api/v2/coastal/?country=...: Samsun NAVTEX, Istanbul NAVTEX,
# Romania, Russia West, Ukraine, Bulgaria, Turkey Local Warnings.
SEALAGOM_COASTAL_IDS = tuple(os.getenv("SEALAGOM_COASTAL_IDS", "30,31,34,41,122,127,211").split(","))
SEALAGOM_PAGE_SIZE = 50
SEALAGOM_MAX_REQUESTS_PER_RUN = 25       # free tier: 100 calls/day and a lifetime cap -> be frugal

# ------------------------------------------------------------------ NGA MSI ASAM (Tier 1)
NGA_ASAM_URL = "https://msi.nga.mil/api/publications/asam"

# ------------------------------------------------------------------ Copernicus Data Space (Tier 1 catalog / Tier 3)
CDSE_ODATA_URL = "https://catalogue.dataspace.copernicus.eu/odata/v1/Products"
CDSE_TOKEN_URL = "https://identity.dataspace.copernicus.eu/auth/realms/CDSE/protocol/openid-connect/token"
SH_PROCESS_URL = "https://sh.dataspace.copernicus.eu/api/v1/process"
SH_CATALOG_URL = os.getenv("SH_CATALOG_URL", "https://sh.dataspace.copernicus.eu/api/v1/catalog/1.0.0/search")
OPENEO_URL = "openeo.dataspace.copernicus.eu"
CATALOG_TOP_K_HOTSPOTS = 20
S2_CATALOG_MAX_CLOUD = 20.0

# ------------------------------------------------------------------ Tier 3 imagery chips
CHIP_SIZE_PX = 256
CHIP_RES_M = 10.0                        # 256 px x 10 m = 2.56 km AOI, native S1 GRD-HR / S2 10 m grid
S1_EVENT_SEARCH_DAYS = 6                 # nearest S1 pass within +-6 d of the event
BASELINE_OFFSET_DAYS = (30, 60)          # temporal baseline window before the event
S2_FALLBACK_DAYS = 10                    # nearest cloud-free S2 pass within +-10 d
S2_MIN_VALID_RATIO = 0.80
S2_MAX_TRIES = 4
S2_SCENE_MAX_CLOUD = 60.0                # tile-level pre-filter before AOI-level SCL check
SCL_INVALID = (0, 1, 3, 8, 9, 10)        # no-data, saturated, cloud shadow, cloud med/high, cirrus

# ------------------------------------------------------------------ Tier 2 adapters
GFW_EVENTS_URL = "https://gateway.api.globalfishingwatch.org/v3/events"
GFW_DATASETS = {
    "gfw_gap": ("public-global-gaps-events:latest",),
    "gfw_encounter": ("public-global-encounters-events:latest", "public-global-encounter-events:latest"),
    "gfw_loitering": ("public-global-loitering-events:latest",),
}
GFW_PAGE_LIMIT = 200
ACLED_TOKEN_URL = "https://acleddata.com/oauth/token"
ACLED_LOGIN_URL = "https://acleddata.com/user/login?_format=json"
ACLED_READ_URL = "https://acleddata.com/api/acled/read"
ACLED_COUNTRIES = ("Ukraine", "Russia", "Romania", "Bulgaria", "Turkey", "Georgia", "Moldova")
ACLED_PAGE_LIMIT = 5000

# ------------------------------------------------------------------ analysis weights (documented in report)
THREAT_WEIGHTS = {
    "vessel_attack": 1.0, "uav_usv_drone": 1.0, "sea_mine": 1.0, "terrorism_sabotage": 1.0,
    "smuggling_illicit": 0.8, "border_infra_anomaly": 0.8, "dark_vessel_ais": 0.6,
    "gnss_interference": 0.6, "other": 0.25,
}
CONFIDENCE_WEIGHTS = {"high": 1.0, "medium": 0.7, "low": 0.4}
CTI_WEIGHTS = {"incidents": 0.40, "density": 0.20, "gnss": 0.30, "media": 0.10}
HOTSPOT_WEIGHTS = {"incidents": 0.6, "gnss": 0.4}
DEDUPE_WINDOW_H = 48
DEDUPE_SIM_THRESHOLD = 0.35
NAVAREA_DEDUPE_WINDOW_H = 72
NAVAREA_DEDUPE_SIM_THRESHOLD = 0.60


def secret(name: str) -> str | None:
    """Return a stripped credential from the environment, or None when unset/blank."""
    value = os.getenv(name, "").strip()
    return value or None


def tier2_enabled() -> dict[str, bool]:
    return {
        "gfw": secret("GFW_API_TOKEN") is not None,
        "acled": secret("ACLED_EMAIL") is not None and secret("ACLED_PASSWORD") is not None,
    }


def tier3_enabled() -> bool:
    return secret("CDSE_CLIENT_ID") is not None and secret("CDSE_CLIENT_SECRET") is not None


def utc_midnight(d: datetime | None = None) -> datetime:
    d = d or datetime.now(timezone.utc)
    return d.astimezone(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)


@dataclass(frozen=True)
class RunConfig:
    """Parameters of one pipeline run. The window is [start, end) in whole UTC days."""
    days: int = 120
    end: datetime = field(default_factory=utc_midnight)
    skip_fetch: bool = False
    gdelt_events_mode: str = "full"            # off | backfill (days not covered by DOC) | full
    with_catalog: bool = True
    with_imagery: bool = False
    max_pos_chips: int = 40
    neg_ratio: float = 1.0
    seed: int = 42

    @property
    def start(self) -> datetime:
        return self.end - timedelta(days=self.days)

    def days_in_window(self) -> list[datetime]:
        return [self.start + timedelta(days=i) for i in range(self.days)]


def ensure_dirs() -> None:
    for p in (RAW_DIR, PROCESSED_DIR, OUTPUTS_DIR, ML_DIR, CHIPS_DIR, REFERENCE_DIR):
        p.mkdir(parents=True, exist_ok=True)
