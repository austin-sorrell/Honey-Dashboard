"""Fixed Windows actions exposed by the Hardware page."""
import ctypes
import os
import re
import secrets
import subprocess
import time
from collections import deque
from ctypes import wintypes
from threading import Lock
from typing import Literal

from fastapi import Depends, HTTPException, Request
from pydantic import BaseModel, Field, StrictBool


class RestartRequest(BaseModel):
    pin: str = Field(pattern=r"^[0-9]{4}$")
    confirmed: StrictBool


def restart_pc():
    shutdown = os.path.join(os.environ["SystemRoot"], "System32", "shutdown.exe")
    subprocess.run([shutdown, "/r", "/t", "0"], check=True, timeout=8,
                   capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW)


def register_restart_controls(app, authorized, demo):
    pin = os.getenv("DASHBOARD_RESTART_PIN", "")
    failures = deque()
    lock = Lock()
    last_restart = -float("inf")

    @app.post("/api/hardware/restart/{target}", dependencies=[Depends(authorized)])
    def restart(target: Literal["pc"], body: RestartRequest, request: Request):
        nonlocal last_restart
        if request.headers.get("sec-fetch-site") not in (None, "same-origin"):
            raise HTTPException(403, "Open the dashboard directly to use restart controls.")
        if not re.fullmatch(r"[0-9]{4}", pin):
            raise HTTPException(409, "Set a four-digit DASHBOARD_RESTART_PIN in backend/.env and restart the dashboard.")
        if not body.confirmed:
            raise HTTPException(400, "Confirm the restart first.")
        if demo or os.name != "nt":
            raise HTTPException(409, "Restart controls are available on the Windows dashboard host.")
        with lock:
            now = time.monotonic()
            while failures and now - failures[0] >= 300:
                failures.popleft()
            if len(failures) >= 5:
                raise HTTPException(429, "Too many incorrect PINs. Try again in five minutes.")
            if not secrets.compare_digest(body.pin.encode(), pin.encode()):
                failures.append(now)
                raise HTTPException(403, "Incorrect restart PIN.")
            if now - last_restart < 30:
                raise HTTPException(429, "A restart was recently requested. Wait 30 seconds.")
            try:
                restart_pc()
            except (OSError, subprocess.SubprocessError):
                raise HTTPException(503, "Windows could not accept the restart request.") from None
            last_restart = time.monotonic()
            return {"accepted": True}
