"""Q9 execution gate (bench.e1.q9): measured runs are blocked while Q9 is unresolved, calibration
approval alone never authorizes a measured run, calibration is tied to the resolved warm-up mode,
and no warm-up mode is ever selected implicitly.

Every case that involves a mode runs for BOTH modes; no test assumes that either mode is approved
or preferred. bench.e1.q9 and the calibration file are redirected to temporary directories. The
Docker runner, the Docker Desktop probe, store/session constructors and (in CLI tests)
execute_run/run_cell are stand-ins that raise FailClosed if reached; the fail-closed unit-test
guard (tests/failclosed.py) additionally blocks real Docker, database, network and repository access.
"""
from __future__ import annotations

import contextlib
import inspect
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/failclosed.py
import failclosed  # noqa: E402,F401  fail-closed boundary guard: must precede every application import

from bench.e1 import cli, orchestrate, planning, q9  # noqa: E402
from bench.e1.environment import Docker  # noqa: E402
from bench.generator import load_config  # noqa: E402

MODES = ("restore", "reload")
CFG = load_config(size_kb=1, depth=1, count=1000)
RATES = {"postgres": 500.0, "mongo": 700.0}          # N_w = 33000, W = 3300


def _no_docker(argv, **kw):
    # FailClosed is a BaseException: application code catching Exception cannot hide the call
    raise failclosed.FailClosed(f"Docker must not be called: {argv}")


def _must_not_run(name):
    def stub(*a, **kw):
        raise failclosed.FailClosed(f"unit test reached {name}")
    return stub


class _Sandbox(unittest.TestCase):
    """Temporary repository root for bench.e1.q9 and a temporary calibration file."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.q9_file = self.root / "config" / "e1_q9_resolution.json"
        self.cal_file = self.root / "config" / "e1_calibration.json"
        self.results = self.root / "results"
        for obj, attr, value in ((q9, "ROOT", self.root), (q9, "Q9_FILE", self.q9_file),
                                 (planning, "CALIBRATION_FILE", self.cal_file),
                                 (orchestrate, "docker_desktop_status", _must_not_run("docker_desktop_status")),
                                 (orchestrate, "open_store", _must_not_run("open_store")),
                                 (orchestrate, "open_session", _must_not_run("open_session"))):
            p = mock.patch.object(obj, attr, value)
            p.start()
            self.addCleanup(p.stop)
        (self.root / "docs" / "decisions").mkdir(parents=True)

    def decision(self, text: str, name: str = "q9.md") -> str:
        (self.root / "docs" / "decisions" / name).write_text(text)
        return f"docs/decisions/{name}"

    def resolve(self, mode: str) -> dict:
        return q9.record_resolution(mode, "Researcher", self.decision(f"# Q9\n\nQ9 resolution: {mode}\n"))

    def calibrate_all(self, mode: str):
        for w in ("C", "B", "A"):
            planning.record_calibration(w, {"n": 2000}, RATES, {}, warmup_mode=mode)

    def legacy_approved_calibration(self, mode: str | None):
        """An approved calibration file as R2b wrote it (no Q9 check): approval alone."""
        data = {"version": 1, "reference": dict(planning.REFERENCE), "workloads": {}}
        for w in ("C", "B", "A"):
            data["workloads"][w] = {**planning.calibrated_counts(RATES), "provisional": {"n": 2000}}
            if mode:
                data["workloads"][w]["warmup_mode"] = mode
        data["approval"] = {"approved_by": "Researcher", "approved_at": "2026-12-05T00:00:00+0000",
                            "content_sha256": planning._file_digest(data)}
        if mode:
            data["approval"]["warmup_mode"] = mode
            data["approval"]["content_sha256"] = planning._file_digest(data)
        planning.save_calibration(data)

    def measured(self, mode: str, kind: str = "raw", n: int = 33000, w: int = 3300):
        return orchestrate.execute_run(engine="postgres", cfg=CFG, workload="A", rep=1, n_measured=n, n_warmup=w,
                                       kind=kind, warmup_mode=mode, results_base=self.results,
                                       docker=Docker(run=_no_docker), env_file="/nonexistent/.env")

    def cli(self, *argv) -> tuple[int, str]:
        err = io.StringIO()
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
            rc = cli.main(["--results-dir", str(self.results), *argv])
        return rc, err.getvalue()


class TestUnresolvedBlocksMeasuredRuns(_Sandbox):
    def test_no_resolution_blocks_both_modes(self):
        for mode in MODES:
            with self.subTest(mode=mode):
                with self.assertRaises(q9.Q9Unresolved):
                    q9.require_resolution(mode)
                self.assertFalse(q9.status()["resolved"])
                self.assertEqual(q9.status()["measured_runs"], "blocked")

    def test_calibration_approval_alone_never_authorizes(self):
        for mode in (None, *MODES):                     # R2b-style approval, with or without a mode
            with self.subTest(calibration_mode=mode):
                self.legacy_approved_calibration(mode)
                for run_mode in MODES:
                    with self.assertRaises(q9.Q9Unresolved):
                        planning.approved_counts("A", run_mode)
                    with self.assertRaises(q9.Q9Unresolved):
                        self.measured(run_mode)
                self.assertFalse(self.results.exists())    # refused before any result folder

    def test_calibration_cannot_be_approved_while_unresolved(self):
        for mode in MODES:
            with self.subTest(mode=mode):
                self.calibrate_all(mode)
                with self.assertRaises(q9.Q9Unresolved):
                    planning.approve_calibration("Researcher")
                self.assertIsNone(planning.load_calibration()["approval"])

    def test_cli_run_and_run_cell_blocked(self):
        for mode in MODES:
            self.legacy_approved_calibration(mode)
            for cmd in (["run", "--engine", "postgres"], ["run-cell"]):
                with self.subTest(mode=mode, cmd=cmd[0]), \
                        mock.patch.object(orchestrate, "execute_run", _must_not_run("execute_run")), \
                        mock.patch.object(orchestrate, "run_cell", _must_not_run("run_cell")):
                    rc, err = self.cli(*cmd, "--size-kb", "4", "--depth", "3", "--count", "20000",
                                       "--workload", "A", "--rep", "1", "--warmup-mode", mode)
                    self.assertEqual(rc, 2)
                    self.assertIn("Q9", err)
                    self.assertFalse(self.results.exists())

    def test_non_measured_kinds_stay_available_in_both_modes(self):
        """Validation pilots and calibration runs are not gated (they are never results);
        both modes reach the environment step (here: Docker refused -> aborted)."""
        for mode in MODES:
            for kind in ("validation", "calibration"):
                with self.subTest(mode=mode, kind=kind):
                    failing = Docker(run=lambda argv, **kw: subprocess.CompletedProcess(argv, 1, "", "no docker"))
                    with tempfile.TemporaryDirectory() as d:
                        folder, rec = orchestrate.execute_run(
                            engine="postgres", cfg=CFG, workload="C", rep=1, n_measured=200, n_warmup=1000,
                            kind=kind, warmup_mode=mode, results_base=Path(d), docker=failing,
                            env_file="/nonexistent/.env")
                    self.assertEqual((rec["status"], rec["warmup_mode"]), ("aborted", mode))


class TestResolvedGate(_Sandbox):
    def test_resolution_and_calibration_in_the_same_mode_open_the_gate(self):
        for mode in MODES:
            with self.subTest(mode=mode):
                self.setUp()                                   # fresh sandbox per mode
                self.resolve(mode)
                self.calibrate_all(mode)
                planning.approve_calibration("Researcher")
                c = planning.approved_counts("A", mode)
                self.assertEqual((c["N_w"], c["W"], c["warmup_mode"], c["q9_resolution"]["mode"]),
                                 (33000, 3300, mode, mode))

    def test_other_mode_is_refused(self):
        for mode in MODES:
            other = MODES[1 - MODES.index(mode)]
            with self.subTest(resolved=mode):
                self.setUp()
                self.resolve(mode)
                self.calibrate_all(mode)
                planning.approve_calibration("Researcher")
                with self.assertRaises(PermissionError):
                    planning.approved_counts("A", other)
                with self.assertRaises(PermissionError):
                    self.measured(other)
                self.assertFalse(self.results.exists())

    def test_calibration_in_another_mode_cannot_be_approved(self):
        for mode in MODES:
            other = MODES[1 - MODES.index(mode)]
            with self.subTest(resolved=mode):
                self.setUp()
                self.resolve(mode)
                self.calibrate_all(mode)
                planning.record_calibration("B", {"n": 2000}, RATES, {}, warmup_mode=other)
                with self.assertRaises(PermissionError):
                    planning.approve_calibration("Researcher")

    def test_calibration_without_mode_cannot_be_approved(self):
        self.resolve("reload")
        self.legacy_approved_calibration(None)
        data = planning.load_calibration()
        data["approval"] = None
        planning.save_calibration(data)
        with self.assertRaises(PermissionError):
            planning.approve_calibration("Researcher")

    def test_measured_run_must_use_the_approved_counts(self):
        for mode in MODES:
            with self.subTest(mode=mode):
                self.setUp()
                self.resolve(mode)
                self.calibrate_all(mode)
                planning.approve_calibration("Researcher")
                with self.assertRaises(PermissionError):
                    self.measured(mode, n=200, w=1000)
                self.assertFalse(self.results.exists())

    def test_tampering_reblocks(self):
        for mode in MODES:
            other = MODES[1 - MODES.index(mode)]
            with self.subTest(mode=mode, change="resolution file"):
                self.setUp()
                self.resolve(mode)
                data = json.loads(self.q9_file.read_text())
                data["mode"] = other
                self.q9_file.write_text(json.dumps(data))
                for m in MODES:
                    with self.assertRaises(q9.Q9Unresolved):
                        q9.require_resolution(m)
            with self.subTest(mode=mode, change="decision record"):
                self.setUp()
                rel = self.resolve(mode)["decision_record"]
                (self.root / rel).write_text(f"Q9 resolution: {mode}\n\nedited later\n")
                with self.assertRaises(q9.Q9Unresolved):
                    q9.require_resolution(mode)


class TestRecordingAResolution(_Sandbox):
    def test_requires_documented_matching_resolution(self):
        for mode in MODES:
            other = MODES[1 - MODES.index(mode)]
            with self.subTest(mode=mode):
                cases = {
                    "no marker": self.decision("Q9 is unresolved.\n", "a.md"),
                    "other mode": self.decision(f"Q9 resolution: {other}\n", "b.md"),
                    "two markers": self.decision(f"Q9 resolution: {mode}\nQ9 resolution: {other}\n", "c.md"),
                }
                for why, rel in cases.items():
                    with self.assertRaises(ValueError, msg=why):
                        q9.record_resolution(mode, "Researcher", rel)
                ok = self.decision(f"Q9 resolution: {mode}\n", "d.md")
                for bad_by in ("", "  "):
                    with self.assertRaises(ValueError):
                        q9.record_resolution(mode, bad_by, ok)
                self.assertFalse(self.q9_file.exists())

    def test_decision_record_must_be_under_docs_decisions(self):
        (self.root / "notes.md").write_text("Q9 resolution: reload\n")
        for rel in ("notes.md", "/etc/passwd", "docs/decisions/../../notes.md", "docs/decisions/missing.md"):
            with self.subTest(rel=rel), self.assertRaises(ValueError):
                q9.record_resolution("reload", "Researcher", rel)

    def test_never_overwritten(self):
        self.resolve("restore")
        before = self.q9_file.read_bytes()
        with self.assertRaises(FileExistsError):
            q9.record_resolution("reload", "Researcher", self.decision("Q9 resolution: reload\n", "x.md"))
        self.assertEqual(self.q9_file.read_bytes(), before)

    def test_unknown_mode_refused(self):
        for bad in ("", None, "Restore", "default", "both"):
            with self.subTest(mode=bad), self.assertRaises(ValueError):
                q9.record_resolution(bad, "Researcher", self.decision("Q9 resolution: restore\n"))

    def test_cli_show_and_approve(self):
        rc, _ = self.cli("show-q9")
        self.assertEqual(rc, 0)
        rel = self.decision("Q9 resolution: reload\n")
        rc, err = self.cli("approve-q9-resolution", "--mode", "restore", "--by", "R", "--decision-record", rel)
        self.assertEqual(rc, 2)
        self.assertFalse(self.q9_file.exists())
        rc, _ = self.cli("approve-q9-resolution", "--mode", "reload", "--by", "R", "--decision-record", rel)
        self.assertEqual(rc, 0)
        self.assertEqual(q9.status()["mode"], "reload")


class TestNoImplicitMode(unittest.TestCase):
    def test_execute_run_has_no_default_mode(self):
        param = inspect.signature(orchestrate.execute_run).parameters["warmup_mode"]
        self.assertIs(param.default, inspect.Parameter.empty)

    def test_execute_run_rejects_missing_or_unknown_mode(self):
        with tempfile.TemporaryDirectory() as d:
            kw = dict(engine="postgres", cfg=CFG, workload="C", rep=1, n_measured=200, n_warmup=1000,
                      kind="validation", docker=Docker(run=_no_docker), env_file="/nonexistent/.env",
                      results_base=Path(d) / "results")
            with self.assertRaises(TypeError):
                orchestrate.execute_run(**kw)
            for bad in (None, "", "Restore", "default"):
                with self.subTest(mode=bad), self.assertRaises(ValueError):
                    orchestrate.execute_run(**kw, warmup_mode=bad)
            self.assertFalse((Path(d) / "results").exists())     # refused before any result folder

    def test_calibration_record_needs_explicit_mode(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "cal.json"
            with self.assertRaises(TypeError):
                planning.record_calibration("C", {"n": 2000}, RATES, {}, path=path)
            with self.assertRaises(ValueError):
                planning.record_calibration("C", {"n": 2000}, RATES, {}, path=path, warmup_mode=None)
            self.assertFalse(path.exists())

    def test_every_database_command_requires_warmup_mode(self):
        base = {"validate-pilot": ["--size-kb", "1", "--depth", "1", "--count", "1000", "--workload", "C", "--n", "200"],
                "calibrate": ["--workload", "C", "--provisional-n", "200"],
                "run": ["--engine", "postgres", "--size-kb", "4", "--depth", "3", "--count", "20000",
                        "--workload", "A", "--rep", "1"],
                "run-cell": ["--size-kb", "4", "--depth", "3", "--count", "20000", "--workload", "A", "--rep", "1"]}
        parser = cli.build_parser()
        for cmd, args in base.items():
            with self.subTest(cmd=cmd):
                with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as cm:
                    parser.parse_args([cmd, *args])
                self.assertEqual(cm.exception.code, 2)
                for mode in MODES:
                    self.assertEqual(parser.parse_args([cmd, *args, "--warmup-mode", mode]).warmup_mode, mode)

    def test_no_preferred_mode_wording_in_code_or_help(self):
        help_text = cli.build_parser()._subparsers._group_actions[0].choices["run"].format_help().lower()
        src = "\n".join(p.read_text().lower() for p in (ROOT / "bench" / "e1").glob("*.py"))
        for phrase in ("primary protocol", "restore (primary)", "reload (control)", "q9 control",
                       'warmup_mode: str = "restore"', 'warmup_mode: str = "reload"'):
            with self.subTest(phrase=phrase):
                self.assertNotIn(phrase, help_text)
                self.assertNotIn(phrase, src)


if __name__ == "__main__":
    unittest.main()
