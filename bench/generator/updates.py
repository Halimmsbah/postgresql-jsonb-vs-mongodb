"""Supported update operations (B1: update-size invariance).

Every supported update replaces a value with another value of identical
serialized width, so the compact JSON size and the BSON size of a document are
unchanged by any number of updates. Value domains live in ``domains.py``.

These functions are pure and database-independent. In M2 the adapters will
express exactly these operations as SQL / MongoDB updates, and the tests here
define what "a supported update" means.
"""
from __future__ import annotations

from .builder import field_path, get_path
from .config import GeneratorConfig
from .domains import COUNTER_MAX, COUNTER_MIN, is_valid_counter, next_counter

SUPPORTED_UPDATES = ("set_status", "set_counter", "increment_counter")


def _deepest(doc: dict, cfg: GeneratorConfig) -> dict:
    node = doc
    for key in field_path(cfg.depth, "status").split(".")[:-1]:
        node = node[key]
    return node


def apply_update(doc: dict, cfg: GeneratorConfig, op: str, value=None) -> dict:
    """Apply a supported update IN PLACE to a document body and return it."""
    node = _deepest(doc, cfg)
    if op == "set_status":
        if value not in cfg.statuses:
            raise ValueError(f"status {value!r} not in allowed set {cfg.statuses}")
        node["status"] = value
    elif op == "set_counter":
        if not is_valid_counter(value):
            raise ValueError(f"counter {value!r} outside [{COUNTER_MIN}, {COUNTER_MAX}] or ends in 0000")
        node["counter"] = value
    elif op == "increment_counter":
        node["counter"] = next_counter(node["counter"])
    else:
        raise ValueError(f"unsupported update {op!r}; supported: {SUPPORTED_UPDATES}")
    return doc


def update_fields_valid(doc: dict, cfg: GeneratorConfig) -> bool:
    """True when status and counter are inside their fixed-width domains."""
    return (get_path(doc, field_path(cfg.depth, "status")) in cfg.statuses
            and is_valid_counter(get_path(doc, field_path(cfg.depth, "counter"))))
