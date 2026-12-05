"""Control flow of scripts/e1_local_verify.sh with a stand-in `python` (no Docker, no databases).

Checks: the environment gate stops the script before any container action or database test;
the original container states are restored after success, test failure, switch failure and
SIGTERM; a failed restore makes the script fail; and the script contains no destructive
Docker command."""
from __future__ import annotations

import os
import re
import sys
import shutil
import subprocess
import tempfile
import textwrap
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/failclosed.py
import failclosed  # noqa: E402,F401  fail-closed boundary guard: must precede every application import
SCRIPT = ROOT / "scripts" / "e1_local_verify.sh"

SHIM = textwrap.dedent(r'''#!/usr/bin/env bash
# stand-in for python: logs the call, simulates outcomes chosen by $SHIM_FAIL
echo "$*" >> "$SHIM_LOG"
fail() { [[ ",$SHIM_FAIL," == *",$1,"* ]]; }
case "$*" in
  "--version") echo "Python 3.12.3" ;;
  "-c "*) echo "psycopg x | pymongo x | numpy x | psutil x" ;;
  "-m unittest discover -s tests -v") echo "OK" ;;
  "-m bench.e1 check-env"*) fail checkenv && exit 2; echo "{}" ;;
  "- states") cat >/dev/null; echo '{"postgres": true, "mongo": false}' ;;
  "- switch "*) cat >/dev/null; fail "switch_${3}" && exit 1; echo '{}' ;;
  "- restore "*) cat >/dev/null; fail restore && exit 3; echo '{}' ;;
  "-m unittest tests.test_db_integration -v")
      fail "m2_${BENCH_DB_TESTS}" && exit 1; echo OK ;;
  "-m unittest tests.test_e1_integration -v")
      fail "term_${BENCH_E1_TESTS}" && { kill -TERM "$PPID"; sleep 2; exit 1; }
      echo OK ;;
  "-m bench.e1 validate-pilot"*) echo "pilot ok" ;;
  *) echo "unexpected: $*" >&2; exit 99 ;;
esac
''')


class TestVerifyScript(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not shutil.which("bash") or not shutil.which("git"):
            raise unittest.SkipTest("bash and git are required")

    def run_script(self, fail=""):
        tmp = Path(tempfile.mkdtemp(prefix="e1verify_"))
        self.addCleanup(shutil.rmtree, tmp, True)
        repo, bindir = tmp / "repo", tmp / "bin"
        (repo / "scripts").mkdir(parents=True)
        bindir.mkdir()
        shutil.copy(SCRIPT, repo / "scripts" / SCRIPT.name)
        subprocess.run(["git", "init", "-q", str(repo)], check=True)
        shim = bindir / "python"
        shim.write_text(SHIM)
        shim.chmod(0o755)
        log = tmp / "calls.log"
        # guarded environment: no credentials or BENCH_* opt-ins, unreachable Docker/databases, and
        # fail-fast docker/tasklist.exe/psql/mongosh shims ahead of the stand-in python on PATH
        env = failclosed.child_env({"PATH": f"{bindir}:{os.environ['PATH']}", "SHIM_LOG": str(log),
                                    "SHIM_FAIL": fail})
        p = subprocess.run(["bash", str(repo / "scripts" / SCRIPT.name)], cwd=repo, env=env,
                           capture_output=True, text=True, timeout=120)
        calls = log.read_text().splitlines() if log.exists() else []
        return p, calls

    @staticmethod
    def kinds(calls):
        out = []
        for c in calls:
            if c.startswith("- "):
                out.append(c.split()[1] + (" " + c.split()[2] if c.split()[1] == "switch" else ""))
            elif "test_db_integration" in c:
                out.append("m2")
            elif "test_e1_integration" in c:
                out.append("e1")
            elif "validate-pilot" in c:
                out.append("pilot")
        return out

    def test_identity_failure_stops_before_any_container_or_database_action(self):
        p, calls = self.run_script("checkenv")
        self.assertEqual(p.returncode, 1)
        self.assertEqual(self.kinds(calls), [])
        self.assertIn("stopping before any container action or database connection", p.stdout)

    def test_success_order_and_restore(self):
        p, calls = self.run_script()
        self.assertEqual(p.returncode, 0, p.stdout[-2000:])
        self.assertEqual(self.kinds(calls), ["states", "switch postgres", "m2", "e1", "pilot",
                                             "switch mongo", "m2", "e1", "pilot", "restore"])
        restore = [c for c in calls if c.startswith("- restore")][0]
        self.assertIn('{"postgres": true, "mongo": false}', restore)
        self.assertIn("restore                    PASS", p.stdout)

    def test_restore_after_test_failure(self):
        p, calls = self.run_script("m2_postgres")
        self.assertEqual(p.returncode, 1)
        self.assertEqual(self.kinds(calls)[-1], "restore")
        self.assertEqual(self.kinds(calls).count("restore"), 1)

    def test_switch_failure_skips_that_engines_database_tests(self):
        p, calls = self.run_script("switch_mongo")
        self.assertEqual(p.returncode, 1)
        self.assertEqual(self.kinds(calls), ["states", "switch postgres", "m2", "e1", "pilot",
                                             "switch mongo", "restore"])

    def test_restore_after_sigterm(self):
        p, calls = self.run_script("term_postgres")
        self.assertNotEqual(p.returncode, 0)
        k = self.kinds(calls)
        self.assertEqual(k[-1], "restore")
        self.assertNotIn("switch mongo", k)
        self.assertIn("interrupted", p.stdout)

    def test_failed_restore_fails_the_script(self):
        p, calls = self.run_script("restore")
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("could not restore the original container states", p.stdout)

    def test_no_destructive_docker_commands(self):
        code = "\n".join(l for l in SCRIPT.read_text().splitlines() if not l.lstrip().startswith("#"))
        for pat in (r"\bdocker\s+(rm|rmi|kill|system|volume\s+rm|container\s+rm)\b", r"\bdown\b", r"\bprune\b",
                    r"\brm\s+-", r"(?<![-\w])docker(?![-\w])"):
            self.assertIsNone(re.search(pat, code), pat)   # docker is only reached through bench.e1.environment


if __name__ == "__main__":
    unittest.main()
