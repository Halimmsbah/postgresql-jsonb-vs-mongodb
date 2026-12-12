import failclosed  # noqa: F401  (must stay first: installs the external-boundary guard)

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from bench.db.base import check_resettable, resettable, UnsafeResetError
from bench.e2e3 import design
from bench.e2e3.cli import run_continuation, run_stage, stop_reason
from bench.e2e3.runs import settle
from bench.e2e3.diskstats import parse, summarize
from bench.e2e3.sessions import PgSession, numeric_delta
from bench.generator import load_config
from bench.db.queries import QuerySpec


class Targets(unittest.TestCase):
    def test_only_e2_e3_names(self):
        self.assertEqual(design.target("e2", 16, 5), "e2_s16kb_d5")
        self.assertEqual(design.target("e3", 1, 1), "e3_s1kb_d1")
        self.assertEqual(design.target("e2", 1, 5, 200_000), "e2_s1kb_d5_n200k")
        self.assertEqual(design.target("e2", 1, 5, 20_000), "e2_s1kb_d5")
        for exp, bad in (("e2", "e1test_s1kb_d1"), ("e2", "m2test_d3_plan"), ("e3", "benchmark_documents"),
                         ("e2", "e3_s1kb_d1"), ("e3", "benchmark_metadata"), ("e4", "e4_x")):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                design.check_target(exp, bad)

    def test_reset_allowlist_extended_but_protected_kept(self):
        self.assertTrue(resettable("e2_s1kb_d1"))
        self.assertTrue(resettable("e3_s16kb_d5"))
        self.assertFalse(resettable("m2test_d3_plan"))
        with self.assertRaises(UnsafeResetError):
            check_resettable("m2test_d3_plan")
        with self.assertRaises(UnsafeResetError):
            check_resettable("e4_x")


class Grids(unittest.TestCase):
    def test_e2_plan_size_and_order(self):
        runs = design.e2_plan(5)
        self.assertEqual(len(runs), 5 * 6 * 7)
        self.assertEqual(len(design.e2_plan(5, scale_reps=3)), 5 * 4 * 7 + 3 * 2 * 7)
        scale = [r for r in runs if r["count"] == 200_000]
        self.assertEqual({(r["size_kb"], r["depth"]) for r in scale}, {(1, 1), (1, 5)})
        self.assertEqual([r["order"] for r in runs], list(range(1, len(runs) + 1)))
        self.assertEqual({r["strategy"] for r in runs}, set(design.STRATEGIES))
        reps = [r["rep"] for r in runs]
        self.assertEqual(reps, sorted(reps))                    # repetition-major
        first = [r for r in runs if r["rep"] == 1 and r["pair"] == "a"]
        self.assertEqual(first[0]["engine"], "postgres")
        second = [r for r in runs if r["rep"] == 2 and r["pair"] == "a"]
        self.assertEqual(second[0]["engine"], "mongo")
        self.assertFalse([r for r in runs if r["pair"] == "c" and r["engine"] == "mongo"])
        self.assertEqual(design.e2_plan(5), runs)               # deterministic

    def test_e3_plan_counts(self):
        runs = design.e3_plan(3, {(1, 1, 1000, "none"): 150_000})
        self.assertEqual(len(runs), 3 * 9 * 2 * 2 * 3)
        big = [r for r in runs if (r["size_kb"], r["depth"], r["batch"], r["index"]) == (1, 1, 1000, "none")]
        self.assertTrue(big and all(r["n_docs"] == 150_000 for r in big))     # same count for all methods
        self.assertEqual({r["n_docs"] for r in runs} - {150_000}, {20_000})

    def test_window_count(self):
        self.assertEqual(design.window_count(12.0), 20_000)
        self.assertEqual(design.window_count(2.0), 120_000)     # 20,000 * 10 / 2 * 1.2
        with self.assertRaises(ValueError):
            design.window_count(0)


class Indexes(unittest.TestCase):
    def test_pg_ddl_uses_query_expressions(self):
        self.assertIsNone(design.pg_index_ddl("e2_s1kb_d5", "P0", 5))
        a = design.pg_index_ddl("e2_s1kb_d5", "PA", 5)
        self.assertIn("""(doc #>> '{l2,l3,l4,l5,category}'::text[]) COLLATE "C\"""", a)
        self.assertIn('"e2_s1kb_d5__pa"', a)
        self.assertEqual(design.index_name("PB", "e2_s1kb_d5_n200k"), "e2_s1kb_d5_n200k__pb")
        self.assertTrue(design.is_bench_index("e2_s1kb_d5__pa", "e2_s1kb_d5"))
        self.assertFalse(design.is_bench_index("e2_s1kb_d1__pa", "e2_s1kb_d5"))
        self.assertEqual(design.pg_index_ddl("e2_s1kb_d1", "PB", 1).count("COLLATE"), 2)
        self.assertIn("USING gin (doc jsonb_path_ops)", design.pg_index_ddl("e2_s1kb_d1", "PC", 1))
        self.assertEqual(design.pg_form("PC"), "containment")
        self.assertEqual(design.pg_form("PA"), "path")

    def test_mongo_keys(self):
        self.assertIsNone(design.mongo_index_keys("M0", 1))
        self.assertEqual(design.mongo_index_keys("MB", 5), [("l2.l3.l4.l5.category", 1), ("l2.l3.l4.l5.region", 1)])

    def test_plan_parsers_and_assertion(self):
        pg = [{"Plan": {"Node Type": "Sort", "Plans": [{"Node Type": "Bitmap Heap Scan", "Plans": [
            {"Node Type": "Bitmap Index Scan", "Index Name": "e2_s1kb_d1__pc"}]}]}}]
        s = design.pg_plan_summary(pg)
        self.assertTrue(design.index_used("postgres", "PC", s, "e2_s1kb_d1"))
        self.assertFalse(design.index_used("postgres", "PA", s, "e2_s1kb_d1"))
        self.assertFalse(design.index_used("postgres", "P0", s, "e2_s1kb_d1"))
        seq = design.pg_plan_summary([{"Plan": {"Node Type": "Seq Scan"}}])
        self.assertTrue(design.index_used("postgres", "P0", seq, "e2_s1kb_d1"))
        sbe = {"queryPlanner": {"winningPlan": {"queryPlan": {"stage": "SORT", "inputStage": {
            "stage": "FETCH", "inputStage": {"stage": "IXSCAN", "indexName": "e2_s1kb_d1__mb"}}}}},
            "executionStats": {"nReturned": 1, "totalKeysExamined": 1, "totalDocsExamined": 1}}
        m = design.mongo_plan_summary(sbe)
        self.assertEqual(m["indexes"], ["e2_s1kb_d1__mb"])
        self.assertTrue(design.index_used("mongo", "MB", m, "e2_s1kb_d1"))
        coll = design.mongo_plan_summary({"queryPlanner": {"winningPlan": {"stage": "SORT", "inputStage": {
            "stage": "COLLSCAN"}}}})
        self.assertTrue(design.index_used("mongo", "M0", coll, "e2_s1kb_d1"))
        self.assertFalse(design.index_used("mongo", "M0", m, "e2_s1kb_d1"))
        idwalk = {"stages": ["FETCH", "IXSCAN"], "indexes": ["_id_"], "totalDocsExamined": 20000,
                  "collection_count": 20000}
        self.assertTrue(design.index_used("mongo", "M0", idwalk, "e2_s1kb_d1"))
        self.assertFalse(design.index_used("mongo", "M0", {**idwalk, "totalDocsExamined": 20}, "e2_s1kb_d1"))


def fake_pg(wal_timing="on"):
    """MagicMock connection answering SHOW with the approved values."""
    values = {"synchronous_commit": "on", "fsync": "on", "full_page_writes": "on",
              "max_parallel_workers_per_gather": "0", "track_wal_io_timing": wal_timing}
    conn = mock.MagicMock(autocommit=True)

    def execute(sql, *a, **k):
        r = mock.MagicMock()
        if sql.startswith("SHOW "):
            r.fetchone.return_value = [values.get(sql[5:].strip(), "x")]
        return r
    conn.execute.side_effect = execute
    return conn


class Sessions(unittest.TestCase):
    def _pg(self):
        conn = fake_pg()
        return PgSession(settings=None, target="e2_s1kb_d1", experiment="e2", conn=conn), conn

    def test_rejects_foreign_targets(self):
        conn = mock.MagicMock(autocommit=True)
        with self.assertRaises(ValueError):
            PgSession(settings=None, target="e1test_s1kb_d1", experiment="e2", conn=conn)

    def test_query_request_returns_id_and_doc(self):
        s, _ = self._pg()
        sql, params = s.query_request(QuerySpec("q2", ("c0001", "r01"), "params"), 1, "path")
        self.assertTrue(sql.startswith('SELECT id, doc FROM "e2_s1kb_d1" WHERE '))
        self.assertEqual(params, ("c0001", "r01"))
        sql, params = s.query_request(QuerySpec("q1", ("c0001",), "params"), 1, "containment")
        self.assertIn("doc @> %s::jsonb", sql)

    def test_generic_plan_placeholders(self):
        s, conn = self._pg()
        result = mock.MagicMock()
        result.fetchone.return_value = [[{"Plan": {"Node Type": "Index Scan", "Index Name": "e2idx_pb"}}]]
        conn.execute.side_effect = None
        conn.execute.return_value = result
        out = s.explain_generic(("SELECT id, doc FROM t WHERE a = %s AND b = %s ORDER BY id", ("x", "y")))
        sent = conn.execute.call_args[0][0]
        self.assertIn("GENERIC_PLAN", sent)
        self.assertIn("a = $1 AND b = $2", sent)
        self.assertEqual(out["indexes"], ["e2idx_pb"])

    def test_insert_sql(self):
        s, _ = self._pg()
        self.assertEqual(s.insert_sql(3).count("(%s,%s::jsonb)"), 3)

    def test_wal_timing_required(self):
        with self.assertRaisesRegex(Exception, "track_wal_io_timing"):
            PgSession(settings=None, target="e2_s1kb_d1", experiment="e2", conn=fake_pg("off"))

    def test_numeric_delta(self):
        a = {"wal": {"wal_bytes": 10, "stats_reset": "x"}, "io": [{"writes": 1}], "flag": True}
        b = {"wal": {"wal_bytes": 25, "stats_reset": "y"}, "io": [{"writes": 4}], "flag": False}
        self.assertEqual(numeric_delta(a, b), {"wal": {"wal_bytes": 15}, "io": [{"writes": 3}]})


class Disk(unittest.TestCase):
    def test_parse_and_summarize(self):
        t1 = "8 48 sdd 100 0 800 50 200 0 1600 400 0 1000 1500 0 0 0 0\n1 0 ram0 0 0 0 0 0 0 0 0 0 0 0\n"
        t2 = "8 48 sdd 110 0 880 60 300 0 2400 600 0 1500 1700 0 0 0 0\n"
        p1, p2 = parse(t1), parse(t2)
        self.assertEqual(list(p1), ["sdd"])
        rows = [["100.0", "sdd", *p1["sdd"]], ["102.0", "sdd", *p2["sdd"]]]
        s = summarize([[str(x) for x in r] for r in rows], 100.0, 102.0)["sdd"]
        self.assertAlmostEqual(s["w_s"], 50.0)
        self.assertAlmostEqual(s["wkB_s"], 200.0)
        self.assertAlmostEqual(s["w_await_ms"], 2.0)
        self.assertAlmostEqual(s["util_pct"], 25.0)


class Stage(unittest.TestCase):
    def test_stop_conditions(self):
        run = {"strategy": "PA"}
        self.assertIn("index-use", stop_reason("e2", run, {"status": "invalid_plan"}, 1, 100, 10, 100))
        self.assertIsNone(stop_reason("e2", {"strategy": "P0"}, {"status": "invalid_plan"}, 1, 100, 10, 100))
        self.assertIn("5 %", stop_reason("e3", {}, {"status": "rejected"}, 6, 100, 10, 100))
        self.assertIsNone(stop_reason("e3", {}, {"status": "rejected"}, 5, 100, 10, 100))
        self.assertIn("estimate", stop_reason("e3", {}, {"status": "accepted"}, 0, 100, 151, 100))
        self.assertIn("below 5 GB", stop_reason("e3", {}, {"status": "accepted"}, 0, 100, 1, 100,
                                                {"/mnt/c": 4 * 1024 ** 3, "/": 10 ** 12}))
        self.assertIsNone(stop_reason("e3", {}, {"status": "accepted"}, 0, 100, 1, 100, {"/mnt/c": 6 * 1024 ** 3}))
        self.assertEqual(stop_reason("e2", {"strategy": "PA"}, {"status": "aborted",
                         "abort_reason": "UncommittedCodeError: x"}, 0, 100, 1, 100), "uncommitted code")

    def test_low_disk_stops_before_first_run(self):
        calls = []
        with tempfile.TemporaryDirectory(dir=failclosed.tmp_root()) as d:
            rep = run_stage("e3", [{"order": 1}], 3600, log_dir=Path(d), execute=lambda r, **k: calls.append(r),
                            free_fn=lambda: {"/mnt/c": 1}, logs_fn=lambda: {})
        self.assertTrue(rep["stopped"])
        self.assertEqual(calls, [])

    def test_run_stage_stops_and_reports(self):
        calls = []

        def fake(run, **kw):
            calls.append(run)
            status = "invalid_plan" if run["order"] == 2 else "accepted"
            return Path("/nonexistent") / str(run["order"]), {"status": status, "run_id": str(run["order"])}
        runs = [{"order": i, "strategy": "PA"} for i in range(1, 6)]
        with tempfile.TemporaryDirectory(dir=failclosed.tmp_root()) as d:
            rep = run_stage("e2", runs, 3600, log_dir=Path(d), execute=fake, free_fn=lambda: {"/": 10 ** 12},
                            logs_fn=lambda: {})
            self.assertTrue(rep["stopped"])
            self.assertEqual(rep["completed"], 2)
            self.assertEqual(len(calls), 2)
            self.assertTrue(list(Path(d).glob("*_report.json")))


class Config(unittest.TestCase):
    def test_e3_counts_beyond_default(self):
        cfg = load_config(size_kb=1, depth=1, count=150_000, seed=42)
        self.assertEqual(cfg.count, 150_000)


class Continuation(unittest.TestCase):
    def _plan(self, n):
        return [{"order": i, "rep": 1, "method": "pg_copy"} for i in range(1, n + 1)]

    def _run(self, plan, prior, outcome):
        calls = []

        def fake(run, **kw):
            calls.append(dict(run))
            st = outcome(run)
            return Path("/nonexistent") / str(run["order"]), {"status": st, "failures": [] if st == "accepted" else ["x"]}
        with tempfile.TemporaryDirectory(dir=failclosed.tmp_root()) as d:
            rep = run_continuation(plan, prior, 3600, log_dir=Path(d), execute=fake,
                                   free_fn=lambda: {"/": 10 ** 12}, logs_fn=lambda: {})
        return rep, calls

    def test_resume_then_one_retry_each(self):
        plan = self._plan(40)
        prior = [{"order": i, "run": plan[i - 1], "status": "rejected" if i in (2, 5) else "accepted"}
                 for i in range(1, 11)]
        rep, calls = self._run(plan, prior, lambda r: "rejected" if r["order"] in (15, 5) and not
                               (r.get("retry") and r["order"] == 15) else "accepted")
        main = [c["order"] for c in calls if not c.get("retry")]
        retry = [c["order"] for c in calls if c.get("retry")]
        self.assertEqual(main, list(range(11, 41)))
        self.assertEqual(retry, [2, 5, 15])                      # one retry each, plan order
        self.assertEqual(rep["failed_after_retry"], 1)           # order 5 failed twice
        self.assertEqual(rep["missing_orders"], [5])
        self.assertFalse(rep["stopped"])

    def test_stop_counts_only_failed_retries(self):
        plan = self._plan(40)                                    # 5 % of 40 = 2
        rep, calls = self._run(plan, [], lambda r: "rejected" if r["order"] <= 10 else "accepted")
        self.assertEqual(len([c for c in calls if not c.get("retry")]), 40)   # no stop during the main pass
        self.assertTrue(rep["stopped"])
        self.assertEqual(rep["failed_after_retry"], 3)

    def test_prior_must_match_plan(self):
        plan = self._plan(5)
        with self.assertRaises(ValueError):
            self._run(plan, [{"order": 1, "run": {"order": 1, "rep": 2}, "status": "accepted"}], lambda r: "accepted")

    def test_settle(self):
        seq = iter([(5_000, 10), (5_100, 12), (5_100, 12), (5_101, 12), (5_101, 12)])
        t = [0.0]

        def sleep(s):
            t[0] += s
        out = settle(sample=lambda: next(seq), sleep=sleep, clock=lambda: t[0], mem_tol=50)
        self.assertTrue(out["settled"])
        self.assertEqual(out["waited_s"], 15.0)
        out = settle(sample=lambda: (0, int(t[0])), sleep=sleep, clock=lambda: t[0], max_s=60)
        self.assertFalse(out["settled"])
        self.assertLessEqual(out["waited_s"], 65)


if __name__ == "__main__":
    unittest.main()
