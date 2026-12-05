"""Installs the fail-closed guard in every Python child process started by a unit test.

The parent test process starts Python children only with tests.failclosed.child_env(), which puts
this directory first on PYTHONPATH and sets BENCH_FAILCLOSED=1; site.py then imports this module
before any test or application code runs. If the guard cannot be installed the child stops at once
(exit 72) instead of running unguarded.
"""
import os
import sys

if os.environ.get("BENCH_FAILCLOSED") == "1":
    try:
        import failclosed_core
        failclosed_core.install("child", os.environ["BENCH_FAILCLOSED_REPO"], os.environ.get("BENCH_FAILCLOSED_TMP"))
    except BaseException as exc:  # noqa: BLE001 - an unguarded child must never run
        sys.stderr.write(f"failclosed: could not install the guard in a child process: {exc!r}\n")
        os._exit(72)
