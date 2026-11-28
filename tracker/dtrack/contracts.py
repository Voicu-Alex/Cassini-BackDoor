"""The messages Module D reads and writes, as defined in docs/CONTRACTS.md.

Reads:   `detection` (hop 4, from the acoustic ML)
Writes:  `track` (hop 6, to fusion and the dashboard) and the velocity feedback (hop 5)

Nothing here decides an interface. If a field changes, docs/CONTRACTS.md changes first
and this file follows. tests/test_contracts.py parses the examples in that document,
so the two cannot drift apart silently.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone

DRONE_CLASSES = ("drone_fixed_wing", "drone_multirotor")
OTHER_CLASSES = ("aircraft_helicopter", "vehicle_road", "background_wind")
ALL_CLASSES = DRONE_CLASSES + OTHER_CLASSES
PAYLOAD_STATUSES = ("armed_or_loaded", "unloaded_or_decoy", "unknown")
GNSS_HEALTH = ("ok", "degraded", "suspected_jamming", "suspected_spoofing")
TIME_SOURCES = ("gnss_pps", "ntp", "free_running")
PREDICTION_HORIZONS_S = (60, 300, 600)


class ContractError(ValueError):
    """A message does not follow docs/CONTRACTS.md."""


def parse_time(text: str) -> float:
    """ISO-8601 UTC -> POSIX seconds."""
    stamp = datetime.fromisoformat(text.replace("Z", "+00:00"))
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=timezone.utc)
    return stamp.timestamp()


def format_time(t: float, timespec: str = "microseconds") -> str:
    """POSIX seconds -> ISO-8601 UTC ending in Z."""
    stamp = datetime.fromtimestamp(t, tz=timezone.utc)
    return stamp.isoformat(timespec=timespec).replace("+00:00", "Z")


def _need(obj: dict, key: str, where: str):
    if not isinstance(obj, dict) or key not in obj:
        raise ContractError(f"detection: missing {where}{key}")
    return obj[key]


def _number_or_none(value):
    return None if value is None else float(value)


@dataclass(frozen=True, eq=False)
class Detection:
    """One classified frame from one node (hop 4)."""

    node_id: str
    t: float                      # when the sound reached the node, POSIX seconds UTC
    lat: float
    lon: float
    alt_m: float
    bearing_deg: float | None     # direction of arrival; None from a node without a microphone array
    bearing_sigma_deg: float | None
    elevation_deg: float | None
    cls: str
    class_conf: float
    health: str = "ok"
    time_source: str = "gnss_pps"
    hpe_m: float = 0.0
    tdoa_ref: str | None = None
    payload_status: str = "unknown"
    payload_conf: float = 0.0
    c_sound_mps: float | None = None
    gnss: dict = field(default_factory=dict)
    extra: dict = field(default_factory=dict)

    @property
    def has_direction(self) -> bool:
        """False for a node that only says "I hear a drone" (Module C: `has_doa` false)."""
        return self.bearing_deg is not None and self.elevation_deg is not None and self.bearing_sigma_deg is not None

    @classmethod
    def from_dict(cls, msg: dict) -> "Detection":
        if msg.get("msg_type", "detection") != "detection":
            raise ContractError(f"not a detection: msg_type={msg.get('msg_type')!r}")
        pos = _need(msg, "node_pos", "")
        gnss = msg.get("gnss_status") or {}
        extra = msg.get("extra") or {}
        payload = extra.get("payload_assessment") or {}
        label = _need(msg, "class", "")
        if label not in ALL_CLASSES:
            raise ContractError(f"detection: unknown class {label!r}")
        health = gnss.get("health", "ok")
        if health not in GNSS_HEALTH:
            raise ContractError(f"detection: unknown gnss_status.health {health!r}")
        status = payload.get("status", "unknown")
        if status not in PAYLOAD_STATUSES:
            raise ContractError(f"detection: unknown payload status {status!r}")
        return cls(
            node_id=str(_need(msg, "node_id", "")),
            t=parse_time(_need(msg, "t_utc", "")),
            lat=float(_need(pos, "lat", "node_pos.")),
            lon=float(_need(pos, "lon", "node_pos.")),
            alt_m=float(pos.get("alt_m", 0.0)),
            hpe_m=float(pos.get("hpe_m", 0.0)),
            bearing_deg=_number_or_none(_need(msg, "bearing_deg", "")),
            bearing_sigma_deg=_number_or_none(_need(msg, "bearing_sigma_deg", "")),
            elevation_deg=_number_or_none(_need(msg, "elevation_deg", "")),
            cls=label,
            class_conf=float(_need(msg, "class_conf", "")),
            health=health,
            time_source=msg.get("time_source", "gnss_pps"),
            tdoa_ref=msg.get("tdoa_ref"),
            payload_status=status,
            payload_conf=float(payload.get("confidence", 0.0)),
            c_sound_mps=(float(extra["c_sound_mps"]) if "c_sound_mps" in extra else None),
            gnss=dict(gnss),
            extra=dict(extra),
        )

    def to_dict(self) -> dict:
        gnss = {"fix": "3d", "sbas_egnos": True, "galileo_sats": 8, "osnma": "authenticated"}
        gnss.update(self.gnss)
        gnss["health"] = self.health
        extra = dict(self.extra)
        if self.c_sound_mps is not None:
            extra.setdefault("c_sound_mps", round(self.c_sound_mps, 1))
        if self.payload_status != "unknown" or "payload_assessment" in extra:
            payload = dict(extra.get("payload_assessment") or {})
            payload["status"] = self.payload_status
            payload["confidence"] = round(self.payload_conf, 3)
            extra["payload_assessment"] = payload
        msg = {
            "msg_type": "detection",
            "node_id": self.node_id,
            "sensor": "acoustic",
            "t_utc": format_time(self.t),
            "time_source": self.time_source,
            "node_pos": {"lat": round(self.lat, 6), "lon": round(self.lon, 6),
                         "alt_m": round(self.alt_m, 1), "hpe_m": round(self.hpe_m, 1)},
            "gnss_status": gnss,
            "class": self.cls,
            "class_conf": round(self.class_conf, 3),
            "bearing_deg": None if self.bearing_deg is None else round(self.bearing_deg, 1),
            "bearing_sigma_deg": None if self.bearing_sigma_deg is None else round(self.bearing_sigma_deg, 1),
            "elevation_deg": None if self.elevation_deg is None else round(self.elevation_deg, 1),
        }
        if self.tdoa_ref is not None:
            msg["tdoa_ref"] = self.tdoa_ref
        if extra:
            msg["extra"] = extra
        return msg


def track_message(*, track_id: str, t: float, lat: float, lon: float, alt_m: float,
                  speed_mps: float, heading_deg: float, cov_en, cls: str, p_real: float,
                  payload_status: str, payload_conf: float, confirmations: list[str],
                  prediction: list[dict], threatened_sites: list[dict],
                  last_heard: float | None = None) -> dict:
    """Build a `track` message (hop 6).

    cov_en is the 2x2 covariance of the horizontal position in m^2, axes east then north.
    last_heard is the time of the last detection that went into the track.
    """
    msg = {
        "msg_type": "track",
        "track_id": track_id,
        "t_utc": format_time(t, "milliseconds"),
        "state": {"lat": round(lat, 6), "lon": round(lon, 6), "alt_m": round(alt_m, 1),
                  "speed_mps": round(speed_mps, 1), "heading_deg": round(heading_deg % 360.0, 1)},
        "cov_m": [[round(float(cov_en[0][0]), 1), round(float(cov_en[0][1]), 1)],
                  [round(float(cov_en[1][0]), 1), round(float(cov_en[1][1]), 1)]],
        "class": cls,
        "p_real": round(p_real, 3),
        "payload_status": payload_status,
        "payload_conf": round(payload_conf, 3),
        "confirmations": list(confirmations),
        "prediction": prediction,
        "threatened_sites": threatened_sites,
    }
    if last_heard is not None:
        msg["last_heard_utc"] = format_time(last_heard, "milliseconds")
    return msg


def velocity_feedback(*, track_id: str, lat: float, lon: float, speed_mps: float,
                      heading_deg: float, t: float | None = None) -> dict:
    """Build the velocity feedback for the acoustic ML (hop 5). `t` is the time the
    state is valid at; Module C matches it to the time of its detection."""
    msg = {"track_id": track_id, "lat": round(lat, 6), "lon": round(lon, 6),
           "speed_mps": round(speed_mps, 1), "heading_deg": round(heading_deg % 360.0, 1)}
    if t is not None:
        msg["t_utc"] = format_time(t, "milliseconds")
    return msg


def validate_track(msg: dict) -> None:
    """Raise ContractError if `msg` is not a `track` as written in docs/CONTRACTS.md."""
    def need(obj, key, kind, where=""):
        if key not in obj:
            raise ContractError(f"track: missing {where}{key}")
        if not isinstance(obj[key], kind) or isinstance(obj[key], bool):
            raise ContractError(f"track: {where}{key} has type {type(obj[key]).__name__}")
        return obj[key]

    number = (int, float)
    if msg.get("msg_type") != "track":
        raise ContractError("track: msg_type must be 'track'")
    need(msg, "track_id", str)
    parse_time(need(msg, "t_utc", str))
    if "last_heard_utc" in msg:
        parse_time(need(msg, "last_heard_utc", str))
    state = need(msg, "state", dict)
    for key in ("lat", "lon", "alt_m", "speed_mps", "heading_deg"):
        need(state, key, number, "state.")
    cov = need(msg, "cov_m", list)
    if len(cov) != 2 or any(len(row) != 2 for row in cov):
        raise ContractError("track: cov_m must be 2 x 2")
    if need(msg, "class", str) not in ALL_CLASSES:
        raise ContractError(f"track: unknown class {msg['class']!r}")
    if not 0.0 <= need(msg, "p_real", number) <= 1.0:
        raise ContractError("track: p_real outside [0, 1]")
    if need(msg, "payload_status", str) not in PAYLOAD_STATUSES:
        raise ContractError(f"track: unknown payload_status {msg['payload_status']!r}")
    need(msg, "payload_conf", number)
    need(msg, "confirmations", list)
    for item in need(msg, "prediction", list):
        for key in ("dt_s", "lat", "lon", "radius90_m"):
            need(item, key, number, "prediction[].")
    for item in need(msg, "threatened_sites", list):
        need(item, "site_id", str, "threatened_sites[].")
        for key in ("p_reach_10min", "eta_s", "tier"):
            need(item, key, number, "threatened_sites[].")
        if "p_target" in item and not 0.0 <= need(item, "p_target", number, "threatened_sites[].") <= 1.0:
            raise ContractError("track: threatened_sites[].p_target outside [0, 1]")
