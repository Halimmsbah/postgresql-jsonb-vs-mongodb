"""Shared adapter interface, errors, naming rules and batching.

Both PostgresStore and MongoStore implement ``DocumentStore``. Everything that
can be expressed without a driver (query and update builders, storage parsers)
lives in pure modules so it can be unit-tested without a running database.
"""
from __future__ import annotations

import re
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from itertools import islice
from typing import Iterable, Iterator

DEFAULT_DOCUMENTS = "benchmark_documents"
METADATA_NAME = "benchmark_metadata"
TEST_PREFIX = "m2test_"
E1_TEST_PREFIX = "e1test_"   # M3 experiment E1 targets (bench/e1)
E2E3_PREFIXES = ("e2_", "e3_")  # M3 experiments E2/E3 targets (bench/e2e3)
# Objects that must never be reset even though their prefix would allow it
# (m2test_d3_plan: the D3 plan-check table kept in the local PostgreSQL 19 database).
PROTECTED_NAMES = frozenset({"m2test_d3_plan"})

_NAME_RE = re.compile(r"^[a-z_][a-z0-9_]{0,62}$")


class DatasetExistsError(RuntimeError):
    """The target table/collection already holds data or metadata; use --reset explicitly."""


class UnsafeResetError(RuntimeError):
    """A reset was requested for a name outside the reset allowlist."""


class LoadError(RuntimeError):
    """A batch was not written completely; loading stopped (nothing is skipped silently)."""


def validate_name(name: str) -> str:
    """Allow only simple lowercase identifiers (no quoting or injection possible)."""
    if not isinstance(name, str) or not _NAME_RE.match(name):
        raise ValueError(f"invalid table/collection name {name!r}: use [a-z_][a-z0-9_]*")
    if name == METADATA_NAME:
        raise ValueError(f"{METADATA_NAME!r} is reserved for load metadata")
    return name


def resettable(name: str) -> bool:
    """Only the benchmark target, temporary M2 test objects and E1 targets may ever be reset."""
    if name in PROTECTED_NAMES:
        return False
    return (name == DEFAULT_DOCUMENTS or name.startswith(TEST_PREFIX) or name.startswith(E1_TEST_PREFIX)
            or name.startswith(E2E3_PREFIXES))


def check_resettable(name: str) -> None:
    if not resettable(name):
        raise UnsafeResetError(f"refusing to reset {name!r}: only {DEFAULT_DOCUMENTS!r}, "
                               f"'{TEST_PREFIX}*', '{E1_TEST_PREFIX}*', 'e2_*' or 'e3_*' names can be reset, never {sorted(PROTECTED_NAMES)}")


def batched(items: Iterable, size: int) -> Iterator[list]:
    """Yield lists of at most ``size`` items, consuming the iterable lazily."""
    if not isinstance(size, int) or isinstance(size, bool) or size < 1:
        raise ValueError("batch size must be a positive integer")
    it = iter(items)
    while True:
        chunk = list(islice(it, size))
        if not chunk:
            return
        yield chunk


@dataclass
class DatasetState:
    exists: bool
    count: int
    metadata: dict | None = None

    @property
    def occupied(self) -> bool:
        return self.count > 0 or self.metadata is not None


@dataclass(frozen=True)
class DocumentSizeMetric:
    """Size of ONE stored document, with an explicit statement of what it measures.

    Neither engine exposes the on-disk bytes of an individual document, so no
    per-document metric is ever physical storage. Physical storage is reported
    only at table/collection level (storage.py).

    level:
      "stored_value"  - PostgreSQL pg_column_size(doc): bytes of the stored JSONB value
                        (compressed if the value is compressed; excludes tuple header,
                        page and index overhead). Not a file size.
      "logical_bson"  - MongoDB $bsonSize: uncompressed BSON of the whole document
                        including _id. Logical; says nothing about WiredTiger's
                        compressed on-disk size.
    """

    engine: str
    metric: str                 # "pg_column_size(doc)" | "$bsonSize"
    level: str                  # "stored_value" | "logical_bson"
    bytes: int
    reflects_compression: bool  # True only for the PostgreSQL stored value
    is_on_disk_storage: bool = False  # always False for per-document metrics

    def __post_init__(self) -> None:
        if self.level not in ("stored_value", "logical_bson"):
            raise ValueError(f"unknown size level {self.level!r}")
        if self.is_on_disk_storage:
            raise ValueError("per-document metrics are never on-disk storage sizes")


@dataclass
class StoreInfo:
    engine: str
    server_version: str
    target: str
    extra: dict = field(default_factory=dict)


class DocumentStore(ABC):
    """Interface shared by the PostgreSQL and MongoDB adapters."""

    engine: str = "abstract"

    def __init__(self, target: str = DEFAULT_DOCUMENTS) -> None:
        self.target = validate_name(target)

    # lifecycle -------------------------------------------------------------
    @abstractmethod
    def info(self) -> StoreInfo: ...

    @abstractmethod
    def state(self) -> DatasetState: ...

    @abstractmethod
    def prepare(self, reset: bool = False) -> None:
        """Create the target (primary key only). With reset=True drop it first (allowlisted names only)."""

    @abstractmethod
    def drop_target(self) -> None:
        """Drop the target and its metadata. Only for allowlisted names; used by reset and test cleanup."""

    @abstractmethod
    def write_metadata(self, metadata: dict) -> None: ...

    @abstractmethod
    def read_metadata(self) -> dict | None: ...

    # data --------------------------------------------------------------------
    @abstractmethod
    def write_batch(self, batch: list[tuple[int, dict]]) -> int:
        """Insert (id, body) pairs in order; return the number written or raise."""

    @abstractmethod
    def count(self) -> int: ...

    @abstractmethod
    def id_summary(self) -> dict:
        """{'count', 'min', 'max', 'distinct', 'int64_ids' (Mongo) } computed on the server."""

    @abstractmethod
    def iter_documents(self, batch_size: int = 1000) -> Iterator[tuple[int, dict]]:
        """Stream (id, body) in ascending id order, bounded by ``batch_size``."""

    @abstractmethod
    def get_document(self, doc_id: int) -> dict | None: ...

    # queries and updates -----------------------------------------------------
    @abstractmethod
    def query_ids(self, spec, depth: int, form: str | None = None) -> list[int]:
        """Ids matching a queries.QuerySpec, ascending."""

    @abstractmethod
    def apply_update(self, doc_id: int, op: str, value, cfg) -> int:
        """Apply one supported update server-side; return the number of matched documents."""

    # inspection ----------------------------------------------------------------
    @abstractmethod
    def index_inventory(self) -> list[dict]: ...

    @abstractmethod
    def raw_storage_stats(self, flush: bool = True) -> dict: ...

    @abstractmethod
    def document_size_metric(self, doc_id: int) -> DocumentSizeMetric | None:
        """Per-document size with its meaning (see DocumentSizeMetric). None if the id is absent."""

    @abstractmethod
    def close(self) -> None: ...

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
        return False
