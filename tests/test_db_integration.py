"""M2 integration tests against the local PostgreSQL / MongoDB containers.

Opt-in only. They never touch research data: every object they create is named
``m2test_<random>`` and is dropped at the end; the research target
``benchmark_documents`` is only read (count + metadata, before and after).

Run one engine at a time (sequential operation on the 6.7 GiB WSL VM):

    BENCH_DB_TESTS=postgres python -m unittest tests.test_db_integration -v
    BENCH_DB_TESTS=mongo    python -m unittest tests.test_db_integration -v

Skip vs. fail policy
--------------------
* The fail-closed unit-test guard (tests/failclosed.py) is installed -> the class is SKIPPED
  before anything else, whatever BENCH_DB_TESTS says: unit-test discovery never connects.
* BENCH_DB_TESTS unset/empty, or naming only the other engine -> the class is SKIPPED
  (reason printed by unittest). This is the only skip.
* Explicitly enabled (BENCH_DB_TESTS=postgres|mongo|all) -> every problem is a test
  ERROR, never a skip: unknown BENCH_DB_TESTS value, missing driver (activate .venv),
  missing credentials, connection/authentication failure, or any setup/load failure.
  Objects created before a setup failure are dropped before the error is reported.
  If that cleanup also fails, the ERROR is an IntegrationCleanupError that names every
  object that could not be dropped, with the original setup exception chained as its
  direct cause (both appear in the unittest report).
"""
from __future__ import annotations

import copy
import os
import re
import secrets
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from bench.db.base import DEFAULT_DOCUMENTS, DatasetExistsError  # noqa: E402
from bench.db.connections import MongoSettings, PostgresSettings, read_env_file  # noqa: E402
from bench.db.equivalence import canonical_json, validate_store  # noqa: E402
from bench.db.loader import load_dataset  # noqa: E402
from bench.db.queries import (  # noqa: E402
    Q3_BOUNDARY_RANGES, QuerySpec, build_specs, expected_ids, pg_btree_index_ddl, pg_query, qident,
)
from bench.db.storage import inspect  # noqa: E402
from bench.generator import apply_update, dumps, load_config, make_params  # noqa: E402
from bench.generator.bson_size import document_size  # noqa: E402

VALID_MODES = {"postgres", "mongo", "all"}


GUARD_SKIP_REASON = ("M2 integration tests never run under the fail-closed unit-test guard (tests/failclosed.py "
                     "is installed: unit-test discovery or a unit-test module in this run); run them only through "
                     "the separate authorised procedure: BENCH_DB_TESTS=<engine> python -m unittest tests.test_db_integration -v (approved, one engine at a time)")


def _unit_test_guard_active() -> bool:
    """True when the fail-closed unit-test guard is installed in this process (or inherited by it).
    Checked before the opt-in variable, so BENCH_DB_TESTS / BENCH_E1_TESTS cannot bypass it."""
    core = sys.modules.get("failclosed_core")
    return bool(getattr(core, "INSTALLED", False)) or os.environ.get("BENCH_FAILCLOSED") == "1"


def integration_mode(environ=None) -> set[str]:
    """Engines enabled by BENCH_DB_TESTS (comma-separated). Unknown values raise ValueError,
    so a typo such as 'postgress' cannot silently skip every test."""
    environ = os.environ if environ is None else environ
    tokens = {t.strip() for t in environ.get("BENCH_DB_TESTS", "").lower().split(",") if t.strip()}
    unknown = tokens - VALID_MODES
    if unknown:
        raise ValueError(f"BENCH_DB_TESTS has unknown value(s) {sorted(unknown)}; use postgres, mongo or all")
    return tokens


class IntegrationCleanupError(RuntimeError):
    """m2test_* objects could not be dropped (after a setup failure or at teardown)."""


def _require_driver(engine: str) -> None:
    """After explicit opt-in a missing driver is an error (usually: .venv not activated)."""
    name = "psycopg" if engine == "postgres" else "pymongo"
    try:
        __import__(name)
    except ImportError as exc:
        raise RuntimeError(f"{engine} integration tests were enabled but the driver {name!r} is not "
                           f"importable ({exc}); activate the project virtual environment") from None
CFG = load_config(size_kb=1, depth=3, count=1000)
CFG_16K = load_config(size_kb=16, depth=5, count=1000)
OPS = [("set_status", "frozen"), ("set_status", "queued"), ("set_counter", 999_999),
       ("increment_counter", None), ("set_counter", 109_999), ("increment_counter", None)]


def _open(engine: str, target: str):
    read_env_file()
    if engine == "postgres":
        from bench.db.postgres import PostgresStore
        return PostgresStore(PostgresSettings.from_env(), target=target)
    from bench.db.mongo import MongoStore
    return MongoStore(MongoSettings.from_env(), target=target)


class _Base:
    engine = ""

    @classmethod
    def setUpClass(cls):
        cls.targets = []
        if _unit_test_guard_active():       # first: never connect during guarded unit-test discovery
            raise unittest.SkipTest(GUARD_SKIP_REASON)
        if not ({cls.engine, "all"} & integration_mode()):      # unknown values raise -> error
            raise unittest.SkipTest(f"{cls.engine} integration tests not enabled; set BENCH_DB_TESTS={cls.engine}")
        # Explicitly enabled from here on: any exception is reported as an ERROR, never a skip.
        _require_driver(cls.engine)
        cls.tag = secrets.token_hex(4)
        try:
            cls.research_before = cls._research_snapshot()
            cls.store = cls._new(f"m2test_{cls.tag}")
            load_dataset(cls.store, CFG, batch_size=128)
        except BaseException as setup_exc:
            # unittest does not call tearDownClass when setUpClass fails, so clean up here.
            cleanup_errors = cls._cleanup()
            if cleanup_errors:
                # Both failures are reported: this error names the objects that could not be
                # dropped, and the original setup exception is chained as its direct cause.
                raise IntegrationCleanupError(
                    "setup failed AND could not drop integration-test objects: " + "; ".join(cleanup_errors)
                    + f" | original setup error: {type(setup_exc).__name__}: {setup_exc}") from setup_exc
            raise

    @classmethod
    def _new(cls, target):
        assert target.startswith("m2test_"), "integration tests must only create m2test_* objects"
        store = _open(cls.engine, target)
        cls.targets.append(store)
        return store

    @classmethod
    def _research_snapshot(cls):
        with _open(cls.engine, DEFAULT_DOCUMENTS) as s:   # read-only: state() only
            st = s.state()
            return (st.exists, st.count, st.metadata)

    @classmethod
    def _cleanup(cls):
        errors = []
        for s in getattr(cls, "targets", []):
            try:
                s.drop_target()
            except Exception as exc:  # keep cleaning the others, report afterwards
                errors.append(f"{s.target}: {type(exc).__name__}: {exc}")
            finally:
                s.close()
        cls.targets = []
        return errors

    @classmethod
    def tearDownClass(cls):
        errors = cls._cleanup()
        if errors:
            raise IntegrationCleanupError("could not drop integration-test objects: " + "; ".join(errors))

    # tests ----------------------------------------------------------------
    def test_research_target_untouched(self):
        self.assertEqual(self._research_snapshot(), self.research_before)

    def test_full_validation_passes(self):
        r = validate_store(self.store, CFG, batch_size=100)
        self.assertTrue(r["passed"], r["passed_parts"])
        self.assertEqual(r["content"]["checksums"]["full_actual"], r["content"]["checksums"]["full_expected"])
        self.assertTrue(r["indexes"]["primary_key_only"], r["indexes"]["inventory"])
        q = r["queries"]
        self.assertEqual(q["executed"], q["matched"])

    def test_refuses_reload_without_reset(self):
        with self.assertRaises(DatasetExistsError):
            load_dataset(self.store, CFG)

    def test_numeric_q3_boundaries(self):
        specs = [QuerySpec("q3", r, "boundary") for r in Q3_BOUNDARY_RANGES]
        truth = expected_ids(CFG, specs)
        for s in specs:
            self.assertEqual(self.store.query_ids(s, CFG.depth), truth[s.key], s.key)

    def test_reset_reloads_separate_target(self):
        s = self._new(f"m2test_{self.tag}_r")
        load_dataset(s, CFG, batch_size=500)
        meta = load_dataset(s, CFG, batch_size=1000, reset=True)
        self.assertEqual(meta["status"], "complete")
        self.assertEqual(s.count(), CFG.count)

    def test_updates_preserve_document_sizes(self):
        """Logical JSON and BSON sizes never change; the engine's per-document metric is also stable:
        PostgreSQL pg_column_size (stored JSONB value; 1 KB values are uncompressed inline) and
        MongoDB $bsonSize (logical uncompressed BSON, not on-disk storage)."""
        s = self._new(f"m2test_{self.tag}_u")
        load_dataset(s, CFG, batch_size=1000)
        expected_level = "stored_value" if self.engine == "postgres" else "logical_bson"
        for doc_id in (0, 1, 999):
            current = s.get_document(doc_id)
            metric0 = s.document_size_metric(doc_id)
            self.assertEqual(metric0.level, expected_level)
            self.assertFalse(metric0.is_on_disk_storage)
            bson0 = document_size(current)
            for op, value in OPS:
                with self.subTest(id=doc_id, op=op, value=value):
                    expected = apply_update(copy.deepcopy(current), CFG, op, value)   # M1 semantics
                    self.assertEqual(s.apply_update(doc_id, op, value, CFG), 1)
                    current = s.get_document(doc_id)
                    self.assertEqual(canonical_json(current), canonical_json(expected))
                    self.assertEqual(len(dumps(current).encode()), CFG.target_bytes)      # logical JSON
                    self.assertEqual(document_size(current), bson0)                       # logical BSON
                    self.assertEqual(s.document_size_metric(doc_id).bytes, metric0.bytes,
                                     f"{metric0.metric} ({metric0.level}) changed after {op}")
        r = validate_store(s, CFG, allow_updated=True, queries=False)
        self.assertTrue(r["passed"], r["passed_parts"])

    def test_storage_report_16kb(self):
        s = self._new(f"m2test_{self.tag}_s")
        load_dataset(s, CFG_16K, batch_size=200)
        r = inspect(s, CFG_16K)
        self.assertEqual(r["logical"]["json_bytes_total"], 1000 * 16384)
        if self.engine == "postgres":
            classes = r["value_storage_classes"]
            if "source" in classes:
                self.assertEqual(sum(v for k, v in classes.items() if k != "source"), 1000)
            self.assertIsNotNone(r["settings"]["default_toast_compression"])
        else:
            self.assertEqual(r["bson_logical"]["documents"], 1000)
            self.assertGreater(r["collection"]["storageSize"], 0)


class PostgresIntegration(_Base, unittest.TestCase):
    engine = "postgres"

    def test_bigint_ids(self):
        s = self.store.id_summary()
        self.assertEqual((s["count"], s["min"], s["max"], s["distinct"]), (1000, 0, 999, 1000))
        row = self.store._one("SELECT format_type(atttypid, atttypmod) FROM pg_attribute "
                              "WHERE attrelid = %s::regclass AND attname = 'id'", [self.store.target])
        self.assertEqual(row[0], "bigint")

    def test_expression_indexes_used_under_custom_and_generic_plans(self):
        """D3: the builder's Q1/Q2/Q3 path SQL must match the B-tree expression indexes (P3, P4, P5),
        one strategy at a time, under plan_cache_mode = force_custom_plan AND force_generic_plan.
        Index use is read from EXPLAIN (FORMAT JSON); nothing is forced except the plan-cache mode."""
        from psycopg import sql as psql

        cfg = load_config(size_kb=1, depth=3, count=20_000)
        s = self._new(f"m2test_{self.tag}_x")
        load_dataset(s, cfg, batch_size=2000)
        p = make_params(cfg)
        specs = {"q1": QuerySpec("q1", (p.q1[0],), "params"),
                 "q2": QuerySpec("q2", tuple(p.q2[0]), "params"),
                 "q3": QuerySpec("q3", tuple(p.q3[0]), "params")}
        for strategy, kinds in (("P3", ["q1"]), ("P4", ["q1", "q2"]), ("P5", ["q3"])):
            index = f"{s.target}_{strategy.lower()}"
            s._exec(pg_btree_index_ddl(s.target, index, strategy, cfg.depth))
            s._exec(f"ANALYZE {qident(s.target)}")
            try:
                for kind in kinds:
                    sql, params = pg_query(s.target, specs[kind], cfg.depth)
                    n = iter(range(1, 100))
                    stmt = re.sub(r"%s", lambda _: f"${next(n)}", sql)
                    for mode in ("force_custom_plan", "force_generic_plan"):
                        with self.subTest(strategy=strategy, query=kind, mode=mode):
                            with s.conn.transaction(), s.conn.cursor() as cur:
                                cur.execute(f"SET LOCAL max_parallel_workers_per_gather = 0")
                                cur.execute(f"SET LOCAL plan_cache_mode = {mode}")
                                cur.execute(f"PREPARE m2_d3 AS {stmt}")
                                try:
                                    cur.execute(psql.SQL("EXPLAIN (FORMAT JSON) EXECUTE m2_d3({})").format(
                                        psql.SQL(", ").join(psql.Literal(v) for v in params)))
                                    plan = cur.fetchone()[0][0]["Plan"]
                                finally:
                                    cur.execute("DEALLOCATE m2_d3")
                            nodes, stack = [], [plan]
                            while stack:
                                node = stack.pop()
                                nodes.append(node)
                                stack.extend(node.get("Plans", []))
                            used = {nd.get("Index Name") for nd in nodes if nd.get("Index Name")}
                            self.assertIn(index, used, f"plan nodes: {[nd['Node Type'] for nd in nodes]}")
                            self.assertNotIn("Seq Scan", [nd["Node Type"] for nd in nodes])
            finally:
                s._exec(f"DROP INDEX {qident(index)}")

    def test_containment_and_path_forms_agree(self):
        for spec in build_specs(CFG, include_boundaries=False, limit=5):
            if spec.kind == "q3":
                continue
            self.assertEqual(self.store.query_ids(spec, CFG.depth, "path"),
                             self.store.query_ids(spec, CFG.depth, "containment"))


class MongoIntegration(_Base, unittest.TestCase):
    engine = "mongo"

    def test_int64_ids(self):
        s = self.store.id_summary()
        self.assertEqual(s["int64_ids"], 1000)
        self.assertEqual((s["min"], s["max"]), (0, 999))

    def test_bson_logical_size_with_int64_id(self):
        body = self.store.get_document(5)
        self.assertEqual(self.store.bson_logical_size(5), document_size(body) + 13)   # logical, not on-disk


if __name__ == "__main__":
    unittest.main()
