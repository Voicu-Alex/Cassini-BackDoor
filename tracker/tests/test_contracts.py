"""The code and docs/CONTRACTS.md must say the same thing."""
import json
import pathlib
import re

import pytest

from dtrack import contracts
from dtrack.contracts import ContractError, Detection, validate_track

DOC = (pathlib.Path(__file__).resolve().parents[2] / "docs" / "CONTRACTS.md").read_text(encoding="utf-8")


def _examples():
    found = {}
    for block in re.findall(r"```json\n(.*?)```", DOC, flags=re.S):
        try:
            msg = json.loads(block)
        except json.JSONDecodeError:
            continue
        if isinstance(msg, dict) and "msg_type" in msg:
            found[msg["msg_type"]] = msg
    return found


def _enum(name):
    line = re.search(rf"^{name}\s*=\s*(.+)$", DOC, flags=re.M).group(1)
    return tuple(v.strip() for v in line.split("#")[0].split("|"))


def test_the_document_has_both_examples():
    assert {"detection", "track"} <= set(_examples())


def test_detection_example_parses():
    msg = _examples()["detection"]
    d = Detection.from_dict(msg)
    assert d.node_id == "AC-03" and d.cls == "drone_fixed_wing"
    assert d.bearing_deg == 312.5 and d.bearing_sigma_deg == 4.0 and d.elevation_deg == 8.0
    assert d.payload_status == "armed_or_loaded" and d.payload_conf == 0.84
    assert d.c_sound_mps == 340.4 and d.health == "ok"
    assert contracts.format_time(d.t) == msg["t_utc"]


def test_detection_round_trip_keeps_every_field_of_the_example():
    msg = _examples()["detection"]
    again = Detection.from_dict(msg).to_dict()
    for key, value in msg.items():
        assert again[key] == value, key


def test_track_example_is_valid():
    validate_track(_examples()["track"])


def test_validate_track_rejects_a_missing_field():
    msg = dict(_examples()["track"])
    del msg["cov_m"]
    with pytest.raises(ContractError):
        validate_track(msg)


def test_enums_match_the_document():
    assert set(contracts.ALL_CLASSES) == set(_enum("DroneClass"))
    assert set(contracts.PAYLOAD_STATUSES) == set(_enum("PayloadStatus"))
    assert set(contracts.GNSS_HEALTH) == set(_enum("GnssHealth"))
    assert set(contracts.TIME_SOURCES) == set(_enum("TimeSource"))


def test_prediction_horizons_match_the_document():
    assert "Horizons: 60, 300 and 600 s" in DOC
    assert contracts.PREDICTION_HORIZONS_S == (60, 300, 600)


def test_unknown_class_is_refused():
    msg = dict(_examples()["detection"], **{"class": "ufo"})
    with pytest.raises(ContractError):
        Detection.from_dict(msg)
