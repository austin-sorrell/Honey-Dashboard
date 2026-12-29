"""Fixed Revolution shortcuts dispatched once in the selected RDP desktop."""

import asyncio
import ctypes
import os
import time
import uuid
from ctypes import wintypes
from urllib.parse import urlsplit

from fastapi import HTTPException, Request
from storage import connect
from revo_link import EXE

ACTIONS = ("picker-open", "picker-close", "move-1", "move-2", "move-3", "pattern")
TTL = 7


def revolution_windows(user):
    import psutil

    matches = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def visit(hwnd, _):
        if not user.IsWindowVisible(wintypes.HWND(hwnd)) or user.IsIconic(
            wintypes.HWND(hwnd)
        ):
            return True
        pid = wintypes.DWORD()
        user.GetWindowThreadProcessId(wintypes.HWND(hwnd), ctypes.byref(pid))
        try:
            if (
                pid.value
                and EXE.fullmatch(psutil.Process(pid.value).name())
                and user.GetWindowTextLengthW(wintypes.HWND(hwnd))
            ):
                matches.append(hwnd)
        except psutil.Error:
            pass
        return True

    user.EnumWindows(visit, 0)
    return matches


def focus_revolution(user, current):
    """Only switch away from Dashboard, never from an unrelated window."""
    title = ctypes.create_unicode_buffer(512)
    user.GetWindowTextW(wintypes.HWND(current), title, 512)
    if "Dashboard" not in title.value:
        return None
    matches = revolution_windows(user)
    if len(matches) != 1 or user.GetForegroundWindow() != current:
        return None
    target = matches[0]
    if (
        user.SetForegroundWindow(wintypes.HWND(target))
        and user.GetForegroundWindow() == target
    ):
        return target
    return None


def send_shortcut(action):
    # Never accept arbitrary key codes or redirect focus to a different desktop.
    import psutil

    user = ctypes.windll.user32
    user.GetForegroundWindow.restype = wintypes.HWND
    user.GetWindowThreadProcessId.argtypes = [
        wintypes.HWND,
        ctypes.POINTER(wintypes.DWORD),
    ]
    hwnd = user.GetForegroundWindow()
    pid = wintypes.DWORD()
    if not hwnd or not user.GetWindowThreadProcessId(hwnd, ctypes.byref(pid)):
        return "Restore the selected desktop and focus Revolution or Roblox."
    process = psutil.Process(pid.value).name()
    if not (EXE.fullmatch(process) or process.lower() == "robloxplayerbeta.exe"):
        hwnd = focus_revolution(user, hwnd)
        if not hwnd:
            return "Bring Revolution or Roblox to the front on this desktop and retry from another device."
    digit = ord("1") + ACTIONS.index(action)
    if any(user.GetAsyncKeyState(k) & 0x8000 for k in (16, 17, 18, 91, 92, digit)):
        return "Release the keyboard modifiers and try again."

    class Keyboard(ctypes.Structure):
        _fields_ = [
            ("vk", wintypes.WORD),
            ("scan", wintypes.WORD),
            ("flags", wintypes.DWORD),
            ("time", wintypes.DWORD),
            ("extra", ctypes.c_size_t),
        ]

    class Event(ctypes.Union):
        _fields_ = [
            ("key", Keyboard),
            (
                "padding",
                ctypes.c_byte * (32 if ctypes.sizeof(ctypes.c_void_p) == 8 else 24),
            ),
        ]

    class Input(ctypes.Structure):
        _fields_ = [("type", wintypes.DWORD), ("event", Event)]

    chord = [17, 16, digit]
    events = (Input * 6)(
        *[
            Input(1, Event(key=Keyboard(k, 0, flag, 0, 0)))
            for flag, keys in [(0, chord), (2, chord[::-1])]
            for k in keys
        ]
    )
    if user.GetForegroundWindow() != hwnd:
        return "The foreground window changed. Try again."
    size = ctypes.sizeof(Input)
    count = user.SendInput(6, events, size)
    if count != 6:
        if count:
            user.SendInput(3, ctypes.byref(events, 3 * size), size)
        return (
            "Windows blocked the shortcut. Run both apps at the same privilege level."
        )
    return ""


def process_command(db, slot, present, send=send_shortcut):
    row = db.execute(
        "SELECT id,action FROM local_commands WHERE account=? AND state='pending' AND created>?",
        (slot, time.time() - TTL),
    ).fetchone()
    if not row:
        return
    ident, action = row
    with db:
        if not db.execute(
            """UPDATE local_commands SET state='working' WHERE id=? AND account=? AND state='pending'
           AND created>? AND EXISTS(SELECT 1 FROM accounts WHERE id=? AND active=1)""",
            (ident, slot, time.time() - TTL, slot),
        ).rowcount:
            return
    try:
        if action not in ACTIONS:
            error = "Unknown shortcut."
        elif not present:
            error = "Open Revolution on the selected desktop."
        else:
            error = send(action)
    except Exception:
        error = "Could not access this desktop. Restore Revolution and try again."
    with db:
        db.execute(
            "UPDATE local_commands SET state=?,error=? WHERE id=?",
            ("failed" if error else "sent", error, ident),
        )


def install_catalog(router, path):
    from dashboard_api import Slot

    @router.post("/commands/{slot}/{action}")
    async def dispatch(slot: Slot, action: str, request: Request):
        if os.getenv("DASHBOARD_DEMO") == "1":
            raise HTTPException(403, "Shortcuts are unavailable in demo mode.")
        if action not in ACTIONS:
            raise HTTPException(404, "Unknown shortcut")
        if request.headers.get("x-dashboard-command") != "1" or request.headers.get(
            "sec-fetch-site"
        ) not in (None, "same-origin"):
            raise HTTPException(403, "Open Commands directly in Dashboard.")
        if not os.getenv("DASHBOARD_PASSWORD"):
            origin = urlsplit(request.headers.get("origin", "")).hostname
            peer = (
                request.headers.get("x-forwarded-for", request.client.host)
                .split(",")[0]
                .strip()
            )
            if origin not in ("localhost", "127.0.0.1", "::1") or peer not in (
                "127.0.0.1",
                "::1",
                "::ffff:127.0.0.1",
            ):
                raise HTTPException(
                    403, "Set a Dashboard password on the host to use remote shortcuts."
                )
        db = await connect(path)
        try:
            await db.execute("BEGIN IMMEDIATE")
            now = time.time()
            if not await db.execute_fetchall(
                "SELECT 1 FROM workers w JOIN accounts a ON a.id=w.account WHERE a.active=1 AND a.id=? AND w.seen>=?",
                (slot, now - 30),
            ):
                raise HTTPException(409, "Run start.bat on the selected desktop first.")
            if await db.execute_fetchall(
                "SELECT 1 FROM local_commands WHERE account=? AND (created>? OR (state IN ('pending','working') AND created>?))",
                (slot, now - 1, now - TTL),
            ):
                raise HTTPException(
                    409, "Wait a moment before sending another shortcut."
                )
            ident = uuid.uuid4().hex
            await db.execute(
                "INSERT OR REPLACE INTO local_commands VALUES(?,?,?,?,'pending','')",
                (slot, ident, action, now),
            )
            await db.commit()
            for _ in range(32):
                await asyncio.sleep(0.25)
                row = await db.execute_fetchall(
                    "SELECT state,error FROM local_commands WHERE id=?", (ident,)
                )
                if not row:
                    break
                if row[0][0] == "failed":
                    raise HTTPException(409, row[0][1])
                if row[0][0] == "sent":
                    return {"state": "sent"}
            raise HTTPException(
                504,
                "No confirmation from this desktop. Check Revolution before retrying.",
            )
        finally:
            await db.close()
