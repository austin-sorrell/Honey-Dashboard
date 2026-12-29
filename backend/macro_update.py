"""Update only the wizard-selected, verified Windows Revolution executable."""

import asyncio
import hashlib
import os
import re
import shutil
import tempfile
import time
from pathlib import Path
from urllib.parse import urlsplit

import httpx
from fastapi import HTTPException, Request
from starlette.concurrency import run_in_threadpool

from macro_releases import (
    REPO,
    configured_executable,
    installed_status,
    local_executable,
)


def local(request):
    peers = request.headers.get("x-forwarded-for", request.client.host).split(",")
    peers.append(request.client.host)
    return (
        os.getenv("DASHBOARD_DEMO") != "1"
        and all(p.strip() in ("127.0.0.1", "::1", "::ffff:127.0.0.1") for p in peers)
        and request.headers.get("sec-fetch-site") in (None, "same-origin")
        and urlsplit(
            request.headers.get("origin") or request.headers.get("referer", "")
        ).hostname
        in ("localhost", "127.0.0.1", "::1")
    )


def target(items):
    try:
        path = configured_executable()
        if (
            not items
            or not path
            or path.is_symlink()
            or not path.is_file()
            or path.stat().st_nlink != 1
            or path != local_executable()
        ):
            return None
        asset = items[0].get("downloads", {}).get("exe")
        if (
            asset
            and re.fullmatch(r"[\w.-]+", items[0]["tag_name"])
            and asset["url"]
            == REPO + "download/" + items[0]["tag_name"] + "/RevolutionMacro.exe"
            and re.fullmatch("[a-fA-F0-9]{64}", asset.get("checksum", ""))
            and 0 < asset["size"] <= 512 * 1024**2
            and installed_status(items)["outdated"]
        ):
            return path
    except (OSError, UnicodeError, ValueError, KeyError):
        return None


def download(client, asset, dest, state):
    digest = hashlib.sha256()
    count = 0
    with client.stream("GET", asset["url"], follow_redirects=True) as response:
        response.raise_for_status()
        if response.url.scheme != "https" or response.url.host not in (
            "github.com",
            "release-assets.githubusercontent.com",
            "objects.githubusercontent.com",
        ):
            raise ValueError
        with dest.open("xb") as out:
            for block in response.iter_bytes(256 * 1024):
                count += len(block)
                if count > asset["size"]:
                    raise ValueError
                digest.update(block)
                out.write(block)
                state["percent"] = count * 100 // asset["size"]
            out.flush()
            os.fsync(out.fileno())
    if count != asset["size"] or digest.hexdigest() != asset["checksum"].lower():
        raise ValueError


def fingerprint(path):
    info = path.lstat()
    return info.st_ino, info.st_size, info.st_mtime_ns, info.st_nlink


def install(path, items, state):
    identity = fingerprint(path)
    with tempfile.TemporaryDirectory(dir=path.parent, prefix=".revo-update-") as folder:
        staged = Path(folder) / "download.tmp"
        with httpx.Client(timeout=30) as client:
            download(client, items[0]["downloads"]["exe"], staged, state)
        if os.name == "nt":
            # Keep Windows Internet-zone checks for a downloaded executable.
            Path(str(staged) + ":Zone.Identifier").write_text(
                "[ZoneTransfer]\nZoneId=3\n", encoding="ascii"
            )
        staged_identity = fingerprint(staged)
        if target(items) != path or fingerprint(path) != identity:
            raise ValueError
        backup = Path(folder) / "previous.tmp"
        shutil.copyfile(path, backup)
        backup.replace(path.with_name(path.name + ".dashboard.bak"))
        deadline = time.monotonic() + 600
        while True:
            if (
                configured_executable() != path
                or fingerprint(path) != identity
                or fingerprint(staged) != staged_identity
            ):
                raise ValueError
            if in_use(path):
                if time.monotonic() >= deadline:
                    raise PermissionError
                state["phase"] = "waiting"
                time.sleep(2)
                continue
            try:
                staged.replace(path)
                return
            except PermissionError:
                # Windows locks a running image. Never terminate a macro or RDP session.
                if time.monotonic() >= deadline or not in_use(path):
                    raise
                state["phase"] = "waiting"
                time.sleep(2)


def in_use(path):
    import psutil

    return any(
        p.info["exe"] and Path(p.info["exe"]) == path
        for p in psutil.process_iter(["exe"])
    )


def register_updates(router, releases):
    state = {"phase": "idle"}
    job = None

    async def run(path, items):
        try:
            await run_in_threadpool(install, path, items, state)
        except httpx.HTTPError:
            state.update(
                phase="error",
                message="Download failed. Check your connection and retry.",
            )
        except ValueError:
            state.update(
                phase="error",
                message="Verification failed or the selected EXE changed. Refresh before retrying.",
            )
        except Exception:
            state.update(
                phase="error",
                message="Close Revolution and check folder permissions and disk space, then retry.",
            )
        else:
            state["phase"] = "done"

    @router.get("/releases/update")
    async def status(request: Request):
        return dict(state) if local(request) else {"phase": "idle"}

    @router.post("/releases/update")
    async def start(request: Request, version: str):
        nonlocal job
        if not local(request) or request.headers.get("x-dashboard-command") != "1":
            raise HTTPException(403, "Update from localhost on the Dashboard host.")
        feed = await releases(request, True)
        items = feed["items"]
        if feed["cached"] or not items or items[0]["tag_name"] != version:
            raise HTTPException(409, "Refresh releases before updating.")
        path = await run_in_threadpool(target, items)
        if not path or (job and not job.done()):
            raise HTTPException(
                409, "Update already running or EXE changed. Refresh releases."
            )
        state.clear()
        state.update(phase="downloading", percent=0, version=version, name=path.name)
        job = asyncio.create_task(run(path, items))
        return dict(state)
