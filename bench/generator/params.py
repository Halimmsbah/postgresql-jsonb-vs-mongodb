"""Deterministic query parameters with known target selectivity.

Q1: category = X                      target selectivity 1 / category_cardinality
Q2: category = X AND region = Y       target 1 / (category_cardinality * region_cardinality)
Q3: score >= lo AND score < lo + w    target q3_selectivity

Parameters are generated from the seed only, so every database and every
repetition receives exactly the same query list.
"""
from __future__ import annotations

import random
from dataclasses import dataclass

from .builder import category_label, region_label
from .config import GeneratorConfig


@dataclass(frozen=True)
class QueryParams:
    q1: list[str]
    q2: list[tuple[str, str]]
    q3: list[tuple[int, int]]          # half-open [lo, hi)
    target_q1: float
    target_q2: float
    target_q3: float


def _idx(rng: random.Random, n: int) -> int:
    return min(int(rng.random() * n), n - 1)


def make_params(cfg: GeneratorConfig) -> QueryParams:
    c, r = cfg.category_cardinality, cfg.region_cardinality
    rng = random.Random(cfg.seed * 31_337 + 7)

    q1 = [category_label(_idx(rng, c)) for _ in range(cfg.q1_count)]

    # Choose (category, region) pairs that exist for this dataset size:
    # region = (q + category) mod r with q in [0, count // c).
    m = max(cfg.count // c, 1)
    q2 = []
    for _ in range(cfg.q2_count):
        cat = _idx(rng, c)
        q = _idx(rng, m)
        q2.append((category_label(cat), region_label((q + cat) % r)))

    width = max(round(cfg.score_max * cfg.q3_selectivity), 1)
    q3 = []
    for _ in range(cfg.q3_count):
        lo = _idx(rng, cfg.score_max - width + 1)
        q3.append((lo, lo + width))

    return QueryParams(
        q1=q1,
        q2=q2,
        q3=q3,
        target_q1=1 / c,
        target_q2=1 / (c * r),
        target_q3=width / cfg.score_max,
    )
