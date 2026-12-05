"""E1 calibration formula/approval, repetition order and cell plan."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/failclosed.py
import failclosed  # noqa: E402,F401  fail-closed boundary guard: must precede every application import

from bench.e1.planning import (  # noqa: E402
    ENGINE_ORDER, approve_calibration, approved_counts, calibrated_counts, cell_plan, engine_order,
    load_calibration, record_calibration,
)
from bench.e1 import q9  # noqa: E402


class TestCalibrationFormula(unittest.TestCase):
    def test_examples(self):
        c = calibrated_counts({"postgres": 1000.0, "mongo": 1500.0})
        self.assertEqual((c["slower_engine"], c["N_w"], c["W"]), ("postgres", 66000, 6600))
        c = calibrated_counts({"postgres": 1234.5, "mongo": 900.25})
        # ceil(60 * 900.25 * 1.1) = ceil(59416.5) = 59417 -> 59420 ; W = ceil(5942) = 5942 -> 5960
        self.assertEqual((c["slower_engine"], c["N_w"], c["W"]), ("mongo", 59420, 5960))
        c = calibrated_counts({"postgres": 10.0, "mongo": 12.0})
        self.assertEqual((c["N_w"], c["W"]), (660, 1000))       # W floor of 1000

    def test_float_noise_does_not_add_a_block(self):
        self.assertEqual(calibrated_counts({"postgres": 1000.0, "mongo": 1000.0})["N_w"], 66000)

    def test_invalid_rates(self):
        for bad in ({"postgres": 1.0}, {"postgres": 0, "mongo": 1}, {"postgres": -1, "mongo": 1}):
            with self.assertRaises(ValueError):
                calibrated_counts(bad)


class _ApprovalBase:
    """Calibration approval mechanics. Runs once per warm-up mode (no mode is assumed);
    each case uses a temporary Q9 resolution for MODE (bench.e1.q9 is redirected to a
    temporary repository root, so nothing in the real repository is read or written)."""
    MODE = ""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.path = root / "e1_calibration.json"
        for target, value in ((q9, "ROOT"), (q9, "Q9_FILE")):
            patcher = mock.patch.object(target, value, root if value == "ROOT" else root / "q9.json")
            patcher.start()
            self.addCleanup(patcher.stop)
        (root / "docs" / "decisions").mkdir(parents=True)
        (root / "docs" / "decisions" / "q9.md").write_text(f"Q9 resolution: {self.MODE}\n")
        q9.record_resolution(self.MODE, "Researcher", "docs/decisions/q9.md")

    def tearDown(self):
        self.tmp.cleanup()

    def _record_all(self):
        for w in ("C", "B", "A"):
            record_calibration(w, {"n": 2000, "w": 1000}, {"postgres": 500.0, "mongo": 700.0},
                               {"postgres": "r1", "mongo": "r2"}, path=self.path, warmup_mode=self.MODE)

    def test_measured_runs_need_approval(self):
        self._record_all()
        with self.assertRaises(PermissionError):
            approved_counts("A", self.MODE, path=self.path)
        approve_calibration("Researcher", path=self.path)
        c = approved_counts("A", self.MODE, path=self.path)
        self.assertEqual((c["N_w"], c["W"], c["approved_by"], c["warmup_mode"]), (33000, 3300, "Researcher", self.MODE))

    def test_cannot_approve_incomplete(self):
        record_calibration("C", {"n": 2000}, {"postgres": 500.0, "mongo": 700.0}, {}, path=self.path,
                           warmup_mode=self.MODE)
        with self.assertRaises(ValueError):
            approve_calibration("Researcher", path=self.path)

    def test_edit_after_approval_invalidates(self):
        self._record_all()
        approve_calibration("Researcher", path=self.path)
        data = json.loads(self.path.read_text())
        data["workloads"]["A"]["N_w"] = 20
        self.path.write_text(json.dumps(data))
        with self.assertRaises(PermissionError):
            approved_counts("A", self.MODE, path=self.path)

    def test_recalibration_clears_approval(self):
        self._record_all()
        approve_calibration("Researcher", path=self.path)
        record_calibration("B", {"n": 2000}, {"postgres": 400.0, "mongo": 700.0}, {}, path=self.path,
                           warmup_mode=self.MODE)
        self.assertIsNone(load_calibration(self.path)["approval"])


class TestApprovalRestore(_ApprovalBase, unittest.TestCase):
    MODE = "restore"


class TestApprovalReload(_ApprovalBase, unittest.TestCase):
    MODE = "reload"


class TestOrder(unittest.TestCase):
    def test_engine_order(self):
        self.assertEqual(engine_order(1), ("postgres", "mongo"))
        self.assertEqual(engine_order(2), ("mongo", "postgres"))
        self.assertEqual(engine_order(3), ("postgres", "mongo"))
        self.assertEqual(sorted(ENGINE_ORDER), [1, 2, 3])
        with self.assertRaises(ValueError):
            engine_order(4)

    def test_cell_plan(self):
        p = cell_plan(2026)
        self.assertEqual(p, cell_plan(2026))
        self.assertNotEqual(p["cells"], cell_plan(2027)["cells"])
        self.assertEqual(len(p["cells"]), 27)
        self.assertEqual(len({(c["size_kb"], c["depth"], c["workload"]) for c in p["cells"]}), 27)
        self.assertEqual(len(p["runs"]), 162)
        for pos in range(1, 28):
            runs = [r for r in p["runs"] if r["cell_position"] == pos]
            self.assertEqual([(r["rep"], r["engine"]) for r in runs],
                             [(1, "postgres"), (1, "mongo"), (2, "mongo"), (2, "postgres"), (3, "postgres"), (3, "mongo")])


if __name__ == "__main__":
    unittest.main()
