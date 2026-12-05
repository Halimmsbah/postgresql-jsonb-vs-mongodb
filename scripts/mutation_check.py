#!/usr/bin/env python3
"""Mutation check of the E1 execution gates and the fail-closed test guard, in an isolated copy.

NOT run automatically and never run without the researcher's explicit approval for that run.

What it does
------------
1. Refuses to start if an integration opt-in or credential variable is set in the shell
   (BENCH_DB_TESTS, BENCH_E1_TESTS, BENCH_E1_ATTEST_DOCKER_DESKTOP_CLOSED, POSTGRES_*, MONGO_*,
   PG*, DOCKER_HOST, DOCKER_CONTEXT).
2. Fingerprints the real working tree (content hashes; .env by metadata only, never read).
3. Copies ONLY bench/, tests/, config/generator.toml, docs/decisions/, scripts/e1_local_verify.sh and
   README.md into a new temporary directory. No .env, no docker/, no results/, no .git, no
   calibration or Q9 resolution file is copied.
4. Runs the unmutated unit suite in the copy (control); it must pass, otherwise nothing else runs.
5. For each mutation M1-M10: a fresh copy, one exact single-occurrence text replacement in the copy
   (a mutation whose text is not found exactly once is reported as NOT APPLICABLE and not run),
   then `python -m unittest discover -s tests` in that copy:
     * new session (start_new_session=True), 180 s timeout, the whole process group is killed on
       timeout (os.killpg; never kill-by-pattern);
     * outer environment without credentials or opt-ins, DOCKER_HOST pointing at a non-existent
       socket, database ports forced to 1, and fail-fast docker/tasklist.exe/psql/mongosh shims
       first on PATH (a third layer under the tests' own fail-closed guard).
   A mutation is KILLED when the suite fails (assertion or fail-closed guard); SURVIVED otherwise.
6. Fingerprints the real working tree again after every mutation and stops at once if it changed.

Exit status: 0 = every applicable mutation killed and the working tree unchanged; 1 = a mutation
survived; 2 = refused to start / control failed; 3 = the real working tree changed.

Usage (only with approval):  python scripts/mutation_check.py --run
Without --run it only lists the mutations and whether each applies to the current tree (read-only).
"""
from __future__ import annotations

import argparse
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests" / "failclosed_site"))
from failclosed_core import GUARD_DOCKER_HOST, diff_fingerprints, fingerprint  # noqa: E402  (not installed here)

COPY_DIRS = ("bench", "tests", "docs/decisions")
COPY_FILES = ("config/generator.toml", "scripts/e1_local_verify.sh", "README.md")
TIMEOUT_S = 180
REFUSE_EXACT = ("BENCH_DB_TESTS", "BENCH_E1_TESTS", "BENCH_E1_ATTEST_DOCKER_DESKTOP_CLOSED",
                "E1_ATTEST_DOCKER_DESKTOP_CLOSED", "DOCKER_HOST", "DOCKER_CONTEXT")
REFUSE_PREFIXES = ("POSTGRES_", "MONGO_", "PG")

# (id, description, file, [(old, new), ...alternatives]) - the first alternative found exactly once applies.
MUTATIONS = [
    ("M1", "calibration approval check removed", "bench/e1/planning.py",
     [("    if not appr:\n        raise PermissionError(\"calibration is not approved",
       "    if False:\n        raise PermissionError(\"calibration is not approved")]),
    ("M2", "calibration content-hash check removed", "bench/e1/planning.py",
     [("    if appr.get(\"content_sha256\") != _file_digest(data):",
       "    if False:")]),
    ("M3", "CLI uses invented counts instead of the approved calibration", "bench/e1/cli.py",
     [("    c = approved_counts(workload, warmup_mode)\n",
       "    c = {'N_w': 200, 'W': 1000, 'calibration_sha256': 'x', 'approved_by': 'x', 'approved_at': 'x',\n"
       "         'warmup_mode': warmup_mode, 'q9_resolution': {'mode': warmup_mode}}\n"),
      ("    c = approved_counts(workload)\n",
       "    c = {'N_w': 200, 'W': 1000, 'calibration_sha256': 'x', 'approved_by': 'x', 'approved_at': 'x'}\n")]),
    ("M4", "Q9 unresolved check removed", "bench/e1/q9.py",
     [("    if data is None:\n        raise Q9Unresolved(", "    if False:\n        raise Q9Unresolved(")]),
    ("M5", "Q9 mode-mismatch check removed", "bench/e1/q9.py",
     [("    if data[\"mode\"] != warmup_mode:", "    if False:")]),
    ("M6", "Q9/calibration gate in execute_run removed", "bench/e1/orchestrate.py",
     [("    if kind == \"raw\":\n        # Q9 execution gate", "    if False:\n        # Q9 execution gate")]),
    ("M7", "docker compose verb allowlist removed", "bench/e1/environment.py",
     [("        if verb not in ALLOWED_VERBS:", "        if False:")]),
    ("M8", "M2 integration guard skip removed", "tests/test_db_integration.py",
     [("        if _unit_test_guard_active():       # first: never connect during guarded unit-test discovery\n"
       "            raise unittest.SkipTest(GUARD_SKIP_REASON)\n", "")]),
    ("M9", "E1 integration guard skip removed", "tests/test_e1_integration.py",
     [("        if _unit_test_guard_active():       # first: never touch Docker or a database during unit-test discovery\n"
       "            raise unittest.SkipTest(GUARD_SKIP_REASON)\n", "")]),
    ("M10", "bench.db CLI test child started with the inherited environment", "tests/test_db_cli.py",
     [("env=failclosed.child_env(env))", "env={**os.environ, **(env or {})})")]),
]


def refuse_reasons(environ) -> list[str]:
    return sorted(k for k in environ if k in REFUSE_EXACT or k.startswith(REFUSE_PREFIXES))


def applicable(tree: Path, rel: str, alternatives) -> tuple[str, str] | None:
    path = tree / rel
    if not path.exists():
        return None
    text = path.read_text()
    for old, new in alternatives:
        if text.count(old) == 1:
            return old, new
    return None


def make_copy(dest: Path) -> None:
    ignore = shutil.ignore_patterns("__pycache__", "*.pyc", ".env", ".env.*")
    for d in COPY_DIRS:
        if (ROOT / d).is_dir():
            shutil.copytree(ROOT / d, dest / d, ignore=ignore)
    for f in COPY_FILES:
        if (ROOT / f).is_file():
            (dest / f).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / f, dest / f)


def outer_env(shims: Path) -> dict:
    env = {k: v for k, v in os.environ.items()
           if not (k in REFUSE_EXACT or k.startswith(REFUSE_PREFIXES) or k.startswith("DOCKER_")
                   or k.startswith("BENCH_"))}
    env.update({"DOCKER_HOST": GUARD_DOCKER_HOST, "BENCH_PG_HOST": "127.0.0.1", "BENCH_PG_PORT": "1",
                "BENCH_MONGO_HOST": "127.0.0.1", "BENCH_MONGO_PORT": "1", "PGCONNECT_TIMEOUT": "1",
                "PATH": f"{shims}{os.pathsep}{os.environ.get('PATH', '')}", "PYTHONDONTWRITEBYTECODE": "1"})
    return env


def write_shims(shims: Path) -> None:
    shims.mkdir(parents=True)
    for name in ("docker", "docker-compose", "tasklist.exe", "psql", "mongosh", "pg_isready"):
        p = shims / name
        p.write_text(f"#!/bin/sh\necho \"$0 $*\" >> \"{shims}/calls.log\"\nexit 97\n")
        p.chmod(0o755)


def run_suite(copy: Path, env: dict) -> tuple[int | None, str]:
    proc = subprocess.Popen([sys.executable, "-m", "unittest", "discover", "-s", "tests"], cwd=copy, env=env,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, start_new_session=True)
    try:
        out, _ = proc.communicate(timeout=TIMEOUT_S)
        return proc.returncode, out
    except subprocess.TimeoutExpired:
        os.killpg(proc.pid, signal.SIGKILL)          # the whole session of this run only
        out, _ = proc.communicate()
        return None, out + f"\n[mutation_check] TIMEOUT after {TIMEOUT_S}s; process group {proc.pid} killed\n"


def classify(rc, out: str) -> str:
    if rc == 0:
        return "SURVIVED"
    if rc is None:
        return "KILLED (timeout)"
    if rc in (70, 71) or "fail-closed guard blocked" in out:
        return f"KILLED (fail-closed guard, exit {rc})"
    return f"KILLED (test failure, exit {rc})"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--run", action="store_true", help="actually run the control and the mutations (needs approval)")
    ap.add_argument("--only", nargs="*", help="mutation ids to run (default: all)")
    ap.add_argument("--keep", action="store_true", help="keep the temporary copies for inspection")
    a = ap.parse_args(argv)

    bad = refuse_reasons(os.environ)
    if bad:
        print(f"refusing: unset these variables first: {', '.join(bad)}", file=sys.stderr)
        return 2
    selected = [m for m in MUTATIONS if not a.only or m[0] in a.only]
    for mid, desc, rel, alts in selected:
        print(f"{mid:4} {'applies' if applicable(ROOT, rel, alts) else 'NOT APPLICABLE':15} {rel}: {desc}")
    if not a.run:
        print("\nlist only; nothing was copied or run (pass --run, with approval, to run the mutations)")
        return 0

    work = Path(tempfile.mkdtemp(prefix="bench_mutation_"))
    shims = work / "shims"
    write_shims(shims)
    env = outer_env(shims)
    baseline = fingerprint(ROOT)
    report, rc_total = [], 0
    try:
        control = work / "control"
        make_copy(control)
        rc, out = run_suite(control, env)
        (work / "control.log").write_text(out)
        print(f"\ncontrol (no mutation): exit {rc}")
        if rc != 0:
            print(out[-3000:])
            return 2
        for mid, desc, rel, alts in selected:
            copy = work / mid
            make_copy(copy)
            hit = applicable(copy, rel, alts)
            if hit is None:
                report.append((mid, "NOT APPLICABLE", desc))
                continue
            old, new = hit
            path = copy / rel
            path.write_text(path.read_text().replace(old, new, 1))
            t = time.monotonic()
            rc, out = run_suite(copy, env)
            (work / f"{mid}.log").write_text(out)
            verdict = classify(rc, out)
            report.append((mid, verdict, f"{desc} ({time.monotonic() - t:.0f}s)"))
            print(f"{mid:4} {verdict:40} {desc}")
            if verdict == "SURVIVED":
                rc_total = max(rc_total, 1)
            changed = diff_fingerprints(baseline, fingerprint(ROOT))
            if changed:
                print("REAL WORKING TREE CHANGED - stopping:\n  " + "\n  ".join(changed[:50]), file=sys.stderr)
                return 3
        shim_log = shims / "calls.log"
        print(f"\nshim calls (docker/tasklist/psql/mongosh reached the outer layer): "
              f"{shim_log.read_text().count(chr(10)) if shim_log.exists() else 0}")
        print(f"logs: {work}")
        return rc_total
    finally:
        if not a.keep:
            shutil.rmtree(work / "control", ignore_errors=True)
            for mid, *_ in selected:
                shutil.rmtree(work / mid, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
