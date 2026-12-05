"""E1 target names. Only e1test_* names are accepted, so no E1 command can address an
M1/M2 target (benchmark_documents, m2test_*, in particular m2test_d3_plan)."""
from __future__ import annotations

import re

from bench.db.base import validate_name

E1_PREFIX = "e1test_"
PROTECTED = ("benchmark_documents", "benchmark_metadata", "m2test_d3_plan")
_E1_RE = re.compile(r"^e1test_[a-z0-9_]{1,55}$")


def check_e1_target(name: str) -> str:
    validate_name(name)
    if name in PROTECTED or not _E1_RE.match(name):
        raise ValueError(f"{name!r} is not an E1 target; E1 only uses names matching e1test_[a-z0-9_]+")
    return name


def e1_target(size_kb: int, depth: int) -> str:
    return check_e1_target(f"e1test_s{int(size_kb)}kb_d{int(depth)}")
