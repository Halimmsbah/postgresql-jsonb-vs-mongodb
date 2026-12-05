"""Streaming loader: generator -> database, batch by batch, in ascending id order.

* ``iter_docs(cfg)`` is the only data source; at most one batch is held in memory.
* Refuses to touch a target that already holds data or metadata unless
  ``reset=True`` (CLI ``--reset``), and reset is limited to allowlisted names.
* Any short write, duplicate key or driver error stops the load and records
  status ``failed`` (nothing is skipped silently). A later load requires --reset.
* Datasets above ``MAX_LOGICAL_BYTES`` need ``allow_large=True`` so large
  datasets (e.g. 200,000 x 16 KB) are never loaded by accident.

No throughput or latency is computed or reported here (M3).
"""
from __future__ import annotations

import dataclasses
import time
from typing import Callable

from bench.generator import __version__ as GENERATOR_VERSION
from bench.generator import iter_docs
from bench.generator.config import GeneratorConfig

from .base import DatasetExistsError, LoadError, batched

LOADER_VERSION = "0.1.0"
DEFAULT_BATCH_SIZE = 1000
MAX_LOGICAL_BYTES = 1024 ** 3  # 1 GiB of logical JSON without --allow-large

METHODS = {
    "postgres": "COPY ... FROM STDIN per batch (text format, canonical compact JSON), one transaction per batch",
    "mongo": "insert_many(ordered=True) per batch, server default write concern",
}


def dataset_meta(cfg: GeneratorConfig) -> dict:
    return {"name": cfg.name, "size_kb": cfg.size_kb, "depth": cfg.depth, "count": cfg.count,
            "seed": cfg.seed, "generator_version": GENERATOR_VERSION}


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S%z")


def check_size_guard(cfg: GeneratorConfig, allow_large: bool) -> None:
    logical = cfg.count * cfg.target_bytes
    if logical > MAX_LOGICAL_BYTES and not allow_large:
        raise ValueError(f"dataset {cfg.name} is {logical / 2**30:.2f} GiB of logical JSON (> 1 GiB); "
                         "pass --allow-large to load it deliberately")


def load_dataset(store, cfg: GeneratorConfig, batch_size: int = DEFAULT_BATCH_SIZE, reset: bool = False,
                 allow_large: bool = False, progress: Callable[[int, int], None] | None = None) -> dict:
    """Load ``cfg`` into ``store``. Returns the final metadata dict."""
    if not isinstance(batch_size, int) or batch_size < 1:
        raise ValueError("batch_size must be a positive integer")
    check_size_guard(cfg, allow_large)

    state = store.state()
    if state.occupied and not reset:
        status = (state.metadata or {}).get("status")
        raise DatasetExistsError(
            f"{store.engine}:{store.target} already holds {state.count} documents"
            + (f" (load status {status!r})" if status else "")
            + "; refusing to overwrite. Use --reset to drop and reload this target only.")
    store.prepare(reset=reset)

    info = store.info()
    meta = {
        "status": "loading",
        "dataset": dataset_meta(cfg),
        "generator_config": {k: (list(v) if isinstance(v, tuple) else v)
                             for k, v in dataclasses.asdict(cfg).items()},
        "engine": info.engine,
        "server_version": info.server_version,
        "target": store.target,
        "batch_size": batch_size,
        "method": METHODS.get(info.engine, "?"),
        "order": "ascending id (iter_docs order)",
        "id_storage": "PostgreSQL id BIGINT PRIMARY KEY" if info.engine == "postgres" else "MongoDB _id BSON int64",
        "loader_version": LOADER_VERSION,
        "loaded": 0,
        "started_at": _now(),
        "finished_at": None,
        "error": None,
        "reset_requested": bool(reset),
    }
    wc = getattr(store, "write_concern_document", None)
    if wc is not None:  # only when explicitly configured (M3 E1); M2 metadata is unchanged otherwise
        meta["write_concern"] = wc
        meta["method"] = f"insert_many(ordered=True) per batch, explicit write concern {wc}"
    store.write_metadata(meta)
    loaded = 0
    try:
        for batch in batched(iter_docs(cfg), batch_size):
            n = store.write_batch(batch)
            if n != len(batch):
                raise LoadError(f"batch starting at id {batch[0][0]}: wrote {n} of {len(batch)}")
            loaded += n
            if progress:
                progress(loaded, cfg.count)
        final = store.count()
        if final != cfg.count:
            raise LoadError(f"stored count {final} != expected {cfg.count}")
    except BaseException as exc:
        meta.update(status="failed", loaded=loaded, finished_at=_now(),
                    error=f"{type(exc).__name__}: {str(exc)[:500]}")
        try:
            store.write_metadata(meta)
        except Exception:  # keep the original error; the metadata write is best effort here
            pass
        raise
    meta.update(status="complete", loaded=loaded, finished_at=_now())
    store.write_metadata(meta)
    return meta
