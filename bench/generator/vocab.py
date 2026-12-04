"""Deterministic vocabulary and text corpus.

Reproducibility note: only ``random.Random(int).random()`` is used. The Python
documentation guarantees that ``random()`` produces the same sequence for the
same integer seed across Python versions, unlike helpers such as ``randrange``
or ``choices`` whose algorithms may change.
"""
from __future__ import annotations

import bisect
import random
from functools import lru_cache

_CONSONANTS = "bcdfghjklmnprstvz"
_VOWELS = "aeiou"


def _rand_index(rng: random.Random, n: int) -> int:
    return min(int(rng.random() * n), n - 1)


@lru_cache(maxsize=8)
def vocabulary(seed: int, size: int) -> tuple[str, ...]:
    """Return ``size`` unique pseudo-words (letters only), fixed by ``seed``."""
    rng = random.Random(seed * 1_000_003 + 17)
    words: list[str] = []
    seen: set[str] = set()
    while len(words) < size:
        syllables = 1 + _rand_index(rng, 4)  # 1..4 syllables
        w = "".join(
            _CONSONANTS[_rand_index(rng, len(_CONSONANTS))] + _VOWELS[_rand_index(rng, len(_VOWELS))]
            for _ in range(syllables)
        )
        if w not in seen:
            seen.add(w)
            words.append(w)
    return tuple(words)


@lru_cache(maxsize=8)
def _cumulative_weights(size: int, exponent: float) -> tuple[float, ...]:
    total = 0.0
    cum = []
    for rank in range(1, size + 1):
        total += 1.0 / (rank ** exponent)
        cum.append(total)
    return tuple(c / total for c in cum)


class ZipfSampler:
    """Draws words with frequency proportional to 1 / rank^exponent."""

    def __init__(self, seed: int, size: int, exponent: float) -> None:
        self.words = vocabulary(seed, size)
        self.cum = _cumulative_weights(size, exponent)

    def word(self, rng: random.Random) -> str:
        i = bisect.bisect_left(self.cum, rng.random())
        return self.words[min(i, len(self.words) - 1)]


@lru_cache(maxsize=4)
def corpus(seed: int, size: int, exponent: float, nbytes: int) -> str:
    """A shared ASCII text corpus (lowercase words and single spaces).

    Padding fields are slices of this corpus. Building it once keeps
    per-document cost low while giving text a realistic, non-random
    compressibility.
    """
    sampler = ZipfSampler(seed, size, exponent)
    rng = random.Random(seed * 7_919 + 101)
    parts: list[str] = []
    length = 0
    while length < nbytes:
        w = sampler.word(rng)
        parts.append(w)
        length += len(w) + 1
    return " ".join(parts)[:nbytes]
