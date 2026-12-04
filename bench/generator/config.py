"""Generator configuration.

The generator has no database or benchmark dependencies: it only uses the
Python standard library, so it can be imported and tested on its own.
"""
from __future__ import annotations

import tomllib
from dataclasses import dataclass, field, replace
from pathlib import Path

KIB = 1024
DEFAULT_CONFIG_PATH = Path(__file__).resolve().parents[2] / "config" / "generator.toml"


@dataclass(frozen=True)
class GeneratorConfig:
    """Parameters for one dataset (one size x depth combination)."""

    size_kb: int = 4
    depth: int = 3
    count: int = 200_000
    seed: int = 42
    size_tolerance: float = 0.02
    category_cardinality: int = 1000
    region_cardinality: int = 20
    score_max: int = 1_000_000
    statuses: tuple[str, ...] = ("new", "active", "pending", "closed", "archived")
    vocabulary_size: int = 2000
    zipf_exponent: float = 1.0
    corpus_bytes: int = 4 * 1024 * 1024
    q1_count: int = 100
    q2_count: int = 100
    q3_count: int = 100
    q3_selectivity: float = 0.001

    def __post_init__(self) -> None:
        if self.size_kb <= 0:
            raise ValueError("size_kb must be positive")
        if self.depth < 1:
            raise ValueError("depth must be >= 1")
        if self.count < 1:
            raise ValueError("count must be >= 1")
        if self.category_cardinality < 1 or self.region_cardinality < 1:
            raise ValueError("cardinalities must be >= 1")

    @property
    def target_bytes(self) -> int:
        return self.size_kb * KIB

    @property
    def name(self) -> str:
        return f"s{self.size_kb}kb_d{self.depth}_n{self.count}_seed{self.seed}"

    def with_(self, **changes) -> "GeneratorConfig":
        return replace(self, **changes)


def load_config(path: str | Path | None = None, **overrides) -> GeneratorConfig:
    """Load defaults from the TOML file, then apply keyword overrides."""
    path = Path(path) if path else DEFAULT_CONFIG_PATH
    values: dict = {}
    if path.exists():
        with open(path, "rb") as fh:
            raw = tomllib.load(fh)
        g = raw.get("generator", {})
        f = raw.get("fields", {})
        t = raw.get("text", {})
        q = raw.get("queries", {})
        values.update(
            seed=g.get("seed", 42),
            count=g.get("default_count", 200_000),
            size_tolerance=g.get("size_tolerance", 0.02),
            category_cardinality=f.get("category_cardinality", 1000),
            region_cardinality=f.get("region_cardinality", 20),
            score_max=f.get("score_max", 1_000_000),
            statuses=tuple(f.get("statuses", GeneratorConfig.statuses)),
            vocabulary_size=t.get("vocabulary_size", 2000),
            zipf_exponent=t.get("zipf_exponent", 1.0),
            corpus_bytes=t.get("corpus_bytes", 4 * 1024 * 1024),
            q1_count=q.get("q1_count", 100),
            q2_count=q.get("q2_count", 100),
            q3_count=q.get("q3_count", 100),
            q3_selectivity=q.get("q3_selectivity", 0.001),
        )
    values.update({k: v for k, v in overrides.items() if v is not None})
    return GeneratorConfig(**values)


def matrix_from_config(path: str | Path | None = None) -> tuple[list[int], list[int]]:
    """Return (sizes_kb, depths) for the experiment matrix."""
    path = Path(path) if path else DEFAULT_CONFIG_PATH
    with open(path, "rb") as fh:
        g = tomllib.load(fh).get("generator", {})
    return list(g.get("sizes_kb", [1, 4, 16])), list(g.get("depths", [1, 3, 5]))
