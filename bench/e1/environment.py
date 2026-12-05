"""Docker identity and safety checks, narrowly scoped container management, environment record.

Only the DBResearch Compose project is ever addressed:

    project  dbresearch      file  docker/compose.yaml      env  .env
    service  postgres -> container dbresearch-postgres, image postgres:19.0-bookworm, volume dbresearch_postgres_data
    service  mongo    -> container dbresearch-mongo,    image mongo:8.0.18,           volume dbresearch_mongo_data

The only state-changing commands are `docker compose ... -p dbresearch start|stop postgres|mongo`
(built from constants; anything else raises). Every other Docker call is read-only
(info, inspect, volume inspect). There is no code path for down/rm/prune/volume removal.
Identity is verified before any start/stop; any mismatch aborts.
"""
from __future__ import annotations

import json
import os
import platform
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PROJECT = "dbresearch"
COMPOSE_FILE = ROOT / "docker" / "compose.yaml"
ENV_FILE = ROOT / ".env"
SERVICES = {
    "postgres": {"container": "dbresearch-postgres", "image": "postgres:19.0-bookworm",
                 "volume": "dbresearch_postgres_data"},
    "mongo": {"container": "dbresearch-mongo", "image": "mongo:8.0.18", "volume": "dbresearch_mongo_data"},
}
ALLOWED_VERBS = ("start", "stop")
TASKLIST = "/mnt/c/Windows/System32/tasklist.exe"
DOCKER_DESKTOP_PROCESSES = ("docker desktop.exe", "com.docker.backend.exe")
MIN_AVAILABLE_BYTES = 1024 ** 3


class EnvironmentAbort(RuntimeError):
    """The expected environment could not be positively identified or is unsafe for a measurement."""


class Docker:
    def __init__(self, run=subprocess.run) -> None:
        self._run = run
        self.log: list[dict] = []

    def _call(self, argv: list[str], timeout: int = 60):
        return self._run(argv, capture_output=True, text=True, timeout=timeout, check=False)

    def info(self) -> dict:
        r = self._call(["docker", "info", "--format", "{{json .}}"])
        if r.returncode != 0:
            raise EnvironmentAbort(f"docker info failed: {r.stderr.strip()[:200]}")
        return json.loads(r.stdout)

    def inspect_container(self, name: str) -> dict | None:
        r = self._call(["docker", "inspect", "--type", "container", name])
        if r.returncode != 0:
            return None
        data = json.loads(r.stdout)
        return data[0] if data else None

    def volume_exists(self, name: str) -> bool:
        return self._call(["docker", "volume", "inspect", name]).returncode == 0

    def compose(self, verb: str, service: str) -> None:
        if verb not in ALLOWED_VERBS:
            raise EnvironmentAbort(f"refusing docker compose {verb!r}: only {ALLOWED_VERBS} are allowed")
        if service not in SERVICES:
            raise EnvironmentAbort(f"refusing to manage unknown service {service!r}")
        argv = ["docker", "compose", "--env-file", str(ENV_FILE), "-f", str(COMPOSE_FILE), "-p", PROJECT, verb, service]
        t = time.time()
        r = self._call(argv, timeout=180)
        self.log.append({"epoch": t, "action": f"compose {verb} {service}", "returncode": r.returncode,
                         "stderr_tail": r.stderr.strip()[-200:]})
        if r.returncode != 0:
            raise EnvironmentAbort(f"docker compose {verb} {service} failed: {r.stderr.strip()[:200]}")


def _compose_file_facts(path: Path = COMPOSE_FILE) -> dict:
    """Light parse of the compose file (no YAML dependency): project name, container names, images."""
    text = path.read_text()
    facts = {"name": None, "containers": [], "images": []}
    for raw in text.splitlines():
        line = raw.strip()
        if raw.startswith("name:"):
            facts["name"] = line.split(":", 1)[1].strip().strip("'\"")
        elif line.startswith("container_name:"):
            facts["containers"].append(line.split(":", 1)[1].strip().strip("'\""))
        elif line.startswith("image:"):
            facts["images"].append(line.split(":", 1)[1].strip().strip("'\""))
    return facts


def verify_identity(docker: Docker) -> dict:
    """Positively identify the DBResearch engine, project, services, containers and volumes."""
    if os.environ.get("DOCKER_HOST") not in (None, "", "unix:///var/run/docker.sock"):
        raise EnvironmentAbort(f"DOCKER_HOST points elsewhere ({os.environ['DOCKER_HOST']}); refusing")
    if os.environ.get("DOCKER_CONTEXT") not in (None, "", "default"):
        raise EnvironmentAbort(f"DOCKER_CONTEXT is {os.environ['DOCKER_CONTEXT']!r}; only the default "
                               "(local WSL engine) context is allowed")
    info = docker.info()
    engine = {k: info.get(k) for k in ("Name", "OperatingSystem", "ServerVersion", "DockerRootDir", "KernelVersion")}
    if "docker desktop" in str(info.get("OperatingSystem", "")).lower() or str(info.get("Name")) == "docker-desktop":
        raise EnvironmentAbort(f"the docker CLI is talking to Docker Desktop ({engine}); refusing")
    facts = _compose_file_facts()
    expected_containers = sorted(s["container"] for s in SERVICES.values())
    if facts["name"] != PROJECT or sorted(facts["containers"]) != expected_containers \
            or sorted(facts["images"]) != sorted(s["image"] for s in SERVICES.values()):
        raise EnvironmentAbort(f"docker/compose.yaml does not match the expected DBResearch definition: {facts}")
    services = {}
    for svc, exp in SERVICES.items():
        c = docker.inspect_container(exp["container"])
        if c is None:
            raise EnvironmentAbort(f"container {exp['container']} not found")
        labels = c.get("Config", {}).get("Labels", {}) or {}
        checks = {
            "name": c.get("Name") == "/" + exp["container"],
            "project_label": labels.get("com.docker.compose.project") == PROJECT,
            "service_label": labels.get("com.docker.compose.service") == svc,
            "image": c.get("Config", {}).get("Image") == exp["image"],
            "volume_mounted": any(m.get("Name") == exp["volume"] for m in c.get("Mounts", [])),
            "volume_exists": docker.volume_exists(exp["volume"]),
            "compose_file_label": str(labels.get("com.docker.compose.project.config_files", "")).endswith(
                "docker/compose.yaml"),
        }
        if not all(checks.values()):
            raise EnvironmentAbort(f"{svc}: identity checks failed {checks}")
        services[svc] = {"container": exp["container"], "id": c.get("Id"), "image": exp["image"],
                         "volume": exp["volume"], "running": bool(c.get("State", {}).get("Running")),
                         "checks": checks}
    return {"engine": engine, "project": PROJECT, "compose_file": str(COMPOSE_FILE), "services": services}


def docker_desktop_status(attested: bool = False, run=subprocess.run, tasklist: str = TASKLIST) -> dict:
    """verified_closed | attested | (abort when running or unverifiable without attestation)."""
    try:
        r = run([tasklist, "/FO", "CSV", "/NH"], capture_output=True, text=True, timeout=30, check=False)
        available = r.returncode == 0 and bool(r.stdout.strip())
    except (FileNotFoundError, PermissionError, OSError, subprocess.TimeoutExpired):
        available, r = False, None
    if available:
        names = {line.split('","')[0].strip('"').lower() for line in r.stdout.splitlines() if line.strip()}
        running = sorted(p for p in DOCKER_DESKTOP_PROCESSES if p in names)
        if running:
            raise EnvironmentAbort(f"Docker Desktop is running ({running}); close it before measuring")
        return {"status": "verified_closed", "method": "tasklist.exe via WSL interop", "checked": list(DOCKER_DESKTOP_PROCESSES)}
    if not attested:
        raise EnvironmentAbort("cannot verify that Docker Desktop is closed (WSL interop/tasklist.exe unavailable); "
                               "pass --attest-docker-desktop-closed to record an operator attestation")
    return {"status": "attested", "method": "operator attestation (tasklist.exe unavailable)"}


def wait_ready(engine: str, timeout_s: float = 90.0) -> dict:
    from bench.db.connections import MongoSettings, PostgresSettings, connect_mongo, connect_postgres
    t0 = time.time()
    last = None
    while time.time() - t0 < timeout_s:
        try:
            if engine == "postgres":
                c = connect_postgres(PostgresSettings.from_env())
                c.execute("SELECT 1")
                c.close()
            else:
                connect_mongo(MongoSettings.from_env()).close()
            return {"engine": engine, "ready_after_s": round(time.time() - t0, 2)}
        except Exception as exc:
            last = f"{type(exc).__name__}"
            time.sleep(1)
    raise EnvironmentAbort(f"{engine} not ready after {timeout_s}s ({last})")


def switch_to(engine: str, docker: Docker, identity: dict) -> dict:
    """Stop the other engine (if running), start the selected one (if stopped), wait for readiness,
    and confirm the final container states."""
    other = "mongo" if engine == "postgres" else "postgres"
    if identity["services"][other]["running"]:
        docker.compose("stop", other)
    if not identity["services"][engine]["running"]:
        docker.compose("start", engine)
    ready = wait_ready(engine)
    return {"transitions": list(docker.log), "ready": ready, **confirm_exclusive(engine, docker)}


def confirm_exclusive(engine: str, docker: Docker) -> dict:
    other = "mongo" if engine == "postgres" else "postgres"
    states = {}
    for svc in SERVICES:
        c = docker.inspect_container(SERVICES[svc]["container"])
        states[svc] = bool(c and c.get("State", {}).get("Running"))
    if not states[engine] or states[other]:
        raise EnvironmentAbort(f"expected only {engine} running, found {states}")
    return {"running": states}


def memory_precheck() -> dict:
    import psutil
    vm, sw = psutil.virtual_memory(), psutil.swap_memory()
    if vm.available < MIN_AVAILABLE_BYTES:
        raise EnvironmentAbort(f"available memory {vm.available} B < 1 GiB")
    return {"total_bytes": vm.total, "available_bytes": vm.available, "swap_total_bytes": sw.total,
            "swap_used_bytes": sw.used}


def environment_record() -> dict:
    import psutil
    try:
        proc_version = Path("/proc/version").read_text().strip()
    except OSError:
        proc_version = None
    cpu = None
    try:
        for line in Path("/proc/cpuinfo").read_text().splitlines():
            if line.startswith("model name"):
                cpu = line.split(":", 1)[1].strip()
                break
    except OSError:
        pass
    git = {}
    for key, argv in {"commit": ["git", "rev-parse", "HEAD"], "branch": ["git", "rev-parse", "--abbrev-ref", "HEAD"],
                      "dirty": ["git", "status", "--porcelain"]}.items():
        try:
            r = subprocess.run(argv, cwd=ROOT, capture_output=True, text=True, timeout=10)
            git[key] = r.stdout.strip() if key != "dirty" else bool(r.stdout.strip())
        except Exception:
            git[key] = None
    du = shutil.disk_usage(ROOT)
    return {"python": sys.version.split()[0], "platform": platform.platform(), "proc_version": proc_version,
            "wsl": bool(proc_version and "microsoft" in proc_version.lower()), "cpu_model": cpu,
            "logical_cpus": os.cpu_count(), "memory_total_bytes": psutil.virtual_memory().total,
            "disk_free_bytes_project_fs": du.free, "git": git,
            "note": "WSL2 virtualization may bias absolute timings; no bare-metal equivalence is claimed"}
