"""M2 unit tests: CLI behaviour that needs no database (compare, error handling, secrets)."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/failclosed.py
import failclosed  # noqa: E402,F401  fail-closed boundary guard: must precede every application import
sys.path.insert(0, str(Path(__file__).resolve().parent))  # m2_fakes

from m2_fakes import FakeStore  # noqa: E402

from bench.db.equivalence import validate_store  # noqa: E402
from bench.db.loader import load_dataset  # noqa: E402
from bench.generator import load_config  # noqa: E402

CFG = load_config(size_kb=1, depth=1, count=1000)


def run(*args, env=None):
    """bench.db CLI in a guarded child: no inherited credentials, BENCH_* opt-ins or Docker access; the
    guard is installed in the child, database ports are unreachable and only `env` adds dummy values."""
    return subprocess.run([sys.executable, "-m", "bench.db", *args], cwd=ROOT, capture_output=True,
                          text=True, timeout=300, env=failclosed.child_env(env))


class TestCli(unittest.TestCase):
    def test_compare_reports(self):
        reports = []
        for engine in ("postgres", "mongo"):
            s = FakeStore(engine=engine)
            load_dataset(s, CFG)
            reports.append(validate_store(s, CFG, query_limit=3))
        with tempfile.TemporaryDirectory() as d:
            a, b = Path(d) / "a.json", Path(d) / "b.json"
            a.write_text(json.dumps(reports[0]))
            b.write_text(json.dumps(reports[1]))
            r = run("--out", d, "compare", "--a", str(a), "--b", str(b))
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("EQUIVALENT", r.stdout)
            reports[1]["content"]["checksums"]["full_actual"] = "0" * 64
            b.write_text(json.dumps(reports[1]))
            r = run("--out", d, "compare", "--a", str(a), "--b", str(b))
            self.assertEqual(r.returncode, 1)
            self.assertIn("NOT EQUIVALENT", r.stdout)

    def test_missing_credentials_reported_without_values(self):
        r = run("--env-file", "/nonexistent/.env", "status", "--db", "postgres",
                env={"POSTGRES_PASSWORD": "hunter2-secret"})
        self.assertEqual(r.returncode, 2)
        self.assertIn("POSTGRES_USER", r.stderr)
        self.assertNotIn("hunter2-secret", r.stderr + r.stdout)

    def test_dataset_arguments_are_required(self):
        r = run("--env-file", "/nonexistent/.env", "load", "--db", "mongo")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("--size-kb", r.stderr)

    def test_invalid_target_name_rejected(self):
        r = run("--env-file", "/nonexistent/.env", "status", "--db", "mongo", "--target", "Bad-Name",
                env={"MONGO_INITDB_ROOT_USERNAME": "u", "MONGO_INITDB_ROOT_PASSWORD": "p",
                     "BENCH_MONGO_PORT": "1"})
        self.assertEqual(r.returncode, 2)
        self.assertIn("invalid table/collection name", r.stderr)


if __name__ == "__main__":
    unittest.main()
