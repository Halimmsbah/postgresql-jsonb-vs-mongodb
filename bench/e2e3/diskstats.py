"""1 Hz /proc/diskstats sampler (separate process) and iostat -x style summaries.

sysstat's iostat is not installed (installing it needs sudo), so the same fields are derived from
/proc/diskstats (Documentation/admin-guide/iostats.rst) for every whole sd* disk of the WSL2 VM:
r/s, w/s, rkB/s, wkB/s, r_await, w_await (ms per completed I/O) and %util (time with I/O in flight).
"""
from __future__ import annotations

import csv
import multiprocessing as mp
import re
import time
from pathlib import Path

HEADER = ["epoch", "device", "reads", "sectors_read", "ms_reading", "writes", "sectors_written", "ms_writing",
          "in_progress", "ms_io", "weighted_ms_io"]
DEVICE_RE = re.compile(r"^sd[a-z]+$")
DISKSTATS = "/proc/diskstats"


def parse(text: str) -> dict[str, list[int]]:
    out = {}
    for line in text.splitlines():
        f = line.split()
        if len(f) >= 14 and DEVICE_RE.match(f[2]):
            # fields 4-14: reads merged sectors ms writes merged sectors ms inflight ms_io weighted
            r, _rm, sr, msr, w, _wm, sw, msw, inflight, msio, wms = (int(x) for x in f[3:14])
            out[f[2]] = [r, sr, msr, w, sw, msw, inflight, msio, wms]
    return out


def _loop(path: str, interval: float, stop, source: str) -> None:
    with open(path, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(HEADER)
        nxt = time.monotonic()
        while not stop.is_set():
            try:
                stats = parse(Path(source).read_text())
            except OSError:
                stats = {}
            t = f"{time.time():.3f}"
            for dev, vals in sorted(stats.items()):
                w.writerow([t, dev, *vals])
            fh.flush()
            nxt += interval
            stop.wait(max(0.0, nxt - time.monotonic()))


class DiskSampler:
    def __init__(self, path: Path, interval: float = 1.0, source: str = DISKSTATS) -> None:
        self.path, self.interval, self.source = Path(path), interval, source
        self._ctx = mp.get_context("spawn")
        self._stop = self._ctx.Event()
        self._proc = None
        self.exitcode = None

    def start(self) -> "DiskSampler":
        self._proc = self._ctx.Process(target=_loop, args=(str(self.path), self.interval, self._stop, self.source),
                                       daemon=True)
        self._proc.start()
        return self

    def stop(self) -> list[list]:
        if self._proc is not None:
            self._stop.set()
            self._proc.join(timeout=10)
            self.exitcode = self._proc.exitcode
            self._proc = None
        if not self.path.exists():
            return []
        with open(self.path) as fh:
            return list(csv.reader(fh))[1:]


def summarize(rows: list[list], t0: float, t1: float) -> dict:
    """iostat -x style averages per device between the last sample <= t0 and the first sample >= t1."""
    by_dev: dict[str, list[tuple[float, list[int]]]] = {}
    for r in rows:
        by_dev.setdefault(r[1], []).append((float(r[0]), [int(x) for x in r[2:]]))
    out = {}
    for dev, samples in by_dev.items():
        samples.sort()
        a = [s for s in samples if s[0] <= t0]
        b = [s for s in samples if s[0] >= t1]
        a = a[-1] if a else samples[0]
        b = b[0] if b else samples[-1]
        dt = b[0] - a[0]
        if dt <= 0:
            continue
        d = [y - x for x, y in zip(a[1], b[1])]
        reads, sr, msr, writes, sw, msw, _inflight, msio, _wms = d
        out[dev] = {"interval_s": dt, "r_s": reads / dt, "w_s": writes / dt, "rkB_s": sr * 0.5 / dt,
                    "wkB_s": sw * 0.5 / dt, "r_await_ms": (msr / reads) if reads else None,
                    "w_await_ms": (msw / writes) if writes else None, "util_pct": min(100.0, msio / (dt * 10)),
                    "write_bytes": sw * 512, "read_bytes": sr * 512}
    return out
