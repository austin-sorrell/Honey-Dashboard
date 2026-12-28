"""Select a complete dashboard release; never extract over the user's installation."""

import hashlib
import json
import ntpath
import os
import re
import shutil
import tempfile
import urllib.request
import zipfile
from pathlib import Path, PureWindowsPath


def reserved_name(name):
    if hasattr(ntpath, "isreserved"):
        return ntpath.isreserved(name)
    return PureWindowsPath(name).is_reserved()


DEFAULT_REPO = "austin-sorrell/Honey-Dashboard"
LEGACY_REPO = "austin-sorrell/Natro-Macro-Dashboard"
REPO_ID = 1495390580
MAX_BYTES = 32 * 1024 * 1024


def version(value):
    if not re.fullmatch(r"\d+\.\d+\.\d+", value):
        raise ValueError("Expected a dashboard release version such as 1.4.0.")
    return tuple(map(int, value.split(".")))


def package_version(folder):
    pkg = json.loads((folder / "frontend/package.json").read_text(encoding="utf-8"))
    if pkg["name"] != "dashboard":
        raise ValueError("Expected a Dashboard package.")
    return version(pkg["version"])


def download(repo, destination, current):
    if not re.fullmatch(r"[\w-]+/[\w.-]+", repo):
        raise ValueError("Set DASHBOARD_RELEASE_REPO to owner/repository.")
    endpoint = f"repos/{repo}"
    official = repo.casefold() in (DEFAULT_REPO.casefold(), LEGACY_REPO.casefold())
    if official:
        endpoint = f"repositories/{REPO_ID}"
    with urllib.request.urlopen(
        f"https://api.github.com/{endpoint}/releases/latest", timeout=4
    ) as response:
        release = json.load(response)
    if version(release["tag_name"].removeprefix("v")) <= current:
        return False
    asset = next((a for a in release["assets"] if a["name"] == "Dashboard.zip"), None)
    if not asset or not re.fullmatch(r"sha256:[0-9a-f]{64}", asset.get("digest") or ""):
        raise ValueError(
            "Release needs a Dashboard.zip asset with a GitHub SHA-256 digest."
        )
    url = asset["browser_download_url"]
    # A repository rename changes the download path but not the repository ID.
    # Confirm the new name independently before accepting a different path.
    path = f"/releases/download/{release['tag_name']}/Dashboard.zip"
    expected = DEFAULT_REPO if official else repo
    if official and url != f"https://github.com/{expected}{path}":
        with urllib.request.urlopen(
            f"https://api.github.com/repositories/{REPO_ID}", timeout=4
        ) as response:
            metadata = json.load(response)
        expected = metadata.get("full_name", "")
        if (metadata.get("id") != REPO_ID
                or not re.fullmatch(r"[\w-]+/[\w.-]+", expected)
                or expected.split("/")[0].casefold() != DEFAULT_REPO.split("/")[0].casefold()):
            raise ValueError("Cannot confirm the Dashboard repository. Update cancelled.")
    if url != f"https://github.com/{expected}{path}":
        raise ValueError("Unexpected update asset URL. Check the repository or use Install update ZIP.")
    with urllib.request.urlopen(url, timeout=15) as res:
        content = res.read(MAX_BYTES + 1)
    if (
        len(content) > MAX_BYTES
        or "sha256:" + hashlib.sha256(content).hexdigest() != asset["digest"]
    ):
        raise ValueError("Dashboard update verification failed.")
    destination.write_bytes(content)
    with zipfile.ZipFile(destination) as archive:
        meta = archive.getinfo("Dashboard/frontend/package.json")
        if meta.file_size > 65536 or version(
            json.loads(archive.read(meta))["version"]
        ) != version(release["tag_name"].removeprefix("v")):
            raise ValueError("Release version mismatch.")
    return True


def stage(archive, releases, current):
    with zipfile.ZipFile(archive) as z:
        pkg = z.getinfo("Dashboard/frontend/package.json")
        if pkg.file_size > 65536:
            raise ValueError("Invalid package metadata.")
        meta = json.loads(z.read(pkg))
        tag = meta["version"]
        if meta["name"] != "dashboard":
            raise ValueError("Expected the dashboard ZIP.")
        if version(tag) <= current:
            return None
        if sum(i.file_size for i in z.infolist()) > MAX_BYTES:
            raise ValueError("Dashboard update is too large.")
        releases.mkdir(parents=True, exist_ok=True)
        target = releases / tag
        if target.exists():
            if package_version(target) != version(tag):
                raise ValueError("Incomplete staged release.")
            return target
        with tempfile.TemporaryDirectory(dir=releases) as tmp:
            folder = Path(tmp) / "app"
            folder.mkdir()
            for info in z.infolist():
                parts = info.filename.rstrip("/").split("/")
                if parts[0] != "Dashboard" or any(
                    not re.fullmatch(r"[a-zA-Z0-9_.-]+", p)
                    or p.endswith(".")
                    or reserved_name(p)
                    for p in parts
                ):
                    raise ValueError("Unexpected path inside the dashboard update.")
                if info.is_dir():
                    continue
                file = folder.joinpath(*parts[1:])
                file.parent.mkdir(parents=True, exist_ok=True)
                with file.open("xb") as out, z.open(info) as src:
                    shutil.copyfileobj(src, out)
            for required in (
                "start.bat",
                "backend/services.py",
                "backend/wizard.pyw",
                "backend/tray.py",
                "backend/launcher_ui.py",
                "backend/bootstrap.pyw",
                "backend/requirements.txt",
                "backend/main.py",
                "backend/live_capture.py",
                "backend/start_session.py",
                "backend/session_paths.py",
                "frontend/package-lock.json",
            ):
                if not (folder / required).is_file():
                    raise ValueError("Incomplete dashboard update.")
            folder.rename(target)
        return target


def candidate(root, active, cancelled=None):
    updates = root / "updates"
    archive = updates / "Dashboard.zip"
    current = package_version(active)
    releases = root / ".session" / "releases"
    if cancelled is not None and cancelled.is_set():
        return None
    if archive.is_file():
        local = stage(archive, releases, current)
        if local:
            return local
    repo = os.getenv("DASHBOARD_RELEASE_REPO", DEFAULT_REPO)
    if repo:
        with tempfile.TemporaryDirectory() as tmp:
            remote = Path(tmp) / "release.zip"
            if download(repo, remote, current):
                if cancelled is not None and cancelled.is_set():
                    return None
                return stage(remote, releases, current)
    return None
