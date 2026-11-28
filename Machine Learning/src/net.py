"""HTTP client with request spacing + exponential backoff, a raw-response cache and run status."""
from __future__ import annotations

import json
import logging
import random
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

import requests

from src.config import PROCESSED_DIR, RAW_DIR, USER_AGENT

log = logging.getLogger(__name__)


class FetchError(RuntimeError):
    """Raised when a request still fails after all retries."""


class HttpClient:
    """`requests.Session` wrapper enforcing a minimum interval between calls and retrying
    429 / 5xx / network errors with exponential backoff (honours `Retry-After`).

    `throttle_markers` catch APIs (GDELT) that answer a rate-limit as HTTP 200 + plain text.
    `adaptive_max_interval` enables AIMD pacing: every throttle doubles the spacing between calls
    (up to that cap); every success shrinks it by 15 % back towards `min_interval`.
    Non-retryable responses (e.g. 400/401/404) are returned to the caller unchanged.
    """

    RETRY_STATUSES = frozenset({429, 500, 502, 503, 504})

    def __init__(self, name: str, *, min_interval: float = 0.0, max_retries: int = 4,
                 backoff_base: float = 2.0, backoff_cap: float = 180.0, timeout: float = 60.0,
                 headers: dict[str, str] | None = None, throttle_markers: Iterable[str] = (),
                 adaptive_max_interval: float | None = None) -> None:
        self.name = name
        self.base_interval = min_interval
        self.adaptive_max_interval = adaptive_max_interval
        self.min_interval = min_interval
        self.max_retries = max_retries
        self.backoff_base = backoff_base
        self.backoff_cap = backoff_cap
        self.timeout = timeout
        self.throttle_markers = tuple(throttle_markers)
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": USER_AGENT, **(headers or {})})
        self.calls = 0
        self._last = 0.0

    def _throttled(self, resp: requests.Response) -> bool:
        if resp.status_code == 429:
            return True
        if not self.throttle_markers or resp.status_code != 200:
            return False
        head = resp.content[:400].decode("utf-8", "ignore")
        return any(m in head for m in self.throttle_markers)

    @staticmethod
    def _retry_after(resp: requests.Response | None) -> float | None:
        if resp is None:
            return None
        value = resp.headers.get("Retry-After", "")
        return float(value) if value.replace(".", "", 1).isdigit() else None

    def request(self, method: str, url: str, **kwargs: Any) -> requests.Response:
        kwargs.setdefault("timeout", self.timeout)
        problem: str = ""
        for attempt in range(self.max_retries + 1):
            wait = self.min_interval - (time.monotonic() - self._last)
            if wait > 0:
                time.sleep(wait)
            resp: requests.Response | None = None
            try:
                resp = self.session.request(method, url, **kwargs)
            except (requests.ConnectionError, requests.Timeout) as exc:
                problem = f"{type(exc).__name__}: {exc}"[:200]
            finally:
                self._last = time.monotonic()
                self.calls += 1
            if resp is not None:
                if self._throttled(resp):
                    problem = f"HTTP {resp.status_code} rate-limited"
                    if self.adaptive_max_interval:
                        self.min_interval = min(self.adaptive_max_interval, max(2 * self.min_interval, 1.0))
                elif resp.status_code in self.RETRY_STATUSES:
                    problem = f"HTTP {resp.status_code}"
                else:
                    if self.adaptive_max_interval:
                        self.min_interval = max(self.base_interval, 0.85 * self.min_interval)
                    return resp
            if attempt == self.max_retries:
                break
            delay = self._retry_after(resp) or min(self.backoff_cap, self.backoff_base * 2 ** attempt)
            delay += random.uniform(0.0, 1.0)
            log.warning("%s: %s (attempt %d/%d) -> backing off %.0fs", self.name, problem,
                        attempt + 1, self.max_retries + 1, delay)
            time.sleep(delay)
        raise FetchError(f"{self.name}: {problem} after {self.max_retries + 1} attempts ({url})")


class RawCache:
    """Raw API responses under data/raw/<source>/ so normalisation/analytics never re-hit APIs."""

    def __init__(self, source: str) -> None:
        self.dir = RAW_DIR / source
        self.dir.mkdir(parents=True, exist_ok=True)

    def path(self, key: str) -> Path:
        return self.dir / key

    def has(self, key: str) -> bool:
        return self.path(key).exists()

    def write_bytes(self, key: str, data: bytes) -> Path:
        target = self.path(key)
        target.parent.mkdir(parents=True, exist_ok=True)
        tmp = target.with_name(target.name + ".part")
        tmp.write_bytes(data)
        tmp.replace(target)
        return target

    def write_json(self, key: str, obj: Any) -> Path:
        return self.write_bytes(key, json.dumps(obj, ensure_ascii=False).encode("utf-8"))

    def read_bytes(self, key: str) -> bytes:
        return self.path(key).read_bytes()

    def read_json(self, key: str) -> Any:
        return json.loads(self.path(key).read_text(encoding="utf-8"))

    def keys(self, pattern: str = "*") -> list[Path]:
        return sorted(p for p in self.dir.glob(pattern) if p.is_file() and not p.name.endswith(".part"))


class RunStatus:
    """Per-source fetch status persisted to data/processed/run_status.json (read by the report,
    so `--skip-fetch` runs still document what the last fetch achieved)."""

    path = PROCESSED_DIR / "run_status.json"

    def __init__(self) -> None:
        self.data: dict[str, dict[str, Any]] = {}
        if self.path.exists():
            try:
                self.data = json.loads(self.path.read_text(encoding="utf-8"))
            except ValueError:
                self.data = {}

    def set(self, source: str, **info: Any) -> None:
        entry = self.data.setdefault(source, {})
        entry.update(info)
        entry["updated_utc"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self.data, indent=2, default=str), encoding="utf-8")
