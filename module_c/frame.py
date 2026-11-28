"""The 23-byte (184-bit) Kinéis frame of hop 3, exactly as laid out in docs/CONTRACTS.md -> "23-byte frame".

Byte  Field                                   Encoding
0     node_id . osnma_status . gnss_health     4 . 2 . 2 bits
1-2   toa_ms_offset                            uint16, ms on the Galileo PPS time base (wraps after 65.535 s)
3     temp_half_deg                            uint8 = (T degC + 40) x 2
4     humidity_pct                             uint8
5-6   pressure_mbar                            uint16
7-8   f0_tenths_hz                             uint16 = f0 x 10
9     doppler_slope                            int8, df0/dt in 0.5 Hz/s steps
10-13 harmonics_db[4]                          4 x uint8, 0.5 dB steps
14-16 band_energy[3]                           3 x uint8, log-energy 50-250 Hz, 250-1000 Hz, 1-4 kHz
17    bw_and_crest                             4 bits -3 dB peak width . 4 bits crest factor
18-19 doa_az_el                                9 bits azimuth . 7 bits elevation
20    spl_and_sigma                            4 bits peak sound level . 4 bits bearing sigma
21    imu_vibration                            uint8
22    mode_and_ref                             2 bits FrameMode . 6 bits tdoa_ref

What the contract leaves open (open points 6 and 7, owner Ciobo) is collected in `SPEC` below and nowhere else:
byte order, bit order, the 2-bit codes, the scales of band_energy / bw_and_crest / spl_and_sigma / imu_vibration,
the reference level of harmonics_db, and the mapping of the 4-bit node id and the 6-bit tdoa_ref to the strings
of the `detection` message. Every value there is a PLACEHOLDER (decision 0031) until Ciobo's firmware fixes it.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass

OSNMA = ("authenticated", "not_available", "failed")                     # OsnmaStatus, in enum order
GNSS_HEALTH = ("ok", "degraded", "suspected_jamming", "suspected_spoofing")  # GnssHealth, in enum order
FRAME_MODE = ("Snapshot", "Pass-By S-Curve", "Swarm Batch")              # FrameMode; contract states only 01 = Pass-By


@dataclass(frozen=True)
class FrameSpec:
    """Every encoding choice the contract does not settle yet. PLACEHOLDERS (decision 0031, open points 6 and 7)."""
    byteorder: str = "big"                 # the three uint16 fields
    msb_first: bool = True                 # first-listed sub-field in the high bits of bytes 0, 17, 18-19, 20, 22
    level_offset_db: float = 120.0         # harmonics_db and band_energy: byte = 2 x (level dBFS + offset), 0.5 dB steps
    bw_step_hz: float = 1.0                # bw_and_crest high nibble: -3 dB width, 0..15 Hz
    crest_step_db: float = 1.0             # bw_and_crest low nibble: crest factor 0..15 dB
    spl_base_db: float = 30.0              # spl_and_sigma high nibble: SPL = base + step x code, 30..120 dB
    spl_step_db: float = 6.0
    sigma_step_deg: float = 1.0            # spl_and_sigma low nibble: bearing sigma 0..15 deg
    vib_step_g: float = 0.01               # imu_vibration: 0..2.55 g
    node_fmt: str = "AC-{:02d}"            # 4-bit node id -> detection.node_id
    ref_fmt: str = "evt-{:06d}"            # 6-bit tdoa_ref -> detection.tdoa_ref


SPEC = FrameSpec()


@dataclass
class Frame:
    """Physical values carried by one frame (the 19 measurements of decision 0033 plus the header fields)."""
    node_id: int = 0
    osnma_status: str = "authenticated"
    gnss_health: str = "ok"
    toa_ms_offset: int = 0
    temp_c: float = 15.0
    humidity_pct: float = 70.0
    pressure_mbar: float = 1013.0
    f0_hz: float = 0.0
    doppler_slope_hz_s: float = 0.0
    harmonics_dbfs: tuple[float, float, float, float] = (-120.0, -120.0, -120.0, -120.0)
    band_dbfs: tuple[float, float, float] = (-120.0, -120.0, -120.0)
    bw_hz: float = 0.0
    crest_db: float = 0.0
    azimuth_deg: float = 0.0
    elevation_deg: float = 0.0
    spl_db: float = 30.0
    bearing_sigma_deg: float = 15.0
    vibration_g: float = 0.0
    mode: str = "Snapshot"
    tdoa_ref: int = 0

    def to_dict(self) -> dict:
        return asdict(self)


def _clip(v: float, lo: int, hi: int) -> int:
    return int(min(hi, max(lo, round(v))))


def _pack2(hi: int, lo: int, hi_bits: int, lo_bits: int, spec: FrameSpec) -> int:
    hi &= (1 << hi_bits) - 1
    lo &= (1 << lo_bits) - 1
    return (hi << lo_bits) | lo if spec.msb_first else (lo << hi_bits) | hi


def _unpack2(v: int, hi_bits: int, lo_bits: int, spec: FrameSpec) -> tuple[int, int]:
    if spec.msb_first:
        return v >> lo_bits, v & ((1 << lo_bits) - 1)
    return v & ((1 << hi_bits) - 1), v >> hi_bits


def encode(f: Frame, spec: FrameSpec = SPEC) -> bytes:
    """Frame -> 23 bytes. Values outside a field's range are clipped to it."""
    u16 = lambda v: int(v).to_bytes(2, spec.byteorder)  # noqa: E731
    lvl = lambda d: _clip(2 * (d + spec.level_offset_db), 0, 255)  # noqa: E731
    b0 = (_clip(f.node_id, 0, 15) << 4 | OSNMA.index(f.osnma_status) << 2 | GNSS_HEALTH.index(f.gnss_health)) \
        if spec.msb_first else (GNSS_HEALTH.index(f.gnss_health) << 6 | OSNMA.index(f.osnma_status) << 4 | _clip(f.node_id, 0, 15))
    out = bytearray([b0])
    out += u16(_clip(f.toa_ms_offset, 0, 65535))
    out.append(_clip((f.temp_c + 40) * 2, 0, 255))
    out.append(_clip(f.humidity_pct, 0, 100))
    out += u16(_clip(f.pressure_mbar, 0, 2000))
    out += u16(_clip(f.f0_hz * 10, 0, 65535))
    out.append(_clip(f.doppler_slope_hz_s * 2, -128, 127) & 0xFF)
    out += bytes(lvl(h) for h in f.harmonics_dbfs)
    out += bytes(lvl(e) for e in f.band_dbfs)
    out.append(_pack2(_clip(f.bw_hz / spec.bw_step_hz, 0, 15), _clip(f.crest_db / spec.crest_step_db, 0, 15), 4, 4, spec))
    out += _pack2(_clip(f.azimuth_deg % 360, 0, 359), _clip(f.elevation_deg, 0, 90), 9, 7, spec).to_bytes(2, spec.byteorder)
    out.append(_pack2(_clip((f.spl_db - spec.spl_base_db) / spec.spl_step_db, 0, 15),
                      _clip(f.bearing_sigma_deg / spec.sigma_step_deg, 0, 15), 4, 4, spec))
    out.append(_clip(f.vibration_g / spec.vib_step_g, 0, 255))
    out.append(_pack2(FRAME_MODE.index(f.mode), _clip(f.tdoa_ref, 0, 63), 2, 6, spec))
    assert len(out) == 23
    return bytes(out)


def decode(raw: bytes | str, spec: FrameSpec = SPEC) -> Frame:
    """23 bytes (or 46 hex characters, optionally prefixed `AT+TX=`) -> Frame."""
    if isinstance(raw, str):
        raw = bytes.fromhex(raw.strip().split("=")[-1])
    if len(raw) != 23:
        raise ValueError(f"a frame has 23 bytes, got {len(raw)}")
    u16 = lambda i: int.from_bytes(raw[i:i + 2], spec.byteorder)  # noqa: E731
    lvl = lambda b: b / 2 - spec.level_offset_db  # noqa: E731
    if spec.msb_first:
        node, osn, gh = raw[0] >> 4, (raw[0] >> 2) & 3, raw[0] & 3
    else:
        node, osn, gh = raw[0] & 15, (raw[0] >> 4) & 3, raw[0] >> 6
    if osn >= len(OSNMA):
        raise ValueError(f"osnma code {osn} is not defined")
    bw, crest = _unpack2(raw[17], 4, 4, spec)
    az, el = _unpack2(u16(18), 9, 7, spec)
    spl, sig = _unpack2(raw[20], 4, 4, spec)
    mode, ref = _unpack2(raw[22], 2, 6, spec)
    if mode >= len(FRAME_MODE):
        raise ValueError(f"frame mode code {mode} is not defined")
    slope = raw[9] - 256 if raw[9] > 127 else raw[9]
    return Frame(node_id=node, osnma_status=OSNMA[osn], gnss_health=GNSS_HEALTH[gh], toa_ms_offset=u16(1),
                 temp_c=raw[3] / 2 - 40, humidity_pct=float(raw[4]), pressure_mbar=float(u16(5)),
                 f0_hz=u16(7) / 10, doppler_slope_hz_s=slope / 2,
                 harmonics_dbfs=tuple(lvl(b) for b in raw[10:14]), band_dbfs=tuple(lvl(b) for b in raw[14:17]),
                 bw_hz=bw * spec.bw_step_hz, crest_db=crest * spec.crest_step_db, azimuth_deg=float(az),
                 elevation_deg=float(el), spl_db=spec.spl_base_db + spl * spec.spl_step_db,
                 bearing_sigma_deg=sig * spec.sigma_step_deg, vibration_g=raw[21] * spec.vib_step_g,
                 mode=FRAME_MODE[mode], tdoa_ref=ref)


def quantize(f: Frame, spec: FrameSpec = SPEC) -> Frame:
    """What the cloud sees after the 23-byte round trip."""
    return decode(encode(f, spec), spec)


def to_hex(f: Frame, spec: FrameSpec = SPEC) -> str:
    return encode(f, spec).hex().upper()
