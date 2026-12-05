"""Opt-in E1 integration tests against the local DBResearch containers (no container management).

    BENCH_E1_TESTS=postgres python -m unittest tests.test_e1_integration -v   (only PostgreSQL running)
    BENCH_E1_TESTS=mongo    python -m unittest tests.test_e1_integration -v   (only MongoDB running)

Optional: BENCH_E1_ATTEST_DOCKER_DESKTOP_CLOSED=1 if tasklist.exe interop is unavailable.
Under the fail-closed unit-test guard (tests/failclosed.py) the classes are always skipped first,
whatever BENCH_E1_TESTS says. Policy (same as M2): unset or naming the other engine -> skipped; once enabled, every problem
(unknown value, missing driver, environment check, connection, setup) is an ERROR, never a skip.
Before any database connection the class verifies the DBResearch Docker identity, that
Docker Desktop is closed (or attested) and that exactly the selected engine runs; a failure is an
ERROR and nothing touches a database. They load only the E1 target e1test_s1kb_d1 (1,000
documents; plus its row/document in benchmark_metadata) and read, never modify,
benchmark_documents and m2test_d3_plan. They run tiny validation pilots; no timing they
produce is a result.
"""
from __future__ import annotations

import copy
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from bench.db.connections import read_env_file  # noqa: E402
from bench.generator import load_config, make_doc  # noqa: E402

VALID = {"postgres", "mongo", "all"}
CFG = load_config(size_kb=1, depth=1, count=1000)
PROTECTED = ("benchmark_documents", "m2test_d3_plan")


GUARD_SKIP_REASON = ("E1 integration tests never run under the fail-closed unit-test guard (tests/failclosed.py "
                     "is installed: unit-test discovery or a unit-test module in this run); run them only through "
                     "the separate authorised procedure: BENCH_E1_TESTS=<engine> python -m unittest tests.test_e1_integration -v (approved, one engine running)")


def _unit_test_guard_active() -> bool:
    """True when the fail-closed unit-test guard is installed in this process (or inherited by it).
    Checked before the opt-in variable, so BENCH_DB_TESTS / BENCH_E1_TESTS cannot bypass it."""
    core = sys.modules.get("failclosed_core")
    return bool(getattr(core, "INSTALLED", False)) or os.environ.get("BENCH_FAILCLOSED") == "1"


def e1_mode(environ=None) -> set[str]:
    environ = os.environ if environ is None else environ
    tokens = {t.strip() for t in environ.get("BENCH_E1_TESTS", "").lower().split(",") if t.strip()}
    if tokens - VALID:
        raise ValueError(f"BENCH_E1_TESTS has unknown value(s) {sorted(tokens - VALID)}")
    return tokens


class _Base:
    engine = ""

    @classmethod
    def setUpClass(cls):
        if _unit_test_guard_active():       # first: never touch Docker or a database during unit-test discovery
            raise unittest.SkipTest(GUARD_SKIP_REASON)
        if not ({cls.engine, "all"} & e1_mode()):
            raise unittest.SkipTest(f"{cls.engine} E1 integration tests not enabled; set BENCH_E1_TESTS={cls.engine}")
        __import__("psycopg" if cls.engine == "postgres" else "pymongo")   # missing driver -> error
        read_env_file()
        cls.attest = os.environ.get("BENCH_E1_ATTEST_DOCKER_DESKTOP_CLOSED") == "1"
        # Environment gate BEFORE any database connection or write: positive DBResearch identity,
        # Docker Desktop closed (verified or attested), exactly this engine running. Any failure
        # raises (ERROR), so no test below touches a database.
        from bench.e1.environment import Docker, confirm_exclusive, docker_desktop_status, verify_identity
        docker = Docker()
        cls.environment = {"identity": verify_identity(docker),
                           "docker_desktop": docker_desktop_status(cls.attest),
                           "exclusive": confirm_exclusive(cls.engine, docker)}
        cls.tmp = tempfile.TemporaryDirectory()
        cls.protected_before = cls._protected_snapshot()

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    @classmethod
    def _protected_snapshot(cls):
        """Existence, row count and load metadata of the protected objects (read-only: the M2
        store constructors never create or reset anything)."""
        out = {}
        for name in PROTECTED:
            if cls.engine == "postgres":
                from bench.db.connections import PostgresSettings
                from bench.db.postgres import PostgresStore
                store = PostgresStore(PostgresSettings.from_env(), target=name)
            else:
                from bench.db.connections import MongoSettings
                from bench.db.mongo import MongoStore
                store = MongoStore(MongoSettings.from_env(), target=name)
            try:
                st = store.state()
                out[name] = (st.exists, st.count, st.metadata)
            finally:
                store.close()
        return out

    def _run(self, workload, mode, n=200):
        from bench.e1.orchestrate import execute_run
        return execute_run(engine=self.engine, cfg=CFG, workload=workload, rep=1, n_measured=n,
                           n_warmup=1000, kind="validation", warmup_mode=mode, manage_containers=False,
                           attest_docker_desktop_closed=self.attest, results_base=Path(self.tmp.name),
                           extra={"purpose": "integration test"})

    def _assert_ok(self, rec):
        self.assertIn(rec["status"], ("accepted", "flagged"), rec.get("abort_reason") or rec.get("failures"))
        self.assertEqual(rec["failures"], [])
        for key in ("updates", "sampled_reads", "final_state"):
            self.assertTrue(rec["post_checks"][key]["passed"], key)
        self.assertTrue(rec["post_checks"]["transaction_idle"])
        self.assertTrue(rec["dataset_validation"]["passed"])
        ps = rec["physical_summary"]
        self.assertEqual(sorted(ps["points"]), ["after", "after_load", "after_warmup", "before"])
        if self.engine == "postgres":
            self.assertIn("overlapped_measurement", ps["autovacuum"])
            self.assertIsInstance(ps["points"]["after"]["n_dead_tup"], int)
            self.assertIsInstance(ps["points"]["after"]["toast_total_bytes"], int)
        else:
            self.assertIsInstance(ps["points"]["after"]["storageSize"], int)
        if self.engine == "postgres":
            self.assertEqual(rec["engine_settings"]["verified"],
                             {"synchronous_commit": "on", "fsync": "on", "full_page_writes": "on",
                              "max_parallel_workers_per_gather": "0"})
        else:
            self.assertEqual(rec["engine_settings"]["write_concern"], {"w": 1, "j": True})
            self.assertEqual(rec["dataset_validation"]["load"]["write_concern"], {"w": 1, "j": True})

    def test_workload_a_restore(self):
        folder, rec = self._run("A", "restore")
        self._assert_ok(rec)
        self.assertTrue(rec["warmup_state"]["passed"])
        self.assertTrue((folder / "SHA256SUMS").exists())

    def test_workload_b_reload_control(self):
        folder, rec = self._run("B", "reload")
        self._assert_ok(rec)
        self.assertEqual(rec["warmup_state"]["mode"], "reload")

    def test_workload_c(self):
        folder, rec = self._run("C", "restore")
        self._assert_ok(rec)
        self.assertEqual(rec["statistics"]["updates"], 0)

    def test_session_semantics(self):
        from bench.e1.orchestrate import open_session, open_store, reload_and_validate
        from bench.e1.schedule import Op
        from bench.e1.targets import e1_target
        target = e1_target(CFG.size_kb, CFG.depth)
        store = open_store(self.engine, target)
        try:
            reload_and_validate(store, CFG)
            s = open_session(self.engine, target)
            try:
                doc = s.read(s.prepare(Op(0, "read", 5, None, None), CFG))
                self.assertNotIn("_id", doc)                  # body only, for both engines
                self.assertNotIn("id", doc)
                self.assertEqual(doc, make_doc(5, CFG))
                self.assertEqual(s.update(s.prepare(Op(1, "update", 5, "set_status", "frozen"), CFG)), 1)
                self.assertEqual(s.read(s.prepare(Op(2, "read", 5, None, None), CFG))["status"], "frozen")
                self.assertTrue(s.transaction_idle())
            finally:
                s.close()
        finally:
            store.close()

    def test_protected_objects_untouched(self):
        self._run("C", "restore")
        self.assertEqual(self._protected_snapshot(), self.protected_before)


class PostgresE1Integration(_Base, unittest.TestCase):
    engine = "postgres"


class MongoE1Integration(_Base, unittest.TestCase):
    engine = "mongo"


if __name__ == "__main__":
    unittest.main()
