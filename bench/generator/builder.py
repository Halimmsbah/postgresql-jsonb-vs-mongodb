"""Document builder.

Each document is a pure function of (config, doc_id): ``make_doc(i, cfg)``.
Nothing is materialized; ``iter_docs`` streams documents one at a time.

Document layout for depth d (root = level 1):

    level k (k < d): name, seq, active, tags[3], text, l{k+1}: {...}
    level d       : name, seq, active, tags[3],
                    category, region, score, status, counter, text

Query and update fields live only at the deepest level, so their path length
grows with depth (e.g. depth 3 -> ``l2.l3.category``). This is intentional and
part of the nesting-depth factor.

The document ID is NOT part of the body. Adapters store it separately
(PostgreSQL primary-key column, MongoDB ``_id``). Target size counts the body only.
"""
from __future__ import annotations

import hashlib
import json
import math
import random
from functools import lru_cache
from typing import Iterator

from .config import GeneratorConfig
from .domains import random_counter
from .vocab import ZipfSampler, corpus

QUERY_FIELDS = ("category", "region", "score")
UPDATE_FIELDS = ("status", "counter")
DEEP_FIELDS = QUERY_FIELDS + UPDATE_FIELDS
COMMON_FIELDS = ("name", "seq", "active", "tags", "text")


def dumps(doc: dict) -> str:
    """Canonical compact JSON used for size measurement and hashing."""
    return json.dumps(doc, separators=(",", ":"), ensure_ascii=True)


def deep_path(depth: int) -> tuple[str, ...]:
    """Keys leading from the root to the deepest object (empty for depth 1)."""
    return tuple(f"l{k}" for k in range(2, depth + 1))


def field_path(depth: int, field: str) -> str:
    """Dotted path of a deepest-level field, e.g. 'l2.l3.category'."""
    return ".".join(deep_path(depth) + (field,))


def get_path(doc: dict, dotted: str):
    node = doc
    for key in dotted.split("."):
        node = node[key]
    return node


# ---------------------------------------------------------------- permutations
def _affine_params(n: int, seed: int, salt: int) -> tuple[int, int]:
    """Multiplier a (coprime with n) and offset b for s = (a*i + b) mod n."""
    if n == 1:
        return 1, 0
    a = (2_654_435_761 * (seed + 1) + salt * 40_503) % n
    a = max(a, 1)
    while math.gcd(a, n) != 1:
        a = a + 1 if a + 1 < n else 1
    b = (seed * 97 + salt * 31) % n
    return a, b


@lru_cache(maxsize=64)
def _perms(n: int, seed: int) -> tuple[tuple[int, int], tuple[int, int]]:
    return _affine_params(n, seed, 1), _affine_params(n, seed, 2)


def query_values(i: int, cfg: GeneratorConfig) -> tuple[int, int, int]:
    """Balanced (category_idx, region_idx, score) for document i.

    * category = s mod C: exactly balanced whenever count is a multiple of C.
    * region   = (s // C + s mod C) mod R: exactly balanced whenever count is a
      multiple of C (and R divides C); independent of category, and every
      (category, region) pair appears exactly once per C*R documents.
    * score    : stratified over [0, score_max) using a second permutation, so
      any range of width w holds ~ w*count/score_max documents (+/- 1).
    Permutations scatter values across IDs so they do not follow insert order.
    """
    n, c, r = cfg.count, cfg.category_cardinality, cfg.region_cardinality
    (a1, b1), (a2, b2) = _perms(n, cfg.seed)
    s = (a1 * i + b1) % n
    category = s % c
    region = (s // c + s % c) % r
    s2 = (a2 * i + b2) % n
    lo = (s2 * cfg.score_max) // n
    hi = ((s2 + 1) * cfg.score_max) // n
    width = max(hi - lo, 1)
    score = lo + min(int(_doc_rng(cfg.seed, i, salt=3).random() * width), width - 1)
    return category, region, score


# --------------------------------------------------------------- per-doc random
def _doc_seed(seed: int, i: int, salt: int = 0) -> int:
    h = hashlib.blake2b(f"{seed}:{salt}:{i}".encode(), digest_size=8).digest()
    return int.from_bytes(h, "big")


def _doc_rng(seed: int, i: int, salt: int = 0) -> random.Random:
    return random.Random(_doc_seed(seed, i, salt))


@lru_cache(maxsize=8)
def _sampler(seed: int, size: int, exponent: float) -> ZipfSampler:
    return ZipfSampler(seed, size, exponent)


def _corpus(cfg: GeneratorConfig) -> str:
    return corpus(cfg.seed, cfg.vocabulary_size, cfg.zipf_exponent, cfg.corpus_bytes)


# ----------------------------------------------------------------- build a doc
def category_label(idx: int) -> str:
    return f"c{idx:04d}"


def region_label(idx: int) -> str:
    return f"r{idx:02d}"


def _skeleton(i: int, cfg: GeneratorConfig, rng: random.Random) -> tuple[dict, list[dict]]:
    """Build the document with empty text fields; return (root, text holders)."""
    sampler = _sampler(cfg.seed, cfg.vocabulary_size, cfg.zipf_exponent)
    cat, reg, score = query_values(i, cfg)
    levels: list[dict] = []
    for k in range(1, cfg.depth + 1):
        lvl = {
            "name": f"{sampler.word(rng)} {sampler.word(rng)}",
            "seq": int(rng.random() * 1_000_000),
            "active": rng.random() < 0.5,
            "tags": [sampler.word(rng) for _ in range(3)],
        }
        if k == cfg.depth:
            lvl["category"] = category_label(cat)
            lvl["region"] = region_label(reg)
            lvl["score"] = score
            lvl["status"] = cfg.statuses[min(int(rng.random() * len(cfg.statuses)), len(cfg.statuses) - 1)]
            lvl["counter"] = random_counter(rng)  # fixed-width domain, see domains.py
        lvl["text"] = ""
        levels.append(lvl)
    for k in range(len(levels) - 1):
        levels[k][f"l{k + 2}"] = levels[k + 1]
    return levels[0], levels


class DocumentTooSmallError(ValueError):
    pass


def make_doc(i: int, cfg: GeneratorConfig) -> dict:
    """Return the body of document ``i`` (ID excluded), sized to cfg.target_bytes."""
    if not 0 <= i < cfg.count:
        raise IndexError(f"doc id {i} outside [0, {cfg.count})")
    rng = _doc_rng(cfg.seed, i)
    root, levels = _skeleton(i, cfg, rng)
    base = len(dumps(root))  # ASCII only, so chars == bytes
    pad = cfg.target_bytes - base
    if pad < 0:
        raise DocumentTooSmallError(
            f"skeleton ({base} B) exceeds target {cfg.target_bytes} B for depth {cfg.depth}"
        )
    text = _corpus(cfg)
    share, extra = divmod(pad, len(levels))
    for k, lvl in enumerate(levels):
        n = share + (1 if k < extra else 0)
        if n == 0:
            continue
        if n > len(text):
            raise ValueError("corpus_bytes is smaller than a single padding field")
        start = int(rng.random() * (len(text) - n + 1))
        lvl["text"] = text[start:start + n]
    return root


def iter_docs(cfg: GeneratorConfig, start: int = 0, stop: int | None = None) -> Iterator[tuple[int, dict]]:
    """Stream (doc_id, body) pairs without materializing the dataset."""
    stop = cfg.count if stop is None else min(stop, cfg.count)
    for i in range(start, stop):
        yield i, make_doc(i, cfg)
