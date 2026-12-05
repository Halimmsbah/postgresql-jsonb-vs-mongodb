"""Control flow of scripts/e1_local_verify.sh (general verification) with a stand-in `python`.

No Docker, no databases: the script runs in a temporary git repository, under the guarded child
environment, with a stand-in `python` that logs every call. Checks: the script runs exactly the
unit tests, the read-only environment check and the read-only Q9 state; it never switches or
manages containers, never runs an integration test, a validation pilot, a calibration or a
measured run, never selects a workload or a warm-up mode; failures are reported in the exit
code; and the script text contains no Docker command at all.
"""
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
  "-m unittest discover -s tests -v") fail unit && { echo "FAILED (errors=1)"; exit 1; }; echo "OK" ;;
  "-m bench.e1 check-env"*) fail checkenv && exit 2; echo "{}" ;;
  "-m bench.e1 show-q9") fail q9 && exit 2; echo '{"resolved": false, "measured_runs": "blocked"}' ;;
  *) echo "unexpected: $*" >&2; exit 99 ;;
esac
''')

ALLOWED_CALLS = ("--version", "-c ", "-m unittest discover -s tests -v", "-m bench.e1 check-env", "-m bench.e1 show-q9")


class TestVerifyScript(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not shutil.which("bash") or not shutil.which("git"):
            raise unittest.SkipTest("bash and git are required")

    def run_script(self, fail="", attest=False):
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
        extra = {"PATH": f"{bindir}:{os.environ['PATH']}", "SHIM_LOG": str(log), "SHIM_FAIL": fail}
        if attest:
            extra["E1_ATTEST_DOCKER_DESKTOP_CLOSED"] = "1"
        env = failclosed.child_env(extra)
        p = subprocess.run(["bash", str(repo / "scripts" / SCRIPT.name)], cwd=repo, env=env,
                           capture_output=True, text=True, timeout=120)
        calls = log.read_text().splitlines() if log.exists() else []
        return p, calls, repo

    def test_success_runs_only_general_steps(self):
        p, calls, repo = self.run_script()
        self.assertEqual(p.returncode, 0, p.stdout[-2000:] + p.stderr[-2000:])
        self.assertEqual([c for c in calls if not c.startswith(("--version", "-c "))],
                         ["-m unittest discover -s tests -v", "-m bench.e1 check-env", "-m bench.e1 show-q9"])
        for c in calls:
            self.assertTrue(c.startswith(ALLOWED_CALLS), c)
        self.assertIn("no container state was changed", p.stdout)
        self.assertNotIn("fail-closed shim", p.stderr)              # no docker/tasklist/psql/mongosh call
        written = sorted(str(x.relative_to(repo)) for x in repo.rglob("*") if x.is_file() and ".git" not in x.parts)
        self.assertTrue(all(w.startswith(("scripts/", "results/e1/verification/")) for w in written), written)

    def test_attestation_is_passed_to_check_env_only(self):
        p, calls, _ = self.run_script(attest=True)
        self.assertEqual(p.returncode, 0)
        self.assertIn("-m bench.e1 check-env --attest-docker-desktop-closed", calls)

    def test_failures_fail_the_script_without_extra_actions(self):
        for fail in ("unit", "checkenv", "q9"):
            with self.subTest(fail=fail):
                p, calls, _ = self.run_script(fail)
                self.assertEqual(p.returncode, 1)
                self.assertIn(" FAIL", p.stdout)
                for c in calls:
                    self.assertTrue(c.startswith(ALLOWED_CALLS), c)

    def test_no_container_integration_workload_or_mode_in_script(self):
        code = "\n".join(l for l in SCRIPT.read_text().splitlines() if not l.lstrip().startswith("#"))
        for pat in (r"(?<![-\w])docker(?![-\w])", r"\bcompose\b", r"\bswitch", r"\bstart\b", r"\bstop\b",
                    r"BENCH_DB_TESTS=", r"BENCH_E1_TESTS=", r"test_db_integration", r"test_e1_integration",
                    r"validate-pilot", r"calibrate", r"\brun-cell\b", r"bench\.e1 run\b", r"--workload",
                    r"--warmup-mode", r"\brestore\b", r"\breload\b", r"\bprune\b", r"\brm\s+-"):
            self.assertIsNone(re.search(pat, code), pat)


if __name__ == "__main__":
    unittest.main()
