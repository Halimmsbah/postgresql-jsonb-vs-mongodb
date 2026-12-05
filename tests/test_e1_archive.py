"""E1 D6 archive command (M3 specification v1.3 §13). Temporary directories only; no database."""
from __future__ import annotations

import hashlib
import io
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/failclosed.py
import failclosed  # noqa: E402,F401  fail-closed boundary guard: must precede every application import

from bench.e1 import cli  # noqa: E402
from bench.e1.archive import ArchiveError, archive, verify_folder  # noqa: E402
from bench.e1.results import write_run  # noqa: E402


def snapshot(root: Path) -> dict:
    """Every path under root with its bytes (files) and mode, to prove the source is untouched."""
    return {str(p.relative_to(root)): (p.read_bytes() if p.is_file() else None, p.stat().st_mode)
            for p in sorted(root.rglob("*"))}


class ArchiveCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        t = Path(self._tmp.name)
        self.base, self.dest = t / "results_e1", t / "archive"
        self.base.mkdir()
        self.dest.mkdir()
        for rid in ("r1", "r2"):
            write_run("raw", rid, {"status": "accepted", "run_id": rid}, [], [[1, 2]], ["epoch", "x"], base=self.base)
        (self.base / "raw" / ".r3.partial").mkdir()            # incomplete run: never archived
        # both temp dirs share one filesystem; tests simulate "another filesystem" explicitly
        self.other_fs = lambda p: 2 if Path(p) == self.dest else 1

    def tearDown(self):
        for p in sorted(Path(self._tmp.name).rglob("*"), reverse=True):
            if p.is_file():
                p.chmod(0o644)
        self._tmp.cleanup()

    def run_archive(self, **kw):
        return archive(self.dest, base=self.base, device=self.other_fs, **kw)


class TestArchive(ArchiveCase):
    def test_archives_complete_folders_verifies_and_leaves_source_untouched(self):
        before = snapshot(self.base)
        out = self.run_archive()
        self.assertEqual(out["archived"], ["r1", "r2"])
        self.assertEqual(out["failed"], [])
        self.assertEqual(sorted(p.name for p in (self.dest / "raw").iterdir()), ["r1", "r2"])  # no .r3, no temp
        for rid in ("r1", "r2"):
            self.assertEqual(verify_folder(self.dest / "raw" / rid), [])
            self.assertEqual((self.dest / "raw" / rid / "run.json").read_bytes(),
                             (self.base / "raw" / rid / "run.json").read_bytes())
        self.assertEqual(snapshot(self.base), before)

    def test_second_run_is_idempotent(self):
        self.run_archive()
        out = self.run_archive()
        self.assertEqual(out["archived"], [])
        self.assertEqual(out["already_archived"], ["r1", "r2"])

    def test_same_filesystem_refused(self):
        with self.assertRaises(ArchiveError):
            archive(self.dest, base=self.base)                  # real st_dev: same filesystem
        self.assertEqual(list(self.dest.iterdir()), [])

    def test_destination_inside_results_refused(self):
        inner = self.base / "copy"
        inner.mkdir()
        with self.assertRaises(ArchiveError):
            archive(inner, base=self.base, device=lambda p: 2 if Path(p) == inner else 1)

    def test_bad_destination_and_kind_refused(self):
        for dest in ("relative/dir", str(self.dest / "missing")):
            with self.subTest(dest=dest), self.assertRaises(ArchiveError):
                archive(dest, base=self.base, device=self.other_fs)
        with self.assertRaises(ArchiveError):
            self.run_archive(kind="summary")

    def test_corrupt_or_incomplete_source_not_copied(self):
        r1 = self.base / "raw" / "r1"
        (r1 / "run.json").chmod(0o644)
        (r1 / "run.json").write_text("{}\n")                    # digest mismatch
        (self.base / "raw" / "r2").chmod(0o755)
        (self.base / "raw" / "r2" / "extra.txt").write_text("x")  # file not listed in SHA256SUMS
        out = self.run_archive()
        self.assertEqual(out["archived"], [])
        self.assertEqual(sorted(f["run_id"] for f in out["failed"]), ["r1", "r2"])
        self.assertIn("checksum mismatch", out["failed"][0]["reason"])
        self.assertIn("not listed", out["failed"][1]["reason"])
        self.assertEqual(list((self.dest / "raw").iterdir()), [])

    def test_existing_different_destination_never_overwritten(self):
        self.run_archive()
        victim = self.dest / "raw" / "r1" / "run.json"
        victim.chmod(0o644)
        victim.write_text("changed\n")
        digest = hashlib.sha256(victim.read_bytes()).hexdigest()
        out = self.run_archive()
        self.assertEqual([f["run_id"] for f in out["failed"]], ["r1"])
        self.assertEqual(out["already_archived"], ["r2"])
        self.assertEqual(hashlib.sha256(victim.read_bytes()).hexdigest(), digest)

    def test_leftover_temporary_folder_reported_not_removed(self):
        (self.dest / "raw").mkdir()
        leftover = self.dest / "raw" / ".r1.partial"
        leftover.mkdir()
        (leftover / "junk").write_text("x")
        out = self.run_archive()
        self.assertEqual([f["run_id"] for f in out["failed"]], ["r1"])
        self.assertEqual(out["archived"], ["r2"])
        self.assertTrue((leftover / "junk").exists())

    def test_nothing_to_archive(self):
        empty = Path(self._tmp.name) / "empty_results"
        self.assertEqual(archive(self.dest, base=empty, device=self.other_fs)["archived"], [])


class TestArchiveCli(ArchiveCase):
    def test_cli_registered_and_same_filesystem_exit_code(self):
        a = cli.build_parser().parse_args(["--results-dir", str(self.base), "archive", "--to", str(self.dest)])
        self.assertEqual((a.cmd, a.kind), ("archive", "raw"))
        err = io.StringIO()
        with redirect_stdout(io.StringIO()):
            sys_stderr, sys.stderr = sys.stderr, err
            try:
                rc = cli.main(["--results-dir", str(self.base), "archive", "--to", str(self.dest)])
            finally:
                sys.stderr = sys_stderr
        self.assertEqual(rc, 2)
        self.assertIn("same filesystem", err.getvalue())


if __name__ == "__main__":
    unittest.main()
