"""Windows service setup and restart supervisor. No third-party imports at setup."""

import hashlib
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import time


def fingerprint(web):
    digest = hashlib.sha256()
    for path in sorted(web.iterdir()):
        if (
            path.name in ("node_modules", ".next", "next-env.d.ts")
            or path.suffix == ".tsbuildinfo"
        ):
            continue
        for item in sorted(path.rglob("*")) if path.is_dir() else [path]:
            if item.is_file():
                digest.update(item.relative_to(web).as_posix().encode())
                digest.update(item.read_bytes())
    return digest.hexdigest()


def prepare(app, env, log, status):
    backend, web = app / "backend", app / "frontend"
    venv = backend / ".venv"
    python = venv / "Scripts/python.exe"
    requirements = backend / "requirements.txt"
    installed = venv / "installed-requirements.txt"

    def run(cwd, *args):
        subprocess.run(
            args,
            cwd=cwd,
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=log,
            stderr=subprocess.STDOUT,
            check=True,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )

    if not shutil.which("npm.cmd"):
        raise RuntimeError("Install Node.js LTS with npm, then reopen Dashboard.")
    if not python.exists():
        status("Preparing Python…")
        run(backend, "py.exe", "-3", "-m", "venv", ".venv")
    if not installed.exists() or installed.read_bytes() != requirements.read_bytes():
        status("Installing Dashboard dependencies…")
        run(backend, python, "-m", "pip", "install", "-r", "requirements.txt")
        shutil.copyfile(requirements, installed)
    settings = Path(env["DASHBOARD_INSTALL_ROOT"]) / "backend/.env"
    if not settings.exists():
        shutil.copyfile(backend / ".env.example", settings)

    status("Checking website files…")
    marker = web / ".next/dashboard-build.txt"
    build = fingerprint(web)
    if (
        not marker.exists()
        or marker.read_text() != build
        or not (web / ".next/BUILD_ID").exists()
        or not (web / "node_modules/next/dist/bin/next").exists()
    ):
        status("Installing website dependencies…")
        run(web, env["COMSPEC"], "/d", "/c", "npm.cmd ci --include=dev")
        status("Building the dashboard…")
        run(web, env["COMSPEC"], "/d", "/c", "npm.cmd run build")
        marker.write_text(build)


def supervise(role):
    if role == "collector":
        port = 8000
        command = [
            sys.executable,
            "-m",
            "uvicorn",
            "main:app",
            "--host",
            "127.0.0.1",
            "--port",
            "8000",
        ]
        folder = "backend"
    elif role == "dashboard":
        port = 3000
        command = [
            "node",
            "node_modules/next/dist/bin/next",
            "start",
            "-H",
            os.getenv("DASHBOARD_LISTEN", "127.0.0.1"),
            "-p",
            "3000",
        ]
        folder = "frontend"
    else:
        raise ValueError(role)
    while True:
        subprocess.run(command, cwd=folder, creationflags=subprocess.CREATE_NO_WINDOW)
        print(
            f"Service on port {port} exited. Checking for restart in 10 seconds.",
            flush=True,
        )
        time.sleep(10)
        with socket.socket() as sock:
            if sock.connect_ex(("127.0.0.1", port)) == 0:
                return


if __name__ == "__main__":
    supervise(sys.argv[1])
