"""In-memory test doubles for M2 unit tests (no database needed).

FakeStore implements the DocumentStore interface. Its query semantics are a
small MongoDB-filter evaluator; ``string_score`` deliberately compares Q3 scores
as strings to prove that the equivalence checks catch lexicographic comparison.
"""
from __future__ import annotations

import copy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from bench.db.base import (  # noqa: E402
    DatasetState, DocumentSizeMetric, DocumentStore, LoadError, StoreInfo, check_resettable,
)
from bench.db.queries import mongo_filter  # noqa: E402
from bench.generator import apply_update, get_path  # noqa: E402
from bench.generator.bson_size import document_size  # noqa: E402


class FakeInt64(int):
    """Stand-in for bson.int64.Int64 when pymongo is not installed."""

    def __repr__(self) -> str:
        return f"Int64({int(self)})"


def _match(doc: dict, flt: dict, string_score: bool = False) -> bool:
    for path, cond in flt.items():
        try:
            v = get_path(doc, path)
        except KeyError:
            return False
        if isinstance(cond, dict):
            lo, hi = cond["$gte"], cond["$lt"]
            if string_score:
                if not (str(lo) <= str(v) < str(hi)):
                    return False
            elif not (lo <= v < hi):
                return False
        elif v != cond:
            return False
    return True


class FakeStore(DocumentStore):
    def __init__(self, target="m2test_fake", engine="mongo", fail_on_batch=None, short_write_on_batch=None,
                 string_score=False, index_names=None):
        super().__init__(target)
        self.engine = engine
        self.docs: dict[int, dict] = {}
        self.metadata = None
        self.exists = False
        self.batches: list[int] = []
        self.fail_on_batch = fail_on_batch
        self.short_write_on_batch = short_write_on_batch
        self.string_score = string_score
        self.index_names = index_names
        self.closed = False
        self.dropped = 0
        self.query_calls: list[tuple] = []

    def info(self):
        return StoreInfo(self.engine, "fake-1.0", self.target)

    def state(self):
        return DatasetState(self.exists, len(self.docs), copy.deepcopy(self.metadata))

    def prepare(self, reset=False):
        if reset:
            self.drop_target()
        self.exists = True

    def drop_target(self):
        check_resettable(self.target)
        self.docs.clear()
        self.metadata = None
        self.exists = False
        self.dropped += 1

    def write_metadata(self, metadata):
        self.metadata = copy.deepcopy(metadata)

    def read_metadata(self):
        return copy.deepcopy(self.metadata)

    def write_batch(self, batch):
        k = len(self.batches)
        self.batches.append(len(batch))
        if self.fail_on_batch == k:
            raise RuntimeError("simulated driver failure")
        n = 0
        for i, body in batch:
            if i in self.docs:
                raise RuntimeError(f"duplicate key {i}")
            self.docs[i] = copy.deepcopy(body)
            n += 1
            if self.short_write_on_batch == k:
                break
        return n

    def count(self):
        return len(self.docs)

    def id_summary(self):
        ids = list(self.docs)
        out = {"count": len(ids), "min": min(ids) if ids else None, "max": max(ids) if ids else None,
               "distinct": len(set(ids))}
        if self.engine == "mongo":
            out["int64_ids"] = len(ids)
        return out

    def iter_documents(self, batch_size=1000):
        for i in sorted(self.docs):
            yield i, copy.deepcopy(self.docs[i])

    def get_document(self, doc_id):
        return copy.deepcopy(self.docs.get(doc_id))

    def query_ids(self, spec, depth, form=None):
        self.query_calls.append((spec.key, form))
        flt = mongo_filter(spec, depth)
        return sorted(i for i, d in self.docs.items() if _match(d, flt, self.string_score))

    def apply_update(self, doc_id, op, value, cfg):
        if doc_id not in self.docs:
            return 0
        apply_update(self.docs[doc_id], cfg, op, value)
        return 1

    def index_inventory(self):
        if self.index_names is not None:
            return [{"name": n, "definition": n} for n in self.index_names]
        if self.engine == "postgres":
            return [{"name": f"{self.target}_pkey", "definition": "CREATE UNIQUE INDEX ... (id)"}]
        return [{"name": "_id_", "key": [["_id", 1]], "unique": False}]

    def raw_storage_stats(self, flush=True):
        return getattr(self, "raw_stats", {})

    def document_size_metric(self, doc_id):
        """Mirrors the real adapters: Mongo -> logical BSON (+13 B int64 _id); Postgres -> no
        stored-value size exists in memory, so the fake reports None."""
        if doc_id not in self.docs or self.engine != "mongo":
            return None
        return DocumentSizeMetric(engine="mongo", metric="$bsonSize", level="logical_bson",
                                  bytes=document_size(self.docs[doc_id]) + 13, reflects_compression=False)

    def close(self):
        self.closed = True


def corrupt(store: FakeStore, doc_id: int, path: str, value) -> None:
    node = store.docs[doc_id]
    keys = path.split(".")
    for k in keys[:-1]:
        node = node[k]
    node[keys[-1]] = value
