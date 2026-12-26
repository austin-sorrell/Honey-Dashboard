"""Per-desktop Revolution launcher and conservative log discovery. Standard library only."""

import csv
import ctypes
import os
import re
import subprocess
import time
from pathlib import Path

EXE = re.compile(r"Revolution[ _-]?Macro(?:\s*\(\d+\))?\.exe", re.I)
MARKER = re.compile(
    rb"^\[?\d\d:\d\d:\d\d\]\s+(?:\[\w+\] )?(?:INFO|DEBUG|SUCCESS|WARNING|ERROR):\s*(?:Starting Macro|Detected Honey:|computeSessionTotal:|Gathering:|Converting Balloon|Converting Backpack|Returning To Hives|Travelling To:|Gathering Finished|Macro (?:Paused|Resumed|Stopped)|Planter growth:|Finished Converting)",
    re.M,
)


def roots(exe, env):
    for key in ("APPDATA", "LOCALAPPDATA", "USERPROFILE", "TEMP"):
        if env.get(key):
            for name in ("RevolutionMacro", "Revolution Macro"):
                yield Path(env[key]) / name
    if env.get("USERPROFILE"):
        for name in ("Documents", "Desktop", "Downloads"):
            yield Path(env["USERPROFILE"]) / name / "RevolutionMacro"
    if exe:
        yield Path(exe).parent


def has_signature(path):
    with path.open("rb") as f:
        start = f.read(12288)
        if MARKER.search(start.lstrip(b"\xef\xbb\xbf")):
            return True
        f.seek(max(0, path.stat().st_size - 65536))
        return bool(MARKER.search(f.read(65536)))


def discover(exe="", env=None, now=None):
    """Look only under known Revolution locations. Do not guess between desktops."""
    now = time.time() if now is None else now
    found = {}
    for root in set(roots(exe, os.environ if env is None else env)):
        try:
            if not root.is_dir():
                continue
            # A desktop may have nested profile, date and account folders.
            # Never search a whole Downloads or Desktop tree for an EXE in its root.
            depth_limit = (
                5
                if root.name.casefold() in ("revolutionmacro", "revolution macro")
                else 1
            )
            for index, (directory, subdirs, _) in enumerate(os.walk(root)):
                if index >= 512:
                    break
                folder = Path(directory)
                if len(folder.relative_to(root).parts) >= depth_limit:
                    subdirs.clear()
                else:
                    subdirs[:] = [
                        child
                        for child in subdirs
                        if (depth_limit > 1 or child.casefold() in ("log", "logs"))
                        and not getattr(folder / child, "is_junction", lambda: False)()
                    ]
                try:
                    logs = sorted(
                        (
                            (p.stat().st_mtime, p)
                            for p in folder.glob("*.log")
                            if p.is_file() and not p.is_symlink()
                        ),
                        reverse=True,
                    )
                    if (
                        logs
                        and -10 <= now - logs[0][0] <= 90
                        and has_signature(logs[0][1])
                    ):
                        found[folder.resolve()] = logs[0][1].name
                except OSError:
                    continue
        except OSError:
            continue
    return found


def session_has_revolution():
    sid = ctypes.c_ulong()
    if not ctypes.windll.kernel32.ProcessIdToSessionId(os.getpid(), ctypes.byref(sid)):
        raise OSError("Cannot identify the current desktop.")
    tool = Path(os.environ["SystemRoot"]) / "System32" / "tasklist.exe"
    result = subprocess.run(
        [str(tool), "/FO", "CSV", "/NH", "/FI", f"SESSION eq {sid.value}"],
        capture_output=True,
        creationflags=subprocess.CREATE_NO_WINDOW,
        timeout=8,
        check=True,
    )
    names = [
        row[0]
        for row in csv.reader(result.stdout.decode("mbcs", "replace").splitlines())
        if len(row) >= 5
    ]
    if not names:
        raise OSError("Cannot check running applications. Open Revolution manually.")
    return any(EXE.fullmatch(n) for n in names)


def open_revolution(exe):
    path = Path(exe)
    if not path.is_absolute() or not path.is_file() or not EXE.fullmatch(path.name):
        raise OSError("Choose your current RevolutionMacro.exe file.")
    if session_has_revolution():
        return False
    # Intentionally independent of the dashboard service process list.
    os.startfile(str(path), cwd=str(path.parent))
    return True


def connection(db, slot, now, since):
    row = db.execute(
        """SELECT status,m.ts,json_extract(m.value,'$[1]'),json_extract(r.state,'$.balance_at')
            FROM rev_sources r LEFT JOIN metrics m ON m.account=r.account AND m.name='clock'
            WHERE r.account=?""",
        (slot,),
    ).fetchone()
    if not row:
        return "Waiting", "Waiting for the first Revolution log entry."
    status, stamp, running, honey = row
    if status.startswith(
        ("Multiple active", "Cannot read", "Log reader error", "Waiting for a .log")
    ):
        return "Check source", status
    if not stamp:
        return "Waiting", "No recognized session yet. Start gathering in Revolution."
    age = max(0, now - stamp)
    if not running:
        return "Inactive", status
    if age > 90:
        return "Stale", f"No recent data. Last activity {age // 60}m ago."
    if stamp <= since:
        return "Waiting", "Log found. Waiting for new activity on this desktop."
    return "Connected", f"{status[:72]} · Last activity {age}s ago" + (
        " · Honey received" if honey and honey >= since and now - honey <= 90 else ""
    )
