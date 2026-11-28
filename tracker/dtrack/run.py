"""Module D as a process: `detection` messages in, `track` messages out (hops 4, 5, 6).

    python -m dtrack.run --detections ../module_c/out/detections_demo.jsonl --tracks out/tracks.jsonl
    python -I ../module_c/service.py --stdin | python -m dtrack.run --stdin        # live, after Module C

Input: one `detection` JSON object per line, as `module_c/service.py` writes them.
Output: one `track` JSON object per line, for every confirmed track, every --period
seconds (stdout, or --tracks). The transport of hops 4 and 6 is open point 1 in
docs/CONTRACTS.md, so this reads and writes JSON lines and nothing else.

--feedback writes the velocity feedback of hop 5, one JSON object per line. It is the
file that `module_c/service.py --feedback` reads.

Time is the time of the data. From a file, tracks are published every --period seconds
from the first detection to --coast seconds after the last one. From stdin, the clock
runs on from the newest detection, so a track that is no longer heard keeps being
published while it coasts.
"""
from __future__ import annotations

import argparse
import json
import os
import queue
import sys
import threading
import time

from .contracts import ContractError, Detection
from .sites import load_sites
from .tracker import Tracker, TrackerConfig

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_SITES = os.path.normpath(os.path.join(HERE, "..", "..", "module_a", "out", "sites.geojson"))


def parse_line(line: str) -> Detection | None:
    """One input line as a Detection; None for a blank line, or one that is not a valid
    `detection` (it is reported on stderr and skipped: one bad line must not stop the tracker)."""
    line = line.strip()
    if not line:
        return None
    try:
        msg = json.loads(line)
        if msg.get("msg_type", "detection") != "detection":
            return None
        return Detection.from_dict(msg)
    except (ValueError, ContractError, AttributeError) as error:
        print(f"skipped a line: {error}", file=sys.stderr)
        return None


class Publisher:
    """Writes what the tracker says at a time t."""

    def __init__(self, tracker: Tracker, tracks, feedback=None):
        self.tracker = tracker
        self.tracks = tracks
        self.feedback = feedback
        self.n_tracks = self.n_feedback = 0
        self.ids: set = set()

    def publish(self, t: float) -> None:
        for msg in self.tracker.messages(t):
            self.tracks.write(json.dumps(msg, separators=(",", ":")) + "\n")
            self.n_tracks += 1
            self.ids.add(msg["track_id"])
        self.tracks.flush()
        if self.feedback is not None:
            for msg in self.tracker.feedback(t):
                self.feedback.write(json.dumps(msg, separators=(",", ":")) + "\n")
                self.n_feedback += 1
            self.feedback.flush()


def run_file(dets: list[Detection], pub: Publisher, period_s: float, coast_s: float = 0.0) -> None:
    """Replay recorded detections on the clock of the data."""
    dets = sorted(dets, key=lambda d: d.t)
    if not dets:
        return
    i, t = 0, dets[0].t + period_s
    end = dets[-1].t + coast_s
    while True:
        j = i
        while j < len(dets) and dets[j].t <= t:
            j += 1
        if j > i:
            pub.tracker.process(dets[i:j])
            i = j
        pub.publish(t)
        if t >= end:
            return
        t = min(t + period_s, end)


def run_stream(lines, pub: Publisher, period_s: float) -> None:
    """Follow a live stream. The clock is the time of the newest detection plus the
    time that has passed here since it arrived."""
    inbox: queue.Queue = queue.Queue()

    def read() -> None:
        for line in lines:
            inbox.put(line)
        inbox.put(None)

    threading.Thread(target=read, daemon=True).start()
    newest = arrived = None
    next_publish = time.monotonic() + period_s
    open_ = True
    while open_:
        batch = []
        try:
            line = inbox.get(timeout=max(next_publish - time.monotonic(), 0.0))
            while True:
                if line is None:
                    open_ = False
                    break
                det = parse_line(line)
                if det is not None:
                    batch.append(det)
                line = inbox.get_nowait()
        except queue.Empty:
            pass
        if batch:
            pub.tracker.process(batch)
            latest = max(d.t for d in batch)
            if newest is None or latest >= newest:
                newest, arrived = latest, time.monotonic()
        if newest is not None and (time.monotonic() >= next_publish or not open_):
            pub.publish(newest + (time.monotonic() - arrived))
        if time.monotonic() >= next_publish:
            next_publish = time.monotonic() + period_s


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    source = ap.add_mutually_exclusive_group(required=True)
    source.add_argument("--detections", help="JSON-lines file of `detection` messages")
    source.add_argument("--stdin", action="store_true", help="read `detection` messages from stdin as they arrive")
    ap.add_argument("--sites", default=DEFAULT_SITES, help="sites.geojson from Module A; 'none' to track without sites")
    ap.add_argument("--tracks", default=None, help="write `track` messages here instead of stdout")
    ap.add_argument("--feedback", default=None, help="write the velocity feedback for Module C here (hop 5)")
    ap.add_argument("--period", type=float, default=2.0, help="seconds between `track` messages of one track")
    ap.add_argument("--coast", type=float, default=0.0, help="file input: keep publishing this long after the last detection")
    ap.add_argument("--filter", default="pf", choices=["pf", "ekf"])
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()

    sites = [] if args.sites == "none" else load_sites(args.sites)
    tracker = Tracker(sites, TrackerConfig(filter=args.filter), seed=args.seed)
    tracks = open(args.tracks, "w", encoding="utf-8") if args.tracks else sys.stdout
    feedback = open(args.feedback, "w", encoding="utf-8") if args.feedback else None
    pub = Publisher(tracker, tracks, feedback)
    if args.detections:
        with open(args.detections, encoding="utf-8") as handle:
            dets = [d for d in (parse_line(line) for line in handle) if d is not None]
        run_file(dets, pub, args.period, args.coast)
    else:
        run_stream(sys.stdin, pub, args.period)
    c = tracker.counts
    print(f"{c['detections']} detections ({c['ignored_class']} not a drone, {c['no_direction']} without direction), "
          f"{c['initiated']} tracks started, {c['confirmed']} confirmed, {c['merged']} merged; "
          f"{pub.n_tracks} track messages for {len(pub.ids)} track ids"
          + (f", {pub.n_feedback} feedback messages" if feedback else "") + f"; {len(sites)} sites", file=sys.stderr)
    for handle in (tracks, feedback):
        if handle not in (None, sys.stdout):
            handle.close()


if __name__ == "__main__":
    main()
