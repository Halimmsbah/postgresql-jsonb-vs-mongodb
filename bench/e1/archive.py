"""D6 archiving (M3 specification v1.3 §13): copy complete result folders to another filesystem.

    python -m bench.e1 archive --to /mnt/<drive>/<dir> [--kind raw|calibration|validation]

* Only complete run folders are archived; temporary ``.<run_id>.partial`` folders are ignored.
* Before copying, a source folder must hold exactly the files listed in its ``SHA256SUMS`` plus
  ``SHA256SUMS`` itself, every digest must match, and it must contain no subdirectory.
* The destination must be an existing absolute directory on a different filesystem from the results
  directory (D6: outside the WSL disk), otherwise nothing is done.
* Each folder is copied to ``<dest>/<kind>/.<run_id>.partial``, verified again at the destination and
  only then renamed to ``<dest>/<kind>/<run_id>``.
* An existing destination folder with identical, verified content is reported as already archived;
  any other existing folder, or a leftover temporary folder, is reported as a failure and left as it is.
* This module never modifies, moves or deletes anything in the source, and never deletes anything at
  the destination. Removing local copies is a separate, manual decision.
"""
from __future__ import annotations

import hashlib
import os
import shutil
from pathlib import Path
from typing import Callable

from .results import KINDS, RESULTS_DIR

SUMS = "SHA256SUMS"


class ArchiveError(ValueError):
    """The archive cannot start (bad destination, same filesystem, unknown kind)."""


def _device(path: Path) -> int:
    return os.stat(path).st_dev


def read_sums(folder: Path) -> dict[str, str]:
    """``{file name: sha256}`` from SHA256SUMS; raises ArchiveError on a malformed file."""
    sums: dict[str, str] = {}
    for line in (Path(folder) / SUMS).read_text().splitlines():
        digest, sep, name = line.partition("  ")
        if not sep or len(digest) != 64 or not name or "/" in name or name in (SUMS, ".", ".."):
            raise ArchiveError(f"malformed {SUMS} line in {folder}: {line!r}")
        if name in sums:
            raise ArchiveError(f"duplicate entry {name!r} in {folder}/{SUMS}")
        sums[name] = digest
    return sums


def verify_folder(folder: Path) -> list[str]:
    """Problems found in a run folder (an empty list means complete and intact)."""
    folder = Path(folder)
    if not (folder / SUMS).is_file():
        return [f"{SUMS} missing"]
    try:
        sums = read_sums(folder)
    except ArchiveError as exc:
        return [str(exc)]
    problems = []
    entries = {p.name: p for p in folder.iterdir()}
    for name, p in sorted(entries.items()):
        if p.is_dir():
            problems.append(f"unexpected subdirectory {name!r}")
    present = {n for n, p in entries.items() if p.is_file()} - {SUMS}
    for name in sorted(set(sums) - present):
        problems.append(f"listed file {name!r} missing")
    for name in sorted(present - set(sums)):
        problems.append(f"file {name!r} not listed in {SUMS}")
    for name in sorted(set(sums) & present):
        if hashlib.sha256((folder / name).read_bytes()).hexdigest() != sums[name]:
            problems.append(f"checksum mismatch for {name!r}")
    return problems


def complete_folders(base: Path, kind: str) -> list[Path]:
    root = Path(base) / kind
    if not root.is_dir():
        return []
    return sorted(p for p in root.iterdir() if p.is_dir() and not p.name.startswith("."))


def archive(dest, kind: str = "raw", base=None, device: Callable[[Path], int] = _device) -> dict:
    if kind not in KINDS:
        raise ArchiveError(f"unknown kind {kind!r}; expected one of {KINDS}")
    base = Path(base or RESULTS_DIR)
    dest = Path(dest)
    if not dest.is_absolute():
        raise ArchiveError(f"destination must be an absolute path, got {str(dest)!r}")
    if not dest.is_dir():
        raise ArchiveError(f"destination {dest} must be an existing directory")
    src_root = base / kind
    out = {"kind": kind, "source": str(src_root), "destination": str(dest / kind),
           "archived": [], "already_archived": [], "failed": []}
    if not base.is_dir():
        return out
    if dest.resolve() == base.resolve() or base.resolve() in dest.resolve().parents:
        raise ArchiveError(f"destination {dest} lies inside the results directory {base}")
    if device(dest) == device(base):
        raise ArchiveError(f"destination {dest} is on the same filesystem as {base}; "
                           "D6 requires an archive outside the WSL disk (e.g. under /mnt/<drive>/)")
    folders = complete_folders(base, kind)
    if not folders:
        return out
    target_root = dest / kind
    target_root.mkdir(exist_ok=True)

    for folder in folders:
        rid = folder.name
        problems = verify_folder(folder)
        if problems:
            out["failed"].append({"run_id": rid, "reason": "source not intact: " + "; ".join(problems)})
            continue
        final = target_root / rid
        if final.exists():
            if verify_folder(final) == [] and read_sums(final) == read_sums(folder):
                out["already_archived"].append(rid)
            else:
                out["failed"].append({"run_id": rid, "reason": f"{final} exists with different or "
                                      "unverifiable content; not overwritten"})
            continue
        tmp = target_root / f".{rid}.partial"
        if tmp.exists():
            out["failed"].append({"run_id": rid, "reason": f"leftover temporary folder {tmp} from an earlier "
                                  "archive attempt; inspect it and clear it manually"})
            continue
        tmp.mkdir()
        for name in sorted(read_sums(folder)) + [SUMS]:
            shutil.copyfile(folder / name, tmp / name)
        problems = verify_folder(tmp)
        if problems or read_sums(tmp) != read_sums(folder):
            out["failed"].append({"run_id": rid, "reason": f"verification at the destination failed; {tmp} "
                                  "left for inspection: " + "; ".join(problems or ["SHA256SUMS differ"])})
            continue
        os.rename(tmp, final)
        for p in final.iterdir():
            try:
                p.chmod(0o444)
            except OSError:     # some Windows-backed mounts ignore or refuse POSIX modes
                pass
        out["archived"].append(rid)
    return out
