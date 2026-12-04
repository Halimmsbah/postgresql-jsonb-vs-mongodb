"""Exact BSON size calculation without a pymongo dependency.

Mirrors pymongo's encoding of the types the generator produces:
dict, list, str, bool, int (int32 when it fits, otherwise int64), float, None.
A test cross-checks this against ``bson.encode`` when pymongo is installed.
"""
from __future__ import annotations

_INT32_MIN, _INT32_MAX = -(2 ** 31), 2 ** 31 - 1


def _value_size(v) -> int:
    if isinstance(v, bool):
        return 1
    if isinstance(v, int):
        return 4 if _INT32_MIN <= v <= _INT32_MAX else 8
    if isinstance(v, float):
        return 8
    if isinstance(v, str):
        return 4 + len(v.encode("utf-8")) + 1
    if v is None:
        return 0
    if isinstance(v, dict):
        return document_size(v)
    if isinstance(v, (list, tuple)):
        return document_size({str(k): x for k, x in enumerate(v)})
    raise TypeError(f"unsupported type for BSON size: {type(v).__name__}")


def document_size(doc: dict) -> int:
    """Size in bytes of ``doc`` encoded as a BSON document."""
    total = 4 + 1  # int32 length prefix + trailing 0x00
    for key, value in doc.items():
        total += 1 + len(key.encode("utf-8")) + 1 + _value_size(value)
    return total


def id_overhead(doc_id: int) -> int:
    """Extra bytes when an integer ``_id`` is added (type + '_id\\0' + value)."""
    return 1 + 4 + _value_size(doc_id)
