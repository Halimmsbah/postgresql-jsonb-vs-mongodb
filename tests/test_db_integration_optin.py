"""Unit tests (no database): the opt-in integration suite fails loudly once explicitly enabled.

The integration classes are run in-process with their database factory and driver
check patched. Not enabled -> skipped. Enabled -> connection, authentication,
configuration, driver and setup failures are ERRORS, never skips.
"""
from __future__ import annotations

import io
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/failclosed.py
import failclosed  # noqa: E402,F401  fail-closed boundary guard: must precede every application import
sys.path.insert(0, str(Path(__file__).resolve().parent))  # m2_fakes, test_db_integration

import test_db_integration as integ  # noqa: E402
from m2_fakes import FakeStore  # noqa: E402

from bench.db.connections import ConfigError  # noqa: E402


def run_class(cls) -> unittest.TestResult:
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(cls)
    return unittest.TextTestRunner(stream=io.StringIO(), verbosity=0).run(suite)


def env(value):
    """Patch BENCH_DB_TESTS (None = unset)."""
    patched = {k: v for k, v in os.environ.items() if k != "BENCH_DB_TESTS"}
    if value is not None:
        patched["BENCH_DB_TESTS"] = value
    return mock.patch.dict(os.environ, patched, clear=True)


def failing_open(exc):
    def _open(engine, target):
        raise exc
    return _open


class TestIntegrationMode(unittest.TestCase):
    def test_parsing(self):
        self.assertEqual(integ.integration_mode({}), set())
        self.assertEqual(integ.integration_mode({"BENCH_DB_TESTS": " Postgres , mongo "}), {"postgres", "mongo"})
        self.assertEqual(integ.integration_mode({"BENCH_DB_TESTS": "all"}), {"all"})

    def test_unknown_value_raises(self):
        with self.assertRaises(ValueError):
            integ.integration_mode({"BENCH_DB_TESTS": "postgress"})

    def test_missing_driver_is_an_error(self):
        with mock.patch.dict(sys.modules, {"psycopg": None, "pymongo": None}):
            for engine in ("postgres", "mongo"):
                with self.assertRaises(RuntimeError) as cm:
                    integ._require_driver(engine)
                self.assertIn("virtual environment", str(cm.exception))


class TestOptInBehaviour(unittest.TestCase):
    """Behaviour of the opt-in policy itself. The fail-closed guard skip is patched away here (and only
    here) so the policy can be exercised. _open (also used by _research_snapshot) defaults to a stand-in
    that records the call and fails closed, so no test in this class can reach a real store."""

    def setUp(self):
        self.open_calls = []

        def unexpected_open(engine, target):
            self.open_calls.append((engine, target))
            raise failclosed.FailClosed(f"unit test reached the real integ._open({engine!r}, {target!r})")

        for target, value in (("_unit_test_guard_active", lambda: False), ("_open", unexpected_open)):
            patcher = mock.patch.object(integ, target, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def assertErrorNotSkip(self, result, text):
        self.assertEqual(len(result.skipped), 0, result.skipped)
        self.assertGreaterEqual(len(result.errors), 1)
        self.assertTrue(any(text in tb for _, tb in result.errors), [tb[-300:] for _, tb in result.errors])
        self.assertFalse(result.wasSuccessful())

    def test_not_enabled_is_skipped(self):
        with env(None):
            for cls in (integ.PostgresIntegration, integ.MongoIntegration):
                r = run_class(cls)
                self.assertEqual(len(r.skipped), 1)
                self.assertEqual(len(r.errors), 0)
                self.assertIn("not enabled", r.skipped[0][1])
        self.assertEqual(self.open_calls, [])

    def test_other_engine_only_is_skipped(self):
        with env("mongo"), mock.patch.object(integ, "_require_driver"), \
                mock.patch.object(integ, "_open", failing_open(ConnectionError("refused"))):
            r_pg = run_class(integ.PostgresIntegration)
            r_mg = run_class(integ.MongoIntegration)
        self.assertEqual(len(r_pg.skipped), 1)
        self.assertErrorNotSkip(r_mg, "ConnectionError")

    def test_connection_failure_is_an_error(self):
        for mode, cls in (("postgres", integ.PostgresIntegration), ("mongo", integ.MongoIntegration),
                          ("all", integ.PostgresIntegration)):
            with self.subTest(mode=mode), env(mode), mock.patch.object(integ, "_require_driver"), \
                    mock.patch.object(integ, "_open", failing_open(ConnectionError("connection refused"))):
                self.assertErrorNotSkip(run_class(cls), "connection refused")

    def test_authentication_failure_is_an_error(self):
        with env("mongo"), mock.patch.object(integ, "_require_driver"), \
                mock.patch.object(integ, "_open", failing_open(ConnectionError("Authentication failed"))):
            self.assertErrorNotSkip(run_class(integ.MongoIntegration), "Authentication failed")

    def test_missing_credentials_is_an_error(self):
        with env("postgres"), mock.patch.object(integ, "_require_driver"), \
                mock.patch.object(integ, "_open", failing_open(ConfigError("missing environment variables: POSTGRES_USER"))):
            self.assertErrorNotSkip(run_class(integ.PostgresIntegration), "POSTGRES_USER")

    def test_missing_driver_after_opt_in_is_an_error(self):
        with env("postgres"), mock.patch.dict(sys.modules, {"psycopg": None}):
            self.assertErrorNotSkip(run_class(integ.PostgresIntegration), "virtual environment")
        self.assertEqual(self.open_calls, [])

    def test_unknown_mode_is_an_error_for_both_classes(self):
        with env("postgress"):
            for cls in (integ.PostgresIntegration, integ.MongoIntegration):
                self.assertErrorNotSkip(run_class(cls), "unknown value")
        self.assertEqual(self.open_calls, [])

    def test_setup_load_failure_is_an_error_and_cleans_up(self):
        created = []

        def fake_open(engine, target):
            s = FakeStore(target=target, engine=engine, fail_on_batch=0 if target.startswith("m2test_") else None)
            created.append(s)
            return s

        with env("postgres"), mock.patch.object(integ, "_require_driver"), mock.patch.object(integ, "_open", fake_open):
            r = run_class(integ.PostgresIntegration)
        self.assertErrorNotSkip(r, "simulated driver failure")
        test_stores = [s for s in created if s.target.startswith("m2test_")]
        self.assertEqual(len(test_stores), 1)
        self.assertEqual(test_stores[0].dropped, 1)       # dropped although setUpClass failed
        self.assertTrue(all(s.closed for s in created))
        research = [s for s in created if s.target == "benchmark_documents"]
        self.assertTrue(research and all(s.dropped == 0 for s in research))  # never reset

    def test_setup_failure_plus_cleanup_failure_reports_both(self):
        """Load fails after an m2test_* object exists, then dropping it fails too:
        one ERROR naming the object, with the setup exception chained as its cause."""
        created = []

        class UndroppableFakeStore(FakeStore):
            def drop_target(self):
                raise PermissionError(f"simulated drop failure for {self.target}")

        def fake_open(engine, target):
            if target.startswith("m2test_"):
                s = UndroppableFakeStore(target=target, engine=engine, fail_on_batch=0)
            else:
                s = FakeStore(target=target, engine=engine)
            created.append(s)
            return s

        with env("mongo"), mock.patch.object(integ, "_require_driver"), mock.patch.object(integ, "_open", fake_open):
            r = run_class(integ.MongoIntegration)

        self.assertEqual(len(r.skipped), 0, r.skipped)          # never a skip
        self.assertEqual(len(r.errors), 1)
        self.assertFalse(r.wasSuccessful())
        test, tb = r.errors[0]
        self.assertIn("setUpClass", str(test))
        test_stores = [s for s in created if s.target.startswith("m2test_")]
        self.assertEqual(len(test_stores), 1)
        name = test_stores[0].target
        self.assertTrue(test_stores[0].closed)
        # cleanup failure: error type, object name, cleanup exception
        self.assertIn("IntegrationCleanupError", tb)
        self.assertIn(f"could not drop integration-test objects: {name}", tb)
        self.assertIn("PermissionError: simulated drop failure", tb)
        # setup failure preserved: in the message and as the chained cause with its own traceback
        self.assertIn("original setup error: RuntimeError: simulated driver failure", tb)
        self.assertIn("The above exception was the direct cause of the following exception", tb)
        self.assertLess(tb.index("RuntimeError: simulated driver failure"), tb.index("IntegrationCleanupError"))
        # the research target was only read, never dropped
        self.assertTrue(all(s.dropped == 0 for s in created if s.target == "benchmark_documents"))

    def test_teardown_cleanup_failure_is_an_error(self):
        class UndroppableFakeStore(FakeStore):
            def drop_target(self):
                raise PermissionError(f"simulated drop failure for {self.target}")

        def fake_open(engine, target):
            cls = UndroppableFakeStore if target.startswith("m2test_") else FakeStore
            return cls(target=target, engine=engine)

        class P(integ.PostgresIntegration):   # subclass: class state of the real class stays untouched
            pass

        with env("postgres"), mock.patch.object(integ, "_require_driver"), mock.patch.object(integ, "_open", fake_open):
            P.setUpClass()                    # setup succeeds
            with self.assertRaises(integ.IntegrationCleanupError) as cm:
                P.tearDownClass()             # but the m2test_* object cannot be dropped
        self.assertIn("could not drop integration-test objects: m2test_", str(cm.exception))
        self.assertIn("PermissionError: simulated drop failure", str(cm.exception))


if __name__ == "__main__":
    unittest.main()
