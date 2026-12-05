"""MongoDB adapter (PyMongo).

Collection ``benchmark_documents``: ``{"_id": Int64(id), **body}``. The body is
exactly the generated document; the ID is never embedded in it. ``_id`` is
always BSON int64 (verified server-side with ``$type: "long"``), so the same
numeric ID is used as in PostgreSQL. Only the default ``_id_`` index exists.

Load metadata is kept in the ``benchmark_metadata`` collection, keyed by the
target collection name. The server's default write concern is used in M2; the
benchmark write concern is fixed by the M3 resource/durability policy.
"""
from __future__ import annotations

from typing import Iterator

from .base import (
    METADATA_NAME, DatasetState, DocumentSizeMetric, DocumentStore, LoadError, StoreInfo, check_resettable,
)
from .connections import MongoSettings, connect_mongo
from .queries import QuerySpec, mongo_filter
from .updates import mongo_update

INT64_ID_OVERHEAD = 1 + 4 + 8  # type byte + "_id\0" + int64 value


def int64_type():
    from bson.int64 import Int64  # lazy: shipped with pymongo
    return Int64


def to_mongo_doc(doc_id: int, body: dict, int64=None) -> dict:
    """Build the stored document: Int64 _id first, then the unchanged body."""
    if "_id" in body:
        raise ValueError("generated body must not contain _id")
    if isinstance(doc_id, bool) or not isinstance(doc_id, int) or doc_id < 0:
        raise ValueError(f"invalid document id {doc_id!r}")
    Int64 = int64 or int64_type()
    out = {"_id": Int64(doc_id)}
    out.update(body)
    return out


def split_mongo_doc(stored: dict) -> tuple[int, dict]:
    """Inverse of to_mongo_doc: (int id, body without _id)."""
    body = dict(stored)
    doc_id = body.pop("_id")
    return int(doc_id), body


class MongoStore(DocumentStore):
    engine = "mongo"

    def __init__(self, settings: MongoSettings, target: str = "benchmark_documents", client=None,
                 write_concern=None) -> None:
        """``write_concern`` (optional, e.g. WriteConcern(w=1, j=True) for M3 E1) applies to the
        document and metadata collections. None keeps the M2 behaviour (server default)."""
        super().__init__(target)
        self.settings = settings
        self.client = client if client is not None else connect_mongo(settings)
        self.db = self.client[settings.database]
        self.coll = self.db[self.target]
        self.meta = self.db[METADATA_NAME]
        self.write_concern_document = None
        if write_concern is not None:
            self.coll = self.coll.with_options(write_concern=write_concern)
            self.meta = self.meta.with_options(write_concern=write_concern)
            self.write_concern_document = dict(self.coll.write_concern.document)

    def info(self) -> StoreInfo:
        build = self.client.admin.command("buildInfo")
        return StoreInfo("mongo", build.get("version", "?"), self.target, self.settings.describe())

    def _exists(self) -> bool:
        return self.target in self.db.list_collection_names(filter={"name": self.target})

    def state(self) -> DatasetState:
        exists = self._exists()
        return DatasetState(exists, self.count() if exists else 0, self.read_metadata())

    def prepare(self, reset: bool = False) -> None:
        if reset:
            self.drop_target()
        if not self._exists():
            self.db.create_collection(self.target)

    def drop_target(self) -> None:
        check_resettable(self.target)
        self.coll.drop()
        self.meta.delete_one({"_id": self.target})

    def write_metadata(self, metadata: dict) -> None:
        self.meta.replace_one({"_id": self.target}, {"_id": self.target, "metadata": metadata}, upsert=True)

    def read_metadata(self) -> dict | None:
        row = self.meta.find_one({"_id": self.target})
        return row["metadata"] if row else None

    def write_batch(self, batch: list[tuple[int, dict]]) -> int:
        Int64 = int64_type()
        docs = [to_mongo_doc(i, body, Int64) for i, body in batch]
        result = self.coll.insert_many(docs, ordered=True)  # raises BulkWriteError on duplicates
        n = len(result.inserted_ids)
        if n != len(batch):
            raise LoadError(f"MongoDB wrote {n} of {len(batch)} documents")
        return n

    def count(self) -> int:
        return int(self.coll.count_documents({}))

    def id_summary(self) -> dict:
        agg = list(self.coll.aggregate([{"$group": {"_id": None, "n": {"$sum": 1},
                                                    "min": {"$min": "$_id"}, "max": {"$max": "$_id"}}}]))
        n = agg[0]["n"] if agg else 0
        return {"count": int(n),
                "min": int(agg[0]["min"]) if agg else None,
                "max": int(agg[0]["max"]) if agg else None,
                "distinct": int(n),  # _id is unique by definition (default unique index)
                "int64_ids": int(self.coll.count_documents({"_id": {"$type": "long"}})),
                "id_type": "BSON int64 (_id)"}

    def iter_documents(self, batch_size: int = 1000) -> Iterator[tuple[int, dict]]:
        cursor = self.coll.find({}, sort=[("_id", 1)], batch_size=batch_size)
        try:
            for stored in cursor:
                yield split_mongo_doc(stored)
        finally:
            cursor.close()

    def get_document(self, doc_id: int) -> dict | None:
        stored = self.coll.find_one({"_id": int64_type()(int(doc_id))})
        return split_mongo_doc(stored)[1] if stored else None

    def query_ids(self, spec: QuerySpec, depth: int, form: str | None = None) -> list[int]:
        if form not in (None, "default"):
            raise ValueError("MongoDB has a single query form")
        return [int(d["_id"]) for d in self.coll.find(mongo_filter(spec, depth), {"_id": 1}).sort("_id", 1)]

    def apply_update(self, doc_id: int, op: str, value, cfg) -> int:
        result = self.coll.update_one({"_id": int64_type()(int(doc_id))}, mongo_update(op, value, cfg))
        return int(result.matched_count)

    def index_inventory(self) -> list[dict]:
        return [{"name": name, "key": [list(k) for k in spec.get("key", [])], "unique": spec.get("unique", False)}
                for name, spec in sorted(self.coll.index_information().items())]

    def bson_logical_size(self, doc_id: int) -> int | None:
        """$bsonSize of the stored document: uncompressed BSON including the int64 _id.
        Logical size only; MongoDB exposes no per-document on-disk (compressed) size."""
        rows = list(self.coll.aggregate([{"$match": {"_id": int64_type()(int(doc_id))}},
                                         {"$project": {"s": {"$bsonSize": "$$ROOT"}}}]))
        return int(rows[0]["s"]) if rows else None

    def document_size_metric(self, doc_id: int) -> DocumentSizeMetric | None:
        n = self.bson_logical_size(doc_id)
        if n is None:
            return None
        return DocumentSizeMetric(engine="mongo", metric="$bsonSize", level="logical_bson",
                                  bytes=n, reflects_compression=False)

    def raw_storage_stats(self, flush: bool = True) -> dict:
        """Raw values; parsed by storage.parse_mongo(). ``flush`` runs the ``fsync``
        command (no lock) so WiredTiger file sizes reflect the loaded data."""
        raw: dict = {"server_version": self.info().server_version, "fsync": None}
        if flush:
            raw["fsync"] = {k: v for k, v in self.client.admin.command("fsync").items() if k in ("ok", "numFiles")}
        raw["bson"] = (list(self.coll.aggregate([
            {"$project": {"s": {"$bsonSize": "$$ROOT"}}},
            {"$group": {"_id": None, "n": {"$sum": 1}, "total": {"$sum": "$s"}, "avg": {"$avg": "$s"},
                        "min": {"$min": "$s"}, "max": {"$max": "$s"}}},
        ])) or [None])[0]
        raw["collstats"] = list(self.coll.aggregate([{"$collStats": {"storageStats": {}}}]))[0].get("storageStats", {})
        raw["dbstats"] = self.db.command("dbStats")
        raw["indexes"] = self.index_inventory()
        return raw

    def close(self) -> None:
        try:
            self.client.close()
        except Exception:
            pass
