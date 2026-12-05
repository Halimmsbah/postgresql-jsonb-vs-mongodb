"""Q9 execution gate: no measured E1 run without an approved, documented Q9 resolution.

Q9 (warm-up state handling, ``restore`` vs ``reload``) was resolved as ``reload`` on 2026-12-06
(docs/decisions/M3_E1_Q9_resolution.md; gate file config/e1_q9_resolution.json). No mode is ever
selected implicitly: --warmup-mode is always explicit. Both modes stay technically available for
validation pilots and calibration runs, which are not experimental results; measured runs accept
only the resolved mode.

A measured run (result kind ``raw``) is allowed only if all of the following hold:

* ``config/e1_q9_resolution.json`` exists. It is written only by
  ``python -m bench.e1 approve-q9-resolution --mode MODE --by NAME --decision-record PATH``.
* Its content is unmodified since approval (SHA-256 of the content).
* The decision record it names lies under ``docs/decisions/``, is unchanged since approval
  (SHA-256 of the file), and contains exactly one line ``Q9 resolution: <mode>``, naming the
  resolved mode.
* The run's ``--warmup-mode`` equals the resolved mode.
* The calibration file is approved for that same mode (``bench.e1.planning.approved_counts``).

An existing resolution is never overwritten by the tool. Changing it is a deliberate manual act.
"""
from __future__ import annotations

import hashlib
import json
import re
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
Q9_FILE = ROOT / "config" / "e1_q9_resolution.json"
DECISIONS_DIR = Path("docs") / "decisions"
WARMUP_MODES = ("restore", "reload")
_MARKER = re.compile(r"^\s*Q9 resolution:\s*`?(\w+)`?\s*$", re.MULTILINE)


class Q9Unresolved(PermissionError):
    """Measured runs are blocked: Q9 has no approved, documented resolution for this mode."""


def check_mode(mode) -> str:
    """Validate an explicitly given warm-up mode. There is no default and no fallback."""
    if mode not in WARMUP_MODES:
        raise ValueError(f"warmup_mode must be given explicitly as one of {WARMUP_MODES}, got {mode!r}")
    return mode


def _content_digest(data: dict) -> str:
    body = {k: v for k, v in data.items() if k != "sha256"}
    return hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()


def _file_digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _decision_record(rel: str, root: Path | None = None) -> Path:
    root = Path(root or ROOT)
    rel_path = Path(rel)
    if rel_path.is_absolute() or ".." in rel_path.parts:
        raise ValueError(f"decision record must be a repository-relative path, got {rel!r}")
    if rel_path.parts[: len(DECISIONS_DIR.parts)] != DECISIONS_DIR.parts:
        raise ValueError(f"decision record must lie under {DECISIONS_DIR}/, got {rel!r}")
    path = root / rel_path
    if not path.is_file():
        raise ValueError(f"decision record {rel!r} does not exist")
    return path


def _documented_mode(path: Path) -> str:
    found = _MARKER.findall(path.read_text())
    if len(found) != 1 or found[0] not in WARMUP_MODES:
        raise ValueError(f"{path} must contain exactly one line 'Q9 resolution: restore' or "
                         f"'Q9 resolution: reload'; found {found}")
    return found[0]


def load_resolution(path: Path | None = None) -> dict | None:
    path = Path(path or Q9_FILE)
    if not path.exists():
        return None
    return json.loads(path.read_text())


def record_resolution(mode: str, approved_by: str, decision_record: str, path: Path | None = None,
                      root: Path | None = None) -> dict:
    """Record an approved Q9 resolution. Refuses to overwrite an existing one."""
    check_mode(mode)
    if not approved_by or not approved_by.strip():
        raise ValueError("approved_by must name the approver")
    path = Path(path or Q9_FILE)
    if path.exists():
        raise FileExistsError(f"{path} exists; a recorded Q9 resolution is never overwritten by this tool")
    record = _decision_record(decision_record, root)
    documented = _documented_mode(record)
    if documented != mode:
        raise ValueError(f"decision record {decision_record!r} resolves Q9 as {documented!r}, not {mode!r}")
    data = {"question": "Q9 warm-up state handling", "mode": mode, "approved_by": approved_by.strip(),
            "approved_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "decision_record": decision_record,
            "decision_record_sha256": _file_digest(record)}
    data["sha256"] = _content_digest(data)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "x") as fh:                     # exclusive create: never overwrite
        fh.write(json.dumps(data, indent=2, sort_keys=True) + "\n")
    return data


def resolution_state(path: Path | None = None, root: Path | None = None) -> dict:
    """The verified resolution, or raise Q9Unresolved with the reason."""
    data = load_resolution(path)
    if data is None:
        raise Q9Unresolved("Q9 (warm-up state handling) is unresolved; measured E1 runs are blocked until a "
                           "resolution is approved and recorded (python -m bench.e1 approve-q9-resolution)")
    if data.get("sha256") != _content_digest(data):
        raise Q9Unresolved("the Q9 resolution file was modified after approval; measured runs are blocked")
    mode = data.get("mode")
    if mode not in WARMUP_MODES:
        raise Q9Unresolved(f"the Q9 resolution names an unknown mode {mode!r}; measured runs are blocked")
    try:
        record = _decision_record(data.get("decision_record", ""), root)
        documented = _documented_mode(record)
    except ValueError as exc:
        raise Q9Unresolved(f"the Q9 decision record is not valid: {exc}") from None
    if _file_digest(record) != data.get("decision_record_sha256"):
        raise Q9Unresolved("the Q9 decision record changed after approval; measured runs are blocked")
    if documented != mode:
        raise Q9Unresolved(f"the decision record resolves Q9 as {documented!r} but the resolution file says {mode!r}")
    return data


def require_resolution(warmup_mode: str, path: Path | None = None, root: Path | None = None) -> dict:
    """Gate for measured runs: an approved resolution whose mode equals the run's mode."""
    check_mode(warmup_mode)
    data = resolution_state(path, root)
    if data["mode"] != warmup_mode:
        raise Q9Unresolved(f"Q9 is resolved as {data['mode']!r}; a measured run with --warmup-mode "
                           f"{warmup_mode} is not allowed")
    return data


def status(path: Path | None = None, root: Path | None = None) -> dict:
    """Read-only description for the CLI."""
    try:
        data = resolution_state(path, root)
    except Q9Unresolved as exc:
        return {"resolved": False, "measured_runs": "blocked", "reason": str(exc)}
    return {"resolved": True, "measured_runs": f"allowed only with --warmup-mode {data['mode']}", **data}
