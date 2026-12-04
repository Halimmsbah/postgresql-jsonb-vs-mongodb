"""Connection settings and connection factories.

Credentials come only from environment variables. A ``.env`` file can be read
to populate missing variables (it is never written, and its values are never
printed). Connections are built from keyword arguments, never from URIs that
contain passwords, so credentials cannot leak through logged connection strings.

Environment variables
---------------------
Required (already in the project's .env):
    POSTGRES_USER, POSTGRES_PASSWORD, POSTGRES_DB
    MONGO_INITDB_ROOT_USERNAME, MONGO_INITDB_ROOT_PASSWORD
Optional (defaults match docker/compose.yaml):
    BENCH_PG_HOST=127.0.0.1   BENCH_PG_PORT=5433
    BENCH_MONGO_HOST=127.0.0.1 BENCH_MONGO_PORT=27018
    BENCH_MONGO_DB=benchmark   BENCH_MONGO_AUTH_DB=admin
The MongoDB root user created by MONGO_INITDB_ROOT_* lives in the ``admin``
database, so ``authSource`` defaults to ``admin``.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_ENV_FILE = ROOT / ".env"
APP_NAME = "db-benchmark-m2"


class ConfigError(RuntimeError):
    """Missing or invalid connection configuration (never contains secret values)."""


def read_env_file(path: str | Path | None = None, environ: dict | None = None) -> list[str]:
    """Load KEY=VALUE lines into ``environ`` without overriding existing keys.

    Returns the list of keys that were set (names only). Comments, blank lines
    and ``export`` prefixes are supported; surrounding quotes are stripped.
    """
    environ = os.environ if environ is None else environ
    path = Path(path) if path else DEFAULT_ENV_FILE
    if not path.exists():
        return []
    loaded = []
    for raw in path.read_text().splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        if line.startswith("export "):
            line = line[len("export "):].strip()
        key, _, value = line.partition("=")
        key, value = key.strip(), value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
            value = value[1:-1]
        if key and key not in environ:
            environ[key] = value
            loaded.append(key)
    return loaded


def _require(environ: dict, names: list[str]) -> None:
    missing = [n for n in names if not environ.get(n)]
    if missing:
        raise ConfigError("missing environment variables: " + ", ".join(missing)
                          + " (set them in .env or the shell; values are never printed)")


def _port(environ: dict, name: str, default: int) -> int:
    value = environ.get(name, str(default))
    try:
        port = int(value)
    except ValueError:
        raise ConfigError(f"{name} must be an integer port") from None
    if not 0 < port < 65536:
        raise ConfigError(f"{name} out of range")
    return port


@dataclass(frozen=True)
class PostgresSettings:
    host: str
    port: int
    user: str
    dbname: str
    password: str = field(repr=False)

    def __repr__(self) -> str:  # password never shown
        return f"PostgresSettings(host={self.host!r}, port={self.port}, user={self.user!r}, dbname={self.dbname!r}, password='***')"

    __str__ = __repr__

    def describe(self) -> dict:
        return {"host": self.host, "port": self.port, "user": self.user, "dbname": self.dbname}

    @classmethod
    def from_env(cls, environ: dict | None = None) -> "PostgresSettings":
        environ = os.environ if environ is None else environ
        _require(environ, ["POSTGRES_USER", "POSTGRES_PASSWORD", "POSTGRES_DB"])
        return cls(host=environ.get("BENCH_PG_HOST", "127.0.0.1"), port=_port(environ, "BENCH_PG_PORT", 5433),
                   user=environ["POSTGRES_USER"], dbname=environ["POSTGRES_DB"],
                   password=environ["POSTGRES_PASSWORD"])


@dataclass(frozen=True)
class MongoSettings:
    host: str
    port: int
    user: str
    database: str
    auth_db: str
    password: str = field(repr=False)

    def __repr__(self) -> str:
        return (f"MongoSettings(host={self.host!r}, port={self.port}, user={self.user!r}, "
                f"database={self.database!r}, auth_db={self.auth_db!r}, password='***')")

    __str__ = __repr__

    def describe(self) -> dict:
        return {"host": self.host, "port": self.port, "user": self.user,
                "database": self.database, "auth_db": self.auth_db}

    @classmethod
    def from_env(cls, environ: dict | None = None) -> "MongoSettings":
        environ = os.environ if environ is None else environ
        _require(environ, ["MONGO_INITDB_ROOT_USERNAME", "MONGO_INITDB_ROOT_PASSWORD"])
        return cls(host=environ.get("BENCH_MONGO_HOST", "127.0.0.1"),
                   port=_port(environ, "BENCH_MONGO_PORT", 27018),
                   user=environ["MONGO_INITDB_ROOT_USERNAME"],
                   database=environ.get("BENCH_MONGO_DB", "benchmark"),
                   auth_db=environ.get("BENCH_MONGO_AUTH_DB", "admin"),
                   password=environ["MONGO_INITDB_ROOT_PASSWORD"])


def postgres_connect_kwargs(s: PostgresSettings) -> dict:
    return {"host": s.host, "port": s.port, "user": s.user, "password": s.password, "dbname": s.dbname,
            "connect_timeout": 5, "application_name": APP_NAME}


def mongo_client_kwargs(s: MongoSettings) -> dict:
    return {"host": s.host, "port": s.port, "username": s.user, "password": s.password,
            "authSource": s.auth_db, "directConnection": True, "serverSelectionTimeoutMS": 5000,
            "appname": APP_NAME}


def connect_postgres(s: PostgresSettings):
    """Open a psycopg 3 connection (autocommit off). Errors are re-raised without secrets."""
    import psycopg  # lazy: M1 and unit tests do not need the driver

    try:
        return psycopg.connect(**postgres_connect_kwargs(s))
    except psycopg.OperationalError as exc:
        raise ConnectionError(f"cannot connect to PostgreSQL at {s.host}:{s.port} as {s.user!r}: "
                              f"{_scrub(str(exc), s.password)}") from None


def connect_mongo(s: MongoSettings):
    """Open a PyMongo client and verify authentication with a ping."""
    from pymongo import MongoClient
    from pymongo.errors import PyMongoError

    client = MongoClient(**mongo_client_kwargs(s))
    try:
        client.admin.command("ping")
    except PyMongoError as exc:
        client.close()
        raise ConnectionError(f"cannot connect to MongoDB at {s.host}:{s.port} as {s.user!r} "
                              f"(authSource={s.auth_db}): {_scrub(str(exc), s.password)}") from None
    return client


def _scrub(message: str, secret: str) -> str:
    return message.replace(secret, "***") if secret else message
