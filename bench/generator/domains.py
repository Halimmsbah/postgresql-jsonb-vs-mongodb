"""Value domains of the updatable fields (B1: update-size invariance).

``counter`` uses six-digit integers in [100001, 999999] whose last four digits
are not 0000:

* fixed width  -> compact JSON size never changes;
* int32        -> BSON size never changes;
* no xx0000    -> intended to keep PostgreSQL's numeric representation at two
                  base-10000 digit groups (trailing zero groups are not stored).
                  To be verified in M2 with pg_column_size before it is claimed.

``status`` values must all have the same length; this is enforced in config.py.
"""
from __future__ import annotations

import random

COUNTER_MIN = 100_001
COUNTER_MAX = 999_999


def is_valid_counter(v) -> bool:
    return (isinstance(v, int) and not isinstance(v, bool)
            and COUNTER_MIN <= v <= COUNTER_MAX and v % 10_000 != 0)


def random_counter(rng: random.Random) -> int:
    """Valid counter drawn with rng.random() only (reproducible across Python versions)."""
    span = COUNTER_MAX - COUNTER_MIN + 1
    v = COUNTER_MIN + min(int(rng.random() * span), span - 1)
    if v % 10_000 == 0:
        v += 1
    return v


def next_counter(v: int) -> int:
    """Increment within the domain: wraps 999999 -> 100001 and skips values ending in 0000."""
    if not is_valid_counter(v):
        raise ValueError(f"invalid counter value {v!r}")
    n = v + 1
    if n > COUNTER_MAX:
        n = COUNTER_MIN
    if n % 10_000 == 0:
        n += 1
    return n
