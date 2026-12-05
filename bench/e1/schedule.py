"""Deterministic E1 operation schedules.

An operation is a pure function of (seed, workload, phase, index):

    op(i) -> Op(index, kind, doc_id, update_op, value)

Nothing is materialized unless the runner asks for it, and nothing depends on the
engine: PostgreSQL and MongoDB, and all repetitions, get the identical schedule.

Selection rules (documented in docs/M3_E1_design.md):

* Blocks of 20 operations. Workload C: 20 reads; B: 19 reads + 1 update;
  A: 10 reads + 10 updates. Which positions in block b are updates is a
  deterministic shuffle seeded by (seed, workload, phase, "block", b).
* Document id: uniform over [0, count), seeded by (seed, workload, phase, "id", i).
* Update type: the k-th update of the schedule (k = 0, 1, 2, ...) uses
  UPDATE_OPS[k mod 3] = set_status, set_counter, increment_counter.
* Update value: set_status -> one of cfg.statuses, set_counter -> a value of the
  M1 counter domain, both seeded by (seed, workload, phase, "value", i);
  increment_counter has no value.
* Phases "measure" and "warmup" use different salts, so warm-up never replays or
  consumes measured operations.

Seeds are BLAKE2b digests; only random.Random(int).random() is used (stable across
Python versions). Python's hash() is never used.
"""
from __future__ import annotations

import hashlib
import math
import random
from dataclasses import dataclass
from functools import lru_cache

from bench.generator.domains import random_counter

BLOCK = 20
WORKLOADS = {"C": (20, 0), "B": (19, 1), "A": (10, 10)}  # (reads, updates) per block
UPDATE_OPS = ("set_status", "set_counter", "increment_counter")
PHASES = ("measure", "warmup")


def _rng(*parts) -> random.Random:
    key = "\x1f".join(str(p) for p in parts).encode()
    return random.Random(int.from_bytes(hashlib.blake2b(key, digest_size=8).digest(), "big"))


def _idx(rng: random.Random, n: int) -> int:
    return min(int(rng.random() * n), n - 1)


def round_up(n: int, multiple: int = BLOCK) -> int:
    return int(math.ceil(n / multiple) * multiple)


def warmup_count(n_measured: int) -> int:
    """Approved formula: W = max(1000, ceil(N_w / 10)), rounded up to a multiple of 20."""
    check_count(n_measured)
    return round_up(max(1000, math.ceil(n_measured / 10)))


def check_count(n: int) -> None:
    if not isinstance(n, int) or isinstance(n, bool) or n <= 0 or n % BLOCK:
        raise ValueError(f"operation count must be a positive multiple of {BLOCK}, got {n!r}")


@dataclass(frozen=True)
class Op:
    index: int
    kind: str              # "read" | "update"
    doc_id: int
    update_op: str | None  # set_status | set_counter | increment_counter | None
    value: object          # str | int | None

    def line(self) -> str:
        return f"{self.index}\t{self.kind}\t{self.doc_id}\t{self.update_op or ''}\t{'' if self.value is None else self.value}"


class Schedule:
    def __init__(self, seed: int, workload: str, phase: str, count: int, statuses) -> None:
        if workload not in WORKLOADS:
            raise ValueError(f"unknown workload {workload!r}; use one of {sorted(WORKLOADS)}")
        if phase not in PHASES:
            raise ValueError(f"unknown phase {phase!r}")
        if count < 1:
            raise ValueError("count must be >= 1")
        self.seed, self.workload, self.phase, self.count = int(seed), workload, phase, int(count)
        self.statuses = tuple(statuses)
        self.reads, self.updates = WORKLOADS[workload]

    @lru_cache(maxsize=4096)
    def _update_positions(self, block: int) -> tuple[int, ...]:
        """Sorted positions (0..19) of the updates in a block (deterministic shuffle)."""
        if self.updates == 0:
            return ()
        rng = _rng(self.seed, self.workload, self.phase, "block", block)
        pos = list(range(BLOCK))
        for j in range(BLOCK - 1, 0, -1):      # Fisher-Yates with rng.random() only
            k = _idx(rng, j + 1)
            pos[j], pos[k] = pos[k], pos[j]
        return tuple(sorted(pos[: self.updates]))

    def op(self, i: int) -> Op:
        if i < 0:
            raise IndexError(i)
        block, p = divmod(i, BLOCK)
        doc_id = _idx(_rng(self.seed, self.workload, self.phase, "id", i), self.count)
        ups = self._update_positions(block)
        if p not in ups:
            return Op(i, "read", doc_id, None, None)
        k = block * self.updates + ups.index(p)
        update_op = UPDATE_OPS[k % len(UPDATE_OPS)]
        vr = _rng(self.seed, self.workload, self.phase, "value", i)
        if update_op == "set_status":
            value = self.statuses[_idx(vr, len(self.statuses))]
        elif update_op == "set_counter":
            value = random_counter(vr)
        else:
            value = None
        return Op(i, "update", doc_id, update_op, value)

    def ops(self, n: int, start: int = 0) -> list[Op]:
        return [self.op(i) for i in range(start, start + n)]

    def digest(self, n: int) -> str:
        """SHA-256 over the first n operations (recorded with every run)."""
        h = hashlib.sha256()
        for i in range(n):
            h.update((self.op(i).line() + "\n").encode())
        return h.hexdigest()

    def describe(self) -> dict:
        return {"seed": self.seed, "workload": self.workload, "phase": self.phase, "doc_count": self.count,
                "block": BLOCK, "reads_per_block": self.reads, "updates_per_block": self.updates,
                "update_ops_cycle": list(UPDATE_OPS), "statuses": list(self.statuses),
                "seeding": "BLAKE2b(seed, workload, phase, purpose, index) -> random.Random(int).random()"}
