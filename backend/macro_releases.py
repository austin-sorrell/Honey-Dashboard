"""Public release data for Revolution Macro's stable builds."""

import re
import hashlib
import os
from functools import lru_cache
from pathlib import Path

REPO = "https://github.com/nosyliam/revolution-macro/releases/"


def stable_releases(releases):
    public = sorted(
        (
            r
            for r in releases
            if not r.get("draft")
            and not r.get("prerelease")
            and r.get("published_at")
            and not re.search(
                r"\bpro\b", (r.get("name") or "") + " " + r["tag_name"], re.I
            )
        ),
        key=lambda r: r["published_at"],
        reverse=True,
    )
    items = [
        {key: r.get(key) for key in ("tag_name", "name", "html_url", "published_at")}
        for r in public
    ]
    if not public:
        return items
    for item, release in zip(items, public):
        for asset in release.get("assets", []):
            digest = asset.get("digest") or ""
            if (asset["name"].lower() == "revolutionmacro.exe"
                    and asset["browser_download_url"] == REPO + "download/" + item["tag_name"] + "/" + asset["name"]
                    and re.fullmatch("sha256:[a-fA-F0-9]{64}", digest)):
                item.update(windowsSize=asset["size"], windowsDigest=digest[7:].lower())
    current = public[0]
    assets = {}
    for asset in current.get("assets", []):
        name = asset["name"]
        match = re.fullmatch(r"RevolutionMacro\.(exe|dmg|flatpak)", name, re.I)
        url = asset["browser_download_url"]
        if not match or url != REPO + "download/" + current["tag_name"] + "/" + name:
            continue
        entry = {"name": name, "url": url, "size": asset["size"]}
        digest = asset.get("digest") or ""
        if re.fullmatch("sha256:[a-fA-F0-9]{64}", digest):
            entry["checksum"] = digest[7:]
        assets[match[1].lower()] = entry
    notes = []
    for line in (current.get("body") or "").splitlines():
        line = line.strip()
        if (
            not line
            or line.startswith("#")
            or re.search(r"\b(?:pro|pre-?release)\b", line, re.I)
        ):
            continue
        line = re.sub(r"^[-*+]\s+", "", line).replace("**", "").replace("`", "")
        notes.append(re.sub(r"\[([^]]+)\]\([^)]+\)", r"\1", line))
    items[0].update(downloads=assets, notes=notes)
    return items


def local_executable():
    """Use the running copy in this Windows session, then the wizard selection."""
    if os.name != "nt":
        return None
    import ctypes
    import psutil
    from revo_link import EXE

    def session(pid):
        sid = ctypes.c_ulong()
        if ctypes.windll.kernel32.ProcessIdToSessionId(pid, ctypes.byref(sid)):
            return sid.value

    own = session(os.getpid())
    if own is None:
        return None
    paths = set()
    for proc in psutil.process_iter(["name"]):
        if EXE.fullmatch(proc.info["name"] or "") and session(proc.pid) == own:
            try:
                path = proc.exe()
            except psutil.Error:
                return None
            if not path:
                return None
            paths.add(Path(path))
    if paths:
        return next(iter(paths)) if len(paths) == 1 else None
    return configured_executable()


def configured_executable():
    from revo_link import EXE
    from session_paths import INSTALL

    if os.name != "nt":
        return None
    key = hashlib.sha256(str(INSTALL).casefold().encode()).hexdigest()[:16]
    config = Path(os.environ["LOCALAPPDATA"]) / "Dashboard" / key / "revolution-exe.txt"
    selection = config.with_name("revolution-selected.txt")
    if selection.is_file():
        config = selection
    if config.is_file():
        path = Path(config.read_text(encoding="utf-8").strip())
        if path.is_absolute() and EXE.fullmatch(path.name):
            return path


@lru_cache(maxsize=4)
def executable_digest(path, size, modified, inode):
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for block in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def installed_status(items):
    unknown = {"installed": None, "outdated": False}
    try:
        path = local_executable()
        if not path or not path.is_file() or path.is_symlink():
            return unknown
        info = path.stat()
        candidates = [
            (index, item) for index, item in enumerate(items)
            if item.get("windowsSize") == info.st_size and item.get("windowsDigest")
        ]
        if not candidates:
            return unknown
        digest = executable_digest(path, info.st_size, info.st_mtime_ns, info.st_ino)
        for index, item in candidates:
            if digest == item["windowsDigest"]:
                return {"installed": item["tag_name"],
                        "outdated": index > 0 and "exe" in items[0].get("downloads", {})}
    except (OSError, UnicodeError, KeyError, ValueError):
        pass
    return unknown
