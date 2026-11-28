"""Public recordings used by Module C (decision 0033), turned into node frames by the reference DSP (edge.py).

ESC-50 (K. J. Piczak, CC BY-NC 3.0): 2000 five-second clips in 50 classes and 5 folds that keep clips cut from the
same source recording together. Folds 1-4 train, fold 5 tests; the false-alarm rate is cross-validated over all 5.
Svanström et al. drone-detection dataset (CC0): 90 ten-second outdoor clips, 30 each of DRONE, HELICOPTER and
BACKGROUND. Clips 001-020 of each class train, 021-030 test (a block split, because neighbouring clip numbers may come
from the same flight).
Not used: the Al-Emadi DroneAudioDataset. Its licence forbids any security, surveillance or defence-related use, and
its 'unknown' class is ESC-50 cut into one-second pieces, which would leak ESC-50 test folds into training.

Labels are mapped onto the DroneClass enum of docs/CONTRACTS.md. `vehicle_road` stands for every ground engine
(cars, trains, chainsaws, mopeds) and `background_wind` for everything that is not an engine or an aircraft.
"""
from __future__ import annotations

import csv
import wave
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from module_c.edge import NodeDSP, WindowContext, to_fs

RAW = Path(__file__).resolve().parent / "raw"
ESC_DIR = RAW / "esc50" / "ESC-50-master"
SVAN_DIR = RAW / "svanstrom"

ESC_MAP = {"helicopter": "aircraft_helicopter", "airplane": "aircraft_helicopter",
           "engine": "vehicle_road", "chainsaw": "vehicle_road", "train": "vehicle_road", "car_horn": "vehicle_road"}
SVAN_MAP = {"DRONE": "drone_multirotor", "HELICOPTER": "aircraft_helicopter", "BACKGROUND": "background_wind"}


@dataclass
class Clip:
    source: str           # "esc50" | "svanstrom"
    clip_id: str
    label: str            # DroneClass
    split: str            # "train" | "test"
    fold: int             # ESC-50 fold (1-5); 0 for Svanström
    category: str         # original class name
    path: Path


def read_wav(path: Path) -> tuple[np.ndarray, int]:
    with wave.open(str(path)) as w:
        n, ch, sw, fs = w.getnframes(), w.getnchannels(), w.getsampwidth(), w.getframerate()
        raw = w.readframes(n)
    if sw != 2:
        raise ValueError(f"{path.name}: only 16-bit PCM is read here")
    x = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768.0
    return (x.reshape(-1, ch) if ch > 1 else x), fs


def clips() -> list[Clip]:
    out: list[Clip] = []
    meta = ESC_DIR / "meta" / "esc50.csv"
    if meta.exists():
        with open(meta, newline="") as fh:
            for r in csv.DictReader(fh):
                fold = int(r["fold"])
                out.append(Clip("esc50", r["filename"], ESC_MAP.get(r["category"], "background_wind"),
                                "test" if fold == 5 else "train", fold, r["category"], ESC_DIR / "audio" / r["filename"]))
    for p in sorted(SVAN_DIR.glob("*.wav")):
        cat, num = p.stem.rsplit("_", 1)
        out.append(Clip("svanstrom", p.stem, SVAN_MAP[cat], "test" if int(num) > 20 else "train", 0, cat, p))
    return out


def clip_frames(clip: Clip) -> list[dict]:
    """All 1-s windows of one clip through a fresh node (no direction finding: real clips carry no geometry)."""
    x, fs = read_wav(clip.path)
    x = to_fs(x, fs)
    dsp = NodeDSP()
    rows = []
    for i in range(len(x) // dsp.n):
        r = dsp.window(x[i * dsp.n:(i + 1) * dsp.n], WindowContext(t_s=float(i), azimuth_deg=None, elevation_deg=None))
        rows.append({"source": clip.source, "clip_id": clip.clip_id, "label": clip.label, "split": clip.split,
                     "fold": clip.fold, "category": clip.category, "t_s": float(i), "gate": r.gate,
                     "frame": r.frame, "has_doa": False})
    return rows
