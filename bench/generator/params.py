"""Deterministic query parameters with known target selectivity.

Q1: category = X                      target selectivity 1 / category_cardinality
Q2: category = X AND region = Y       target 1 / (category_cardinality * region_cardinality)
Q3: score >= lo AND score < lo + w    target q3_selectivity

Parameters are generated from the seed only, so every database and every
repetition receives exactly the same query list. Each list contains distinct
values only (C1): a repeated parameter would hit a warm cache and bias latency.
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


def _distinct(rng: random.Random, k: int, draw) -> list:
    """Draw k distinct values in draw order (rejection sampling; k is small vs. the domain)."""
    seen, out = set(), []
    attempts = 0
    while len(out) < k:
        v = draw(rng)
        attempts += 1
        if attempts > 1000 * k + 10_000:
            raise RuntimeError("could not draw enough distinct query parameters")
        if v not in seen:
            seen.add(v)
            out.append(v)
    return out


def make_params(cfg: GeneratorConfig) -> QueryParams:
    c, r = cfg.category_cardinality, cfg.region_cardinality
    rng = random.Random(cfg.seed * 31_337 + 7)

    q1 = [category_label(i) for i in _distinct(rng, cfg.q1_count, lambda g: _idx(g, c))]

    # Only (category, region) pairs that exist for this dataset size:
    # region = (q + category) mod r with q in [0, count // c).
    m = max(cfg.count // c, 1)

    def pair(g):
        cat = _idx(g, c)
        return cat, (_idx(g, m) + cat) % r

    q2 = [(category_label(a), region_label(b)) for a, b in _distinct(rng, cfg.q2_count, pair)]

    width = cfg.q3_width
    q3 = [(lo, lo + width) for lo in _distinct(rng, cfg.q3_count, lambda g: _idx(g, cfg.score_max - width + 1))]

    return QueryParams(
        q1=q1,
        q2=q2,
        q3=q3,
        target_q1=1 / c,
        target_q2=1 / (c * r),
        target_q3=width / cfg.score_max,
    )
