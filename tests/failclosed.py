"""Fail-closed guard for the unit-test process.

Every unit-test module imports this module before it imports any application code:

    import failclosed  # noqa: F401  (must stay first: installs the external-boundary guard)

Importing it installs tests/failclosed_site/failclosed_core.py in this process (see that module
for the protected boundaries), records a fingerprint of the repository and checks it again at
exit. Integration modules (test_db_integration, test_e1_integration) do NOT import it and skip
themselves whenever it is installed: they run only through their separate authorised procedure.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE_DIR = Path(__file__).resolve().parent / "failclosed_site"
if str(SITE_DIR) not in sys.path:
    sys.path.insert(0, str(SITE_DIR))

import failclosed_core as core  # noqa: E402

core.install("parent", ROOT)

FailClosed = core.FailClosed
expect_block = core.expect_block
child_env = core.child_env
consume_unexpected = core.consume_unexpected
unexpected = core.unexpected
ATTEMPTS = core.ATTEMPTS


def tmp_root() -> Path:
    return core.TMP_ROOT


def shim_dir() -> Path:
    return core.SHIM_DIR
