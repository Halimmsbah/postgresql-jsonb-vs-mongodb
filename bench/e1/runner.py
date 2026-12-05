"""The timed loop.

Measurement boundaries (identical for both engines):
* Requests for all operations are built BEFORE the loop (outside timing).
* Read latency: clock() immediately before the driver call -> clock() immediately after
  the call returned the full, driver-decoded document.
* Update latency: clock() immediately before the driver call -> clock() immediately
  after the call returned the acknowledged result (PostgreSQL: committed autocommit
  statement; MongoDB: {w:1, j:true} acknowledgement).
* Inside the loop only: the call, two clock reads, storing the latency in a
  preallocated array, storing the update match count, and keeping a reference to
  every 100th read result. No validation, serialization or logging.
* Wall time: clock() before the first operation -> clock() after the last one. It
  includes loop bookkeeping and client-side overhead between operations; per-operation
  latencies do not. Throughput = completed operations / wall time.

The clock is injectable (default time.perf_counter_ns, monotonic) for tests.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field

import numpy as np

SAMPLE_EVERY = 100


@dataclass
class PhaseResult:
    phase: str
    n_planned: int
    n_completed: int
    is_update: list
    latency_ns: np.ndarray
    matched: np.ndarray                    # -1 for reads
    sampled_reads: list = field(default_factory=list)   # (op index, returned document)
    start_ns: int = 0
    end_ns: int = 0
    epoch_start: float = 0.0
    epoch_end: float = 0.0
    error: str | None = None

    @property
    def wall_ns(self) -> int:
        return self.end_ns - self.start_ns

    @property
    def sum_latency_ns(self) -> int:
        return int(self.latency_ns[: self.n_completed].sum())


def run_phase(session, ops, cfg, phase: str, clock=time.perf_counter_ns, epoch=time.time,
              sample_every: int = SAMPLE_EVERY) -> PhaseResult:
    n = len(ops)
    requests = [session.prepare(op, cfg) for op in ops]           # outside timing
    is_update = [op.kind == "update" for op in ops]
    latency = np.zeros(n, dtype=np.int64)
    matched = np.full(n, -1, dtype=np.int16)
    sampled = []
    read, update = session.read, session.update
    reads_seen = 0
    completed = 0
    error = None
    epoch_start = epoch()
    start = clock()
    try:
        for i in range(n):
            req = requests[i]
            if is_update[i]:
                t0 = clock()
                m = update(req)
                t1 = clock()
                matched[i] = m
            else:
                t0 = clock()
                doc = read(req)
                t1 = clock()
                if reads_seen % sample_every == 0:
                    sampled.append((i, doc))
                reads_seen += 1
            latency[i] = t1 - t0
            completed = i + 1
    except Exception as exc:                 # the run is aborted and recorded, never hidden
        error = f"{type(exc).__name__}: {str(exc)[:300]} (at operation {completed})"
    end = clock()
    epoch_end = epoch()
    return PhaseResult(phase, n, completed, is_update, latency, matched, sampled, start, end,
                       epoch_start, epoch_end, error)
