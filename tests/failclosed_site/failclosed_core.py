"""Fail-closed boundary guard for the unit-test process and every child process it starts.

Why: on 2026-12-05 a unit test whose only protection was an application-level gate reached
the real Docker engine and both databases once that gate was disabled by a mutation test
(incidents/20261205T2127Z_e1_gate_mutation/). This guard protects the *external boundaries*
themselves, independently of any application code or gate:

* processes   subprocess.Popen refuses docker/compose, tasklist.exe, anything under /mnt/,
              database clients and every executable not on a short allowlist; Python and
              shell children must carry the guard environment (see child_env()).
* Docker      bench.e1.environment.Docker refuses to call the real subprocess runner;
              injected fake runners (FakeRun) keep working.
* databases   psycopg.connect / psycopg.Connection.connect and pymongo.MongoClient refuse to
              construct real connections (patched when the driver is imported, so importing
              a driver is not forced). Injected MagicMock connections keep working.
* network     socket connect to any AF_INET/AF_INET6 address, and to AF_UNIX Docker /
              PostgreSQL / MongoDB sockets, is refused.
* credentials reading a repository file named .env is refused.
* files       writes, renames, deletions and mode changes inside the repository are refused
              (except __pycache__); repository constants (results, calibration, Q9, .env) are
              redirected into a temporary root, so the real .env is never read.
* credentials POSTGRES_*, MONGO_*, PG*, DOCKER_* and the integration opt-in variables are
              removed from the environment; database ports are forced to 127.0.0.1:1.

Every refused action raises FailClosed, a BaseException: ``except Exception`` in application
code cannot swallow it. Every refused action is also recorded in ATTEMPTS. Attempts made
outside ``expect_block()`` are *unexpected*: at exit they are printed and the process exit
status is forced to 70, even if some code caught the exception. In the parent test process
the repository state is fingerprinted at installation and at exit; any change forces exit 71.
"""
from __future__ import annotations

import atexit
import builtins
import hashlib
import importlib.abc
import importlib.machinery
import io
import os
import shutil
import socket
import stat
import subprocess
import sys
import tempfile
import threading
import traceback
from contextlib import contextmanager
from pathlib import Path

SITE_DIR = Path(__file__).resolve().parent
GUARD_DOCKER_HOST = "unix:///nonexistent/failclosed-docker.sock"
EXIT_UNEXPECTED_ATTEMPT = 70
EXIT_REPOSITORY_CHANGED = 71

BLOCKED_EXECUTABLES = frozenset({
    "docker", "docker.exe", "docker-compose", "com.docker.cli", "com.docker.backend.exe",
    "tasklist", "tasklist.exe", "wsl", "wsl.exe", "powershell", "powershell.exe", "pwsh", "cmd.exe",
    "psql", "pg_ctl", "pg_dump", "pg_restore", "pg_isready", "postgres",
    "mongosh", "mongo", "mongod", "mongodump", "mongorestore",
    "systemctl", "service", "sudo", "su", "nc", "ncat", "curl", "wget", "ssh", "socat",
})
ALLOWED_EXECUTABLES = frozenset({"git", "uname"})   # read-only; platform.processor() runs uname -p
SHELLS = frozenset({"bash", "sh", "dash"})
STRIP_PREFIXES = ("POSTGRES_", "MONGO_", "PG", "DOCKER_")
STRIP_EXACT = frozenset({"BENCH_DB_TESTS", "BENCH_E1_TESTS", "BENCH_E1_ATTEST_DOCKER_DESKTOP_CLOSED",
                         "E1_ATTEST_DOCKER_DESKTOP_CLOSED", "COMPOSE_FILE", "COMPOSE_PROJECT_NAME"})
FORCED_ENV = {"BENCH_PG_HOST": "127.0.0.1", "BENCH_PG_PORT": "1", "BENCH_MONGO_HOST": "127.0.0.1",
              "BENCH_MONGO_PORT": "1", "PGCONNECT_TIMEOUT": "1", "BENCH_FAILCLOSED": "1"}
UNIX_SOCKET_MARKERS = ("docker.sock", ".s.PGSQL", "mongodb-")
FINGERPRINT_EXCLUDE_DIRS = frozenset({".git", ".venv", "venv", "__pycache__", ".mypy_cache", ".pytest_cache"})
METADATA_ONLY = frozenset({".env"})          # never read: size, mtime, inode and mode only
CONTENT_HASH_LIMIT = 64 * 1024 * 1024


class FailClosed(BaseException):
    """A test tried to cross a real external boundary (Docker, database, network, repository files)."""


INSTALLED = False
ROLE: str | None = None
REPO: Path | None = None
TMP_ROOT: Path | None = None
SHIM_DIR: Path | None = None
ATTEMPTS: list[dict] = []
BASELINE: dict | None = None
_PID: int | None = None
_EXPECT_DEPTH = 0
_CONSUMED: set[int] = set()

_REAL_POPEN = subprocess.Popen
_REAL_RUN = subprocess.run
_REAL_OPEN = builtins.open
_REAL_OS = {name: getattr(os, name) for name in ("open", "mkdir", "rename", "replace", "remove", "unlink",
                                                  "rmdir", "chmod", "truncate", "symlink", "link", "utime")}
_REAL_RMTREE = shutil.rmtree
_REAL_CONNECT = socket.socket.connect
_REAL_CONNECT_EX = socket.socket.connect_ex
_REAL_POSIX_SPAWN = {n: getattr(os, n) for n in ("posix_spawn", "posix_spawnp") if hasattr(os, n)}
_DIRECT_EXEC = ("system", "execv", "execve", "spawnv", "spawnve", "spawnvp", "spawnvpe", "forkpty")
_LOCAL = threading.local()


# ------------------------------------------------------------------------------ attempts
def _record(kind: str, detail: str) -> None:
    entry = {"kind": kind, "detail": detail, "expected": _EXPECT_DEPTH > 0, "pid": os.getpid(),
             "where": "".join(traceback.format_stack(limit=8)[:-2])}
    ATTEMPTS.append(entry)
    raise FailClosed(f"fail-closed guard blocked {kind}: {detail}")


@contextmanager
def expect_block():
    """Mark blocked attempts inside this block as expected (they still raise FailClosed)."""
    global _EXPECT_DEPTH
    _EXPECT_DEPTH += 1
    try:
        yield
    finally:
        _EXPECT_DEPTH -= 1


def unexpected() -> list[dict]:
    return [a for i, a in enumerate(ATTEMPTS) if not a["expected"] and i not in _CONSUMED]


def consume_unexpected() -> list[dict]:
    """For tests that deliberately provoke an unexpected attempt: return and acknowledge them."""
    out = []
    for i, a in enumerate(ATTEMPTS):
        if not a["expected"] and i not in _CONSUMED:
            _CONSUMED.add(i)
            out.append(a)
    return out


# ------------------------------------------------------------------------------ processes
def _argv(args) -> list[str]:
    if isinstance(args, (str, bytes, os.PathLike)):
        return [os.fsdecode(args)]
    return [os.fsdecode(a) for a in args]


def _is_python(path: str) -> bool:
    name = os.path.basename(path).lower()
    return path == sys.executable or name.startswith("python")


def _guard_env_ok(env) -> str | None:
    env = os.environ if env is None else env
    problems = []
    if env.get("BENCH_FAILCLOSED") != "1":
        problems.append("BENCH_FAILCLOSED != 1")
    if str(SITE_DIR) not in env.get("PYTHONPATH", "").split(os.pathsep):
        problems.append("guard site directory missing from PYTHONPATH")
    if env.get("DOCKER_HOST") != GUARD_DOCKER_HOST:
        problems.append("DOCKER_HOST is not the guard value")
    for k, v in FORCED_ENV.items():
        if env.get(k) != v:
            problems.append(f"{k} != {v}")
    return "; ".join(problems) or None


def check_process(args, kwargs) -> None:
    if kwargs.get("shell"):
        _record("process", f"shell=True is not allowed in tests: {args!r}")
    argv = _argv(args)
    exe = os.fsdecode(kwargs.get("executable") or argv[0])
    name = os.path.basename(exe).lower()
    if exe.startswith("/mnt/") or name in BLOCKED_EXECUTABLES:
        _record("process", f"external executable {exe!r}: {argv}")
    if name in ALLOWED_EXECUTABLES:
        return
    if _is_python(exe) or name in SHELLS:
        if _is_python(exe) and any(a in ("-I", "-E", "-S") for a in argv[1:3]):
            _record("process", f"python child with isolation flags would escape the guard: {argv}")
        problem = _guard_env_ok(kwargs.get("env"))
        if problem:
            _record("process", f"child {argv[:3]} without the guard environment ({problem}); use child_env()")
        return
    _record("process", f"executable not on the test allowlist: {exe!r}")


class GuardedPopen(_REAL_POPEN):
    def __init__(self, args, *a, **kw):
        if a:
            _record("process", "positional Popen arguments are not allowed in tests")
        check_process(args, kw)
        _LOCAL.in_popen = True
        try:
            super().__init__(args, **kw)
        finally:
            _LOCAL.in_popen = False


def _guard_posix_spawn(name: str):
    real = _REAL_POSIX_SPAWN[name]

    def guarded(path, argv, env, *a, **kw):
        if not getattr(_LOCAL, "in_popen", False):
            _record("process", f"os.{name} outside subprocess.Popen: {os.fsdecode(path)}")
        return real(path, argv, env, *a, **kw)
    return guarded


def _guard_direct_exec(name: str):
    def refuse(*a, **kw):
        _record("process", f"os.{name}{a[:2]!r} (direct process creation is not allowed in tests)")
    return refuse


# ------------------------------------------------------------------------------ network
def _check_address(sock, address) -> None:
    if sock.family in (socket.AF_INET, socket.AF_INET6):
        _record("network", f"connect to {address!r}")
    if sock.family == getattr(socket, "AF_UNIX", None):
        text = os.fsdecode(address) if isinstance(address, (str, bytes)) else str(address)
        if any(m in text for m in UNIX_SOCKET_MARKERS):
            _record("network", f"connect to unix socket {text!r}")


def _guarded_connect(self, address):
    _check_address(self, address)
    return _REAL_CONNECT(self, address)


def _guarded_connect_ex(self, address):
    _check_address(self, address)
    return _REAL_CONNECT_EX(self, address)


# ------------------------------------------------------------------------------ files
def _in_repo(path) -> bool:
    if REPO is None or isinstance(path, int):
        return False
    try:
        p = os.path.realpath(os.fsdecode(path))
    except (TypeError, ValueError):
        return False
    repo = str(REPO)
    if not (p == repo or p.startswith(repo + os.sep)):
        return False
    return f"{os.sep}__pycache__{os.sep}" not in p + os.sep


def _check_write(op: str, *paths) -> None:
    for p in paths:
        if _in_repo(p):
            _record("filesystem", f"{op} inside the repository: {os.fsdecode(p)}")


def _is_env_file(path) -> bool:
    if not _in_repo(path):
        return False
    return os.path.basename(os.path.realpath(os.fsdecode(path))) == ".env"


def _guarded_open(file, mode="r", *a, **kw):
    if any(c in mode for c in "wax+"):
        _check_write(f"open(mode={mode!r})", file)
    elif _is_env_file(file):
        _record("credentials", f"read of the real credentials file {os.fsdecode(file)}")
    return _REAL_OPEN(file, mode, *a, **kw)


_WRITE_FLAGS = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND


def _guarded_os_open(path, flags, *a, dir_fd=None, **kw):
    if dir_fd is None and flags & _WRITE_FLAGS:
        _check_write("os.open(write)", path)
    elif dir_fd is None and _is_env_file(path):
        _record("credentials", f"os.open of the real credentials file {os.fsdecode(path)}")
    if dir_fd is None:
        return _REAL_OS["open"](path, flags, *a, **kw)
    return _REAL_OS["open"](path, flags, *a, dir_fd=dir_fd, **kw)


def _wrap_path_op(name: str, nargs: int):
    real = _REAL_OS[name]

    def guarded(*args, **kw):
        if kw.get("dir_fd") is None and kw.get("src_dir_fd") is None and kw.get("dst_dir_fd") is None:
            _check_write(f"os.{name}", *args[:nargs])
        return real(*args, **kw)
    guarded.__name__ = name
    return guarded


def _guarded_rmtree(path, *a, **kw):
    _check_write("shutil.rmtree", path)
    return _REAL_RMTREE(path, *a, **kw)


# ------------------------------------------------------------------------------ drivers and bench
def _blocked(kind: str, what: str):
    def refuse(*a, **kw):
        _record(kind, what)
    return refuse


def _patch_psycopg(mod) -> None:
    refuse = _blocked("database", "psycopg connection (PostgreSQL)")
    mod.connect = refuse
    for cls_name in ("Connection", "AsyncConnection"):
        cls = getattr(mod, cls_name, None)
        if cls is not None:
            cls.connect = classmethod(lambda cls, *a, **kw: refuse())
            cls._connect_gen = classmethod(lambda cls, *a, **kw: refuse())


def _patch_pymongo(mod) -> None:
    refuse = _blocked("database", "pymongo MongoClient (MongoDB)")

    def init(self, *a, **kw):
        refuse()
    mod.MongoClient.__init__ = init


def _patch_bench_connections(mod) -> None:
    mod.DEFAULT_ENV_FILE = TMP_ROOT / "no-such.env"


def _patch_bench_environment(mod) -> None:
    mod.ENV_FILE = TMP_ROOT / "no-such.env"
    real_call = mod.Docker._call
    if getattr(real_call, "_failclosed", False):
        return

    def _call(self, argv, timeout=60):
        if self._run is _REAL_RUN:
            _record("docker", f"real Docker runner: {argv}")
        return real_call(self, argv, timeout)
    _call._failclosed = True
    mod.Docker._call = _call


def _patch_mp_util(mod) -> None:
    real = mod.spawnv_passfds
    if getattr(real, "_failclosed", False):
        return

    def spawnv_passfds(path, args, passfds):
        if not _is_python(os.fsdecode(path)):
            _record("process", f"multiprocessing spawn of a non-Python executable {path!r}")
        saved = {k: os.environ.get(k) for k in ("PYTHONPATH", "DOCKER_HOST", "BENCH_FAILCLOSED_TMP")}
        env = child_env()
        try:
            for k in saved:
                os.environ[k] = env[k]
            return real(path, args, passfds)
        finally:
            for k, v in saved.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v
    spawnv_passfds._failclosed = True
    mod.spawnv_passfds = spawnv_passfds


def _patch_attr(**values):
    def patch(mod):
        for k, v in values.items():
            if hasattr(mod, k):
                setattr(mod, k, v())
    return patch


HOOKS = {
    "psycopg": _patch_psycopg,
    "pymongo": _patch_pymongo,
    "multiprocessing.util": _patch_mp_util,
    "bench.db.connections": _patch_bench_connections,
    "bench.db.cli": _patch_attr(DEFAULT_ENV_FILE=lambda: TMP_ROOT / "no-such.env"),
    "bench.e1.environment": _patch_bench_environment,
    "bench.e1.orchestrate": _patch_attr(ENV_FILE=lambda: TMP_ROOT / "no-such.env"),
    "bench.e1.results": _patch_attr(RESULTS_DIR=lambda: TMP_ROOT / "results_e1"),
    "bench.e1.cli": _patch_attr(RESULTS_DIR=lambda: TMP_ROOT / "results_e1"),
    "bench.e1.archive": _patch_attr(RESULTS_DIR=lambda: TMP_ROOT / "results_e1"),
    "bench.e1.planning": _patch_attr(CALIBRATION_FILE=lambda: TMP_ROOT / "config" / "e1_calibration.json"),
    "bench.e1.q9": _patch_attr(Q9_FILE=lambda: TMP_ROOT / "config" / "e1_q9_resolution.json"),
}


class _HookLoader(importlib.abc.Loader):
    def __init__(self, inner, name):
        self._inner, self._name = inner, name

    def create_module(self, spec):
        return self._inner.create_module(spec)

    def exec_module(self, module):
        self._inner.exec_module(module)
        HOOKS[self._name](module)

    def __getattr__(self, item):
        return getattr(self._inner, item)


class _HookFinder(importlib.abc.MetaPathFinder):
    def find_spec(self, name, path, target=None):
        if name not in HOOKS:
            return None
        for finder in sys.meta_path:
            if finder is self or not hasattr(finder, "find_spec"):
                continue
            spec = finder.find_spec(name, path, target)
            if spec is not None:
                if spec.loader is not None:
                    spec.loader = _HookLoader(spec.loader, name)
                return spec
        return None


# ------------------------------------------------------------------------------ environment
def sanitize_environ(env, keep_credentials: bool = False) -> None:
    """Remove credentials, Docker settings and integration opt-ins; force unreachable database ports.
    keep_credentials is used only in child processes: their environment was already built by
    child_env() from the sanitized parent, so any POSTGRES_/MONGO_ value left is a test's dummy value."""
    for k in list(env):
        if k in STRIP_EXACT or k.startswith("DOCKER_") or (
                not keep_credentials and k.startswith(STRIP_PREFIXES)):
            del env[k]
    env.update(FORCED_ENV)


def child_env(extra: dict | None = None) -> dict:
    """Environment for a test child process: no credentials, unreachable Docker and databases,
    guard installed by sitecustomize, private temporary root, fail-fast shims first on PATH."""
    env = dict(os.environ)
    sanitize_environ(env)
    env.update(extra or {})
    child_tmp = tempfile.mkdtemp(prefix="child_", dir=TMP_ROOT)
    path = os.pathsep.join(x for x in (str(SHIM_DIR), env.get("PATH", "")) if x)
    env.update(FORCED_ENV)
    env.update({"PYTHONPATH": os.pathsep.join((str(SITE_DIR), str(REPO))), "DOCKER_HOST": GUARD_DOCKER_HOST,
                "BENCH_FAILCLOSED_REPO": str(REPO), "BENCH_FAILCLOSED_TMP": child_tmp, "PATH": path})
    return env


def _write_shims(directory: Path) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    for name in ("docker", "docker-compose", "tasklist.exe", "psql", "mongosh", "pg_isready"):
        p = directory / name
        p.write_text("#!/bin/sh\necho \"fail-closed shim: $0 $*\" >&2\n"
                     f"echo \"$0 $*\" >> \"{directory}/calls.log\"\nexit 97\n")
        p.chmod(0o755)


# ------------------------------------------------------------------------------ repository state
def fingerprint(repo: Path | None = None) -> dict:
    """Content hashes of every repository file (except .git, virtualenvs and bytecode caches);
    metadata only for .env (never read); git HEAD and porcelain status."""
    repo = Path(repo or REPO)
    files = {}
    for dirpath, dirnames, filenames in os.walk(repo):
        dirnames[:] = sorted(d for d in dirnames if d not in FINGERPRINT_EXCLUDE_DIRS)
        for fn in sorted(filenames):
            p = Path(dirpath) / fn
            rel = str(p.relative_to(repo))
            try:
                st = p.lstat()
            except FileNotFoundError:
                continue
            if rel in METADATA_ONLY or not stat.S_ISREG(st.st_mode) or st.st_size > CONTENT_HASH_LIMIT:
                files[rel] = f"meta:{st.st_size}:{st.st_mtime_ns}:{st.st_ino}:{oct(st.st_mode)}"
            else:
                h = hashlib.sha256()
                with _REAL_OPEN(p, "rb") as fh:
                    for chunk in iter(lambda: fh.read(1 << 20), b""):
                        h.update(chunk)
                files[rel] = f"sha256:{h.hexdigest()}:{oct(st.st_mode)}"
    git = {}
    for key, argv in (("head", ["git", "rev-parse", "HEAD"]),
                      ("status", ["git", "status", "--porcelain=v1", "--untracked-files=all"])):
        r = _REAL_RUN(argv, cwd=repo, capture_output=True, text=True)
        git[key] = r.stdout.strip() if r.returncode == 0 else f"error:{r.returncode}"
    return {"files": files, "git": git}


def diff_fingerprints(a: dict, b: dict) -> list[str]:
    out = []
    for rel in sorted(set(a["files"]) | set(b["files"])):
        if a["files"].get(rel) != b["files"].get(rel):
            out.append(f"{rel}: {a['files'].get(rel, 'absent')} -> {b['files'].get(rel, 'absent')}")
    if a["git"] != b["git"]:
        out.append(f"git: {a['git']} -> {b['git']}")
    return out


# ------------------------------------------------------------------------------ install / exit
def _at_exit() -> None:
    if os.getpid() != _PID:
        return
    problems, code = [], 0
    bad = unexpected()
    if bad:
        code = EXIT_UNEXPECTED_ATTEMPT
        problems.append(f"{len(bad)} UNEXPECTED blocked attempt(s):")
        problems += [f"  - {a['kind']}: {a['detail']}" for a in bad]
    changed = []
    if ROLE == "parent" and BASELINE is not None:
        changed = diff_fingerprints(BASELINE, fingerprint())
        if changed:
            code = code or EXIT_REPOSITORY_CHANGED
            problems.append(f"repository state CHANGED during the test run ({len(changed)}):")
            problems += [f"  - {c}" for c in changed[:50]]
    summary = (f"failclosed[{ROLE} pid {os.getpid()}]: blocked attempts {len(ATTEMPTS)} "
               f"(expected {sum(a['expected'] for a in ATTEMPTS)}, acknowledged {len(_CONSUMED)}, "
               f"unexpected {len(bad)})")
    if ROLE == "parent" and BASELINE is not None:
        summary += f"; repository files checked {len(BASELINE['files'])}: {'CHANGED' if changed else 'unchanged'}"
    if ROLE == "parent" or ATTEMPTS or problems:   # children stay silent unless something was blocked
        sys.stderr.write(summary + "\n" + "".join(p + "\n" for p in problems))
    sys.stderr.flush()
    if code:
        sys.stdout.flush()
        os._exit(code)


def install(role: str, repo: Path, tmp_root: Path | None = None) -> None:
    """Install every guard layer once per process."""
    global INSTALLED, ROLE, REPO, TMP_ROOT, SHIM_DIR, BASELINE, _PID
    if INSTALLED:
        return
    ROLE, REPO, _PID = role, Path(repo).resolve(), os.getpid()
    TMP_ROOT = Path(tmp_root or tempfile.mkdtemp(prefix="bench_failclosed_")).resolve()
    if role == "parent":
        BASELINE = fingerprint(REPO)
    SHIM_DIR = TMP_ROOT / "shims"
    _write_shims(SHIM_DIR)
    sanitize_environ(os.environ, keep_credentials=(role == "child"))
    os.environ["BENCH_FAILCLOSED_TMP"] = str(TMP_ROOT)
    os.environ["BENCH_FAILCLOSED_REPO"] = str(REPO)
    if role == "child":       # grandchildren and any docker CLI only ever see an unreachable engine
        os.environ["DOCKER_HOST"] = GUARD_DOCKER_HOST
    # processes and network
    subprocess.Popen = GuardedPopen
    socket.socket.connect = _guarded_connect
    socket.socket.connect_ex = _guarded_connect_ex
    for name in _REAL_POSIX_SPAWN:
        setattr(os, name, _guard_posix_spawn(name))
    for name in _DIRECT_EXEC:
        if hasattr(os, name):
            setattr(os, name, _guard_direct_exec(name))
    # files
    builtins.open = _guarded_open
    io.open = _guarded_open
    os.open = _guarded_os_open
    for name, n in (("mkdir", 1), ("rename", 2), ("replace", 2), ("remove", 1), ("unlink", 1), ("rmdir", 1),
                    ("chmod", 1), ("truncate", 1), ("symlink", 2), ("link", 2), ("utime", 1)):
        setattr(os, name, _wrap_path_op(name, n))
    shutil.rmtree = _guarded_rmtree
    # drivers and bench modules: patch now if imported, and on import otherwise
    sys.meta_path.insert(0, _HookFinder())
    for name, hook in HOOKS.items():
        if name in sys.modules:
            hook(sys.modules[name])
    atexit.register(_at_exit)
    INSTALLED = True


def status() -> dict:
    return {"installed": INSTALLED, "role": ROLE, "repo": str(REPO), "tmp_root": str(TMP_ROOT),
            "attempts": len(ATTEMPTS), "unexpected": len(unexpected())}
