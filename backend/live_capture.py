"""Run in the Windows session that hosts the selected Roblox account."""

import argparse
import ctypes
import io
import os
from pathlib import Path
from ctypes import wintypes
import sqlite3
import time

from session_paths import DATA
import hashlib
from PIL import ImageGrab


def game_window():
    user = ctypes.windll.user32
    # Match the actual player process in this desktop session. Window titles and
    # class names can change between Roblox releases.
    kernel = ctypes.windll.kernel32
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel.QueryFullProcessImageNameW.argtypes = [
        wintypes.HANDLE,
        wintypes.DWORD,
        wintypes.LPWSTR,
        ctypes.POINTER(wintypes.DWORD),
    ]
    windows = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def visit(hwnd, _):
        if not user.IsWindowVisible(hwnd) or not user.GetWindowTextLengthW(hwnd):
            return True
        pid = wintypes.DWORD()
        user.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        handle = kernel.OpenProcess(0x1000, False, pid.value)
        if handle:
            try:
                path = ctypes.create_unicode_buffer(1024)
                length = wintypes.DWORD(len(path))
                if kernel.QueryFullProcessImageNameW(
                    handle, 0, path, ctypes.byref(length)
                ):
                    if Path(path.value).name.casefold() == "robloxplayerbeta.exe":
                        windows.append(hwnd)
                        return True
            finally:
                kernel.CloseHandle(handle)
        return True

    user.EnumWindows(visit, 0)
    if len(windows) > 1:
        raise ValueError("More than one Roblox window in this desktop.")
    hwnd = windows[0] if windows else None
    if not hwnd or user.IsIconic(hwnd):
        raise ValueError("Open the Roblox game window in this account’s session.")
    image = ImageGrab.grab(window=hwnd).convert("RGB")
    return image


def capture():
    image = game_window()
    image.thumbnail((1280, 720))
    if max(high for _, high in image.getextrema()) == 0:
        raise ValueError("Roblox returned a blank frame. Restore the game window.")
    output = io.BytesIO()
    image.save(output, format="JPEG", quality=78)
    return output.getvalue()


def record_meter(db, slot, now, frame):
    from hud import pollen_meter

    if db.execute(
        """SELECT 1 FROM live_samples WHERE account=? AND key='pollen'
           AND ts>=? AND phase!='Meter estimate' LIMIT 1""", (slot, now - 90)
    ).fetchone():
        return
    value = pollen_meter(frame)
    if value is not None:
        db.execute(
            "INSERT OR IGNORE INTO live_samples VALUES(?,?,'pollen',?,'Meter estimate')",
            (slot, now, value),
        )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("slot", choices=["Main", "Alt1", "Alt2", "Alt3", "Alt4"])
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    slot = args.slot
    path = DATA / "telemetry.sqlite3"
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateMutexW.argtypes = [wintypes.LPVOID, wintypes.BOOL, wintypes.LPCWSTR]
    kernel.CreateMutexW.restype = wintypes.HANDLE
    key = hashlib.sha256(str(path.resolve()).casefold().encode()).hexdigest()[:16]
    mutex = kernel.CreateMutexW(None, False, f"Local\\DashboardCapture-{key}")
    if not mutex:
        raise ctypes.WinError(ctypes.get_last_error())
    if ctypes.get_last_error() == 183:
        print("desktop busy", flush=True)
        return
    if not path.is_file():
        raise SystemExit("Start the dashboard first.")
    # A slot belongs to one interactive session, even when multiple users share the installation.
    import msvcrt

    slot_lock = (DATA / f".capture-{slot}.lock").open("a+b")
    slot_lock.seek(0)
    try:
        msvcrt.locking(slot_lock.fileno(), msvcrt.LK_NBLCK, 1)
    except OSError:
        print("slot in use", flush=True)
        return
    db = sqlite3.connect(path, timeout=15)
    from revolution import Reader
    from command_catalog import process_command

    folder_key = hashlib.sha256(
        str(args.folder.resolve()).casefold().encode()
    ).hexdigest()
    folder_lock = (DATA / f".source-{folder_key}.lock").open("a+b")
    folder_lock.seek(0)
    try:
        msvcrt.locking(folder_lock.fileno(), msvcrt.LK_NBLCK, 1)
    except OSError:
        print("folder busy", flush=True)
        return
    from revo_link import connection, session_has_revolution
    import subprocess
    check_process = 0
    present = False
    import json

    since = int(time.time())
    next_status = 0
    reader = Reader(db, slot, args.folder)
    if os.getenv("DASHBOARD_DEMO") != "1":
        from planter_view import start_watcher
        start_watcher(path, slot)
    last_frame = 0
    heartbeat = 0
    while True:
        now = int(time.time())
        if now - heartbeat >= 15:
            with db:
                db.execute("INSERT OR REPLACE INTO workers VALUES (?,?)", (slot, now))
            if heartbeat == 0:
                print("ready", flush=True)
            heartbeat = now
        try:
            if now >= check_process:
                check_process = now + 5
                try:
                    present = session_has_revolution()
                except (OSError, subprocess.SubprocessError):
                    present = False
            if present:
                reader.poll(now)
            else:
                reader.offline()
        except Exception as exc:
            import sys

            print("Log reader:", type(exc).__name__, file=sys.stderr, flush=True)
            db.rollback()
            with db:
                db.execute(
                    "UPDATE rev_sources SET status='Log reader error · check launcher log' WHERE account=?",
                    (slot,),
                )
            time.sleep(3)
        process_command(db, slot, present)
        if now >= next_status:
            next_status = now + 2
            try:
                print(json.dumps(connection(db, slot, now, since)), flush=True)
            except (BrokenPipeError, OSError):
                return
        if now - last_frame >= 5:
            last_frame = now
            demand = db.execute(
                """SELECT 1 FROM hud_demand d JOIN metrics m ON d.account=m.account
                WHERE d.account=? AND d.seen>=? AND m.name='clock' AND m.ts>=? AND json_extract(m.value,'$[1]')=1""",
                (slot, now - 8, now - 90),
            ).fetchone()
            if demand and present:
                try:
                    from hud import find_bars

                    frame = find_bars(game_window())
                    if frame:
                        with db:
                            db.execute(
                                "INSERT OR REPLACE INTO honey_frames VALUES(?,?,?,?,'image/png')",
                                (slot, now, now, frame),
                            )
                            record_meter(db, slot, now, frame)
                except (OSError, ValueError, sqlite3.Error, RuntimeError, TypeError):
                    pass
        task = db.execute(
            "SELECT id FROM captures WHERE account=? AND state='pending' AND requested>? ORDER BY id LIMIT 1",
            (slot, now - 45),
        ).fetchone()
        if task:
            with db:
                claimed = db.execute(
                    "UPDATE captures SET state='working' WHERE id=? AND state='pending'",
                    task,
                )
                if not claimed.rowcount:
                    task = None
        if task:
            try:
                image = capture()
                result = ("ready", image, None)
            except Exception as exc:
                result = ("failed", None, str(exc)[:200])
            with db:
                db.execute(
                    "UPDATE captures SET state=?,jpeg=?,error=? WHERE id=?",
                    (*result, *task),
                )
        time.sleep(1)


if __name__ == "__main__":
    main()
