"""Q9 recording: physical diagnostics (PostgreSQL dead tuples / autovacuum / TOAST, MongoDB
WiredTiger) and their per-run summary. No database needed."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/failclosed.py
import failclosed  # noqa: E402,F401  fail-closed boundary guard: must precede every application import

from bench.db.connections import PostgresSettings  # noqa: E402
from bench.e1 import sessions as S  # noqa: E402
from bench.e1.orchestrate import DIAGNOSTIC_POINTS, physical_summary  # noqa: E402

ENV = {"POSTGRES_USER": "u", "POSTGRES_PASSWORD": "p", "POSTGRES_DB": "benchmark"}
GOOD = {"synchronous_commit": "on", "fsync": "on", "full_page_writes": "on", "max_parallel_workers_per_gather": "0"}


def pg_conn(vacuum_phases=(), fail_sizes=False):
    conn = mock.MagicMock()
    conn.autocommit = True

    def execute(sql, params=None):
        cur = mock.MagicMock()
        if sql.startswith("SHOW "):
            cur.fetchone.return_value = (GOOD.get(sql[5:], "x"),)
        elif "pg_stat_user_tables" in sql:
            cur.fetchone.return_value = (20000, 5239, 20000, 6272, 2301, 1, 0, 1, 0, None, 1.0)
        elif "pg_relation_size" in sql:
            if fail_sizes:
                raise RuntimeError("boom")
            cur.fetchone.return_value = (32792576, 32833536, 688128, 33521664, 40960)
        elif "pg_stat_checkpointer" in sql:
            cur.fetchone.return_value = (3, 7)
        elif "current_setting('autovacuum')" in sql:
            cur.fetchone.return_value = ("on", "50", "0.2", "1min")
        elif "pg_stat_progress_vacuum" in sql:
            cur.fetchall.return_value = [(p,) for p in vacuum_phases]
        return cur
    conn.execute.side_effect = execute
    return conn


class TestPgDiagnostics(unittest.TestCase):
    def _s(self, **kw):
        return S.PgE1Session(PostgresSettings.from_env(ENV), "e1test_s1kb_d3", conn=pg_conn(**kw))

    def test_records_dead_tuples_autovacuum_toast_and_progress(self):
        d = self._s(vacuum_phases=("scanning heap",)).diagnostics()
        self.assertEqual(d["table_stats"]["n_dead_tup"], 5239)
        self.assertEqual(d["table_stats"]["autovacuum_count"], 0)
        self.assertIn("last_autovacuum_epoch", d["table_stats"])
        self.assertEqual(d["sizes"]["toast_total_bytes"], 40960)
        self.assertEqual(d["autovacuum_settings"]["vacuum_threshold"], "50")
        self.assertEqual(d["vacuum_in_progress"], ["scanning heap"])
        self.assertIn("taken_at_epoch", d)

    def test_query_error_is_recorded_not_raised(self):
        d = self._s(fail_sizes=True).diagnostics()
        self.assertEqual(d["sizes"], {"error": "RuntimeError"})
        self.assertEqual(d["table_stats"]["n_dead_tup"], 5239)


def pg_point(av=0, last=None, running=None, dead=0):
    return {"table_stats": {"n_dead_tup": dead, "n_tup_upd": 0, "n_tup_hot_upd": 0, "autovacuum_count": av,
                            "autoanalyze_count": 0, "last_autovacuum_epoch": last},
            "sizes": {"total_bytes": 1, "toast_total_bytes": 2, "heap_main_bytes": 3, "indexes_bytes": 4},
            "vacuum_in_progress": running or []}


class TestSummary(unittest.TestCase):
    W = (1000.0, 1100.0)

    def _rec(self, before, after):
        return {"diagnostics_after_load": pg_point(), "diagnostics_after_warmup": pg_point(dead=900),
                "diagnostics_before": before, "diagnostics_after": after}

    def test_all_four_points(self):
        s = physical_summary("postgres", self._rec(pg_point(), pg_point()), self.W)
        self.assertEqual(sorted(s["points"]), sorted(p.replace("diagnostics_", "") for p in DIAGNOSTIC_POINTS))
        self.assertEqual(s["points"]["after_warmup"]["n_dead_tup"], 900)
        self.assertFalse(s["autovacuum"]["overlapped_measurement"])

    def test_autovacuum_overlap_detection(self):
        cases = {"count delta": (pg_point(av=0), pg_point(av=1)),
                 "finished inside window": (pg_point(), pg_point(last=1050.0)),
                 "running at start": (pg_point(running=["scanning heap"]), pg_point()),
                 "running at end": (pg_point(), pg_point(running=["vacuuming indexes"]))}
        for name, (b, a) in cases.items():
            with self.subTest(case=name):
                self.assertTrue(physical_summary("postgres", self._rec(b, a), self.W)["autovacuum"]["overlapped_measurement"])
        outside = physical_summary("postgres", self._rec(pg_point(), pg_point(last=900.0)), self.W)
        self.assertFalse(outside["autovacuum"]["overlapped_measurement"])

    def test_mongo_wiredtiger(self):
        def pt(ck, hs):
            return {"wiredtiger_checkpoints": ck, "collection": {"storageSize": 10, "freeStorageSize": 1, "size": 9,
                                                                  "totalIndexSize": 2},
                    "cache": {"bytes currently in the cache": 5, "history store table on-disk size": hs}}
        rec = {"diagnostics_after_load": pt(1, 0), "diagnostics_after_warmup": pt(2, 4096),
               "diagnostics_before": pt(2, 4096), "diagnostics_after": pt(4, 8192)}
        s = physical_summary("mongo", rec, self.W)
        self.assertEqual(s["checkpoints_during_measurement"], 2)
        self.assertEqual(s["points"]["after"]["history_store"], {"history store table on-disk size": 8192})

    def test_missing_points_do_not_crash(self):
        s = physical_summary("postgres", {}, None)
        self.assertIsNone(s["autovacuum"]["count_delta_during_measurement"])
        self.assertEqual(physical_summary("mongo", {}, None)["checkpoints_during_measurement"], None)


if __name__ == "__main__":
    unittest.main()
