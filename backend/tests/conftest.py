"""Throwaway PostgreSQL for the student-journey tests, migrated with the real Alembic chain.

Uses TEST_DATABASE_URL when set (it must point at an empty, disposable database). Otherwise it
starts a temporary local cluster from any installed PostgreSQL and deletes it afterwards. It
never reads DATABASE_URL, so the application's own database cannot be touched.
"""

from __future__ import annotations

import os
import shutil
import smtplib
import socket
import subprocess
import sys
import tempfile
from collections.abc import Iterator
from pathlib import Path

import pytest

from app.core.config import Settings, get_settings

# Tests must never pick up the developer's real credentials. Runs before the app is imported.
Settings.model_config["env_file"] = None
for _name in Settings.model_fields:
    if _name.startswith(("smtp_", "email_", "llm_")):
        os.environ.pop(_name.upper(), None)
get_settings.cache_clear()

BACKEND_DIR = Path(__file__).resolve().parents[1]


def _postgres_bin() -> Path | None:
    if found := shutil.which("initdb"):
        return Path(found).parent
    candidates = [
        *Path("C:/Program Files/PostgreSQL").glob("*/bin/initdb.exe"),
        *Path("/usr/lib/postgresql").glob("*/bin/initdb"),
    ]
    return max(candidates, key=lambda p: int(p.parts[-3])).parent if candidates else None


def run_alembic(database_url: str, *args: str) -> None:
    subprocess.run(
        [sys.executable, "-m", "alembic", *args],
        cwd=BACKEND_DIR,
        env={**os.environ, "DATABASE_URL": database_url, "DB_SSL_MODE": "disable"},
        check=True,
        capture_output=True,
        timeout=120,
    )


@pytest.fixture(autouse=True)
def no_real_mail_server(monkeypatch: pytest.MonkeyPatch) -> None:
    """A test that wants to check sending must install its own fake server."""

    def refuse(*_: object, **__: object) -> None:
        raise AssertionError("A test tried to contact a real mail server.")

    monkeypatch.setattr(smtplib, "SMTP", refuse)
    monkeypatch.setattr(smtplib, "SMTP_SSL", refuse)


@pytest.fixture(scope="session")
def postgres_url() -> Iterator[str]:
    if configured := os.environ.get("TEST_DATABASE_URL"):
        run_alembic(configured, "upgrade", "head")
        yield configured
        return

    bin_dir = _postgres_bin()
    if bin_dir is None:
        pytest.skip("Install PostgreSQL or set TEST_DATABASE_URL to run the journey tests.")

    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    root = Path(tempfile.mkdtemp(prefix="loopback-pg-"))
    data = root / "data"
    quiet = {"check": True, "stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
    subprocess.run(
        [bin_dir / "initdb", "-D", data, "-U", "postgres", "-A", "trust", "-E", "UTF8", "-N"],
        **quiet,
    )
    options = f"-p {port} -c listen_addresses=127.0.0.1 -c fsync=off"
    if os.name != "nt":
        options += f" -k {root}"
    control = [bin_dir / "pg_ctl", "-D", data, "-w"]
    subprocess.run([*control, "-l", root / "log", "-o", options, "start"], **quiet)
    try:
        url = f"postgresql://postgres@127.0.0.1:{port}/postgres"
        run_alembic(url, "upgrade", "head")
        yield url
    finally:
        subprocess.run([*control, "-m", "immediate", "stop"], **quiet)
        shutil.rmtree(root, ignore_errors=True)
