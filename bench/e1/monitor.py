"""1 Hz resource monitor in a separate process, and validity evaluation.

Columns: epoch, mem_available_bytes, swap_in_bytes, swap_out_bytes (cumulative, psutil),
host_cpu_pct, client_cpu_pct (E1 runner process, percent of ONE core), disk_read_bytes,
disk_write_bytes (cumulative), db_cpu_usage_usec (cgroup v2 cpu.stat), db_memory_bytes
(cgroup v2 memory.current). Missing sources are recorded as empty, never invented.

Validity (approved): over the measured interval -
  invalid  : any swap-in/out activity; available memory < 1 GiB in any sample;
             no samples (monitor failed)
  warning  : client CPU > 90 % in more than 10 % of samples; fewer samples than expected
"""
from __future__ import annotations

import csv
import multiprocessing as mp
import os
import time
from pathlib import Path

HEADER = ["epoch", "mem_available_bytes", "swap_in_bytes", "swap_out_bytes", "host_cpu_pct", "client_cpu_pct",
          "disk_read_bytes", "disk_write_bytes", "db_cpu_usage_usec", "db_memory_bytes"]
MIN_AVAILABLE = 1024 ** 3
CLIENT_CPU_LIMIT, CLIENT_CPU_SHARE = 90.0, 0.10


def cgroup_dir(container_id: str | None) -> Path | None:
    if not container_id:
        return None
    for p in (Path(f"/sys/fs/cgroup/system.slice/docker-{container_id}.scope"),
              Path(f"/sys/fs/cgroup/docker/{container_id}")):
        if (p / "cpu.stat").exists():
            return p
    return None


def _cg(cg: Path | None):
    if cg is None:
        return "", ""
    try:
        usage = next((l.split()[1] for l in (cg / "cpu.stat").read_text().splitlines() if l.startswith("usage_usec")), "")
        mem = (cg / "memory.current").read_text().strip()
        return usage, mem
    except OSError:
        return "", ""


def _loop(path: str, pid: int, container_id: str | None, interval: float, stop) -> None:
    import psutil
    proc = psutil.Process(pid)
    proc.cpu_percent(None)
    psutil.cpu_percent(None)
    cg = cgroup_dir(container_id)
    with open(path, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(HEADER)
        nxt = time.monotonic()
        while not stop.is_set():
            vm, sw = psutil.virtual_memory(), psutil.swap_memory()
            io = psutil.disk_io_counters()
            try:
                client = proc.cpu_percent(None)
            except psutil.Error:
                client = ""
            usage, mem = _cg(cg)
            w.writerow([f"{time.time():.3f}", vm.available, sw.sin, sw.sout, psutil.cpu_percent(None), client,
                        io.read_bytes if io else "", io.write_bytes if io else "", usage, mem])
            fh.flush()
            nxt += interval
            stop.wait(max(0.0, nxt - time.monotonic()))


class Monitor:
    def __init__(self, path: Path, container_id: str | None, interval: float = 1.0) -> None:
        self.path, self.container_id, self.interval = Path(path), container_id, interval
        self._ctx = mp.get_context("spawn")   # the child never inherits database connections
        self._stop = self._ctx.Event()
        self._proc = None
        self.exitcode = None

    def start(self) -> "Monitor":
        self._proc = self._ctx.Process(target=_loop, args=(str(self.path), os.getpid(), self.container_id,
                                                    self.interval, self._stop), daemon=True)
        self._proc.start()
        time.sleep(self.interval * 1.5)   # baseline samples before the timed phases
        if not self._proc.is_alive():     # a crashed sampler must stop the run, not just thin it out
            raise RuntimeError(f"resource monitor process exited at start (exit code {self._proc.exitcode})")
        return self

    def stop(self) -> list[list]:
        if self._proc is not None:
            time.sleep(self.interval)      # one sample after the timed phase
            self._stop.set()
            self._proc.join(timeout=10)
            self.exitcode = self._proc.exitcode
            self._proc = None
        return read_rows(self.path)

    @property
    def cgroup_found(self) -> bool:
        return cgroup_dir(self.container_id) is not None


def read_rows(path: Path) -> list[list]:
    if not Path(path).exists():
        return []
    with open(path) as fh:
        rows = list(csv.reader(fh))
    return rows[1:]


def _f(v):
    return float(v) if v not in ("", None) else None


def evaluate(rows: list[list], t0: float, t1: float, interval: float = 1.0) -> dict:
    """Validity over the measured interval [t0, t1] (epoch seconds)."""
    data = [[_f(x) for x in r] for r in rows]
    inside = [r for r in data if t0 <= r[0] <= t1]
    before = [r for r in data if r[0] < t0]
    invalid, warnings = [], []
    if not inside:
        invalid.append("no resource samples inside the measured interval")
        return {"valid": False, "invalid_reasons": invalid, "warnings": warnings, "samples": 0}
    base = before[-1] if before else inside[0]
    last = inside[-1]
    swap_in = (last[2] or 0) - (base[2] or 0)
    swap_out = (last[3] or 0) - (base[3] or 0)
    if swap_in > 0 or swap_out > 0:
        invalid.append(f"swap activity during measurement (in {swap_in:.0f} B, out {swap_out:.0f} B)")
    min_avail = min(r[1] for r in inside if r[1] is not None)
    if min_avail < MIN_AVAILABLE:
        invalid.append(f"available memory fell to {min_avail:.0f} B (< 1 GiB)")
    cpu = [r[5] for r in inside if r[5] is not None]
    high = sum(1 for c in cpu if c > CLIENT_CPU_LIMIT)
    share = high / len(cpu) if cpu else 0.0
    if share > CLIENT_CPU_SHARE:
        warnings.append(f"client CPU > {CLIENT_CPU_LIMIT:.0f}% in {share:.0%} of samples (review: possibly client-bound)")
    expected = int((t1 - t0) / interval) - 1
    if len(inside) < max(expected, 1):
        warnings.append(f"only {len(inside)} samples for a {t1 - t0:.1f} s interval")
    return {"valid": not invalid, "invalid_reasons": invalid, "warnings": warnings, "samples": len(inside),
            "swap_in_bytes": swap_in, "swap_out_bytes": swap_out, "min_available_bytes": min_avail,
            "client_cpu_high_share": share, "client_cpu_definition": "runner process CPU, percent of one core"}
