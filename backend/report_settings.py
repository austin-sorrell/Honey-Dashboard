"""Per-slot Windows user secrets. No token leaves the host except to discord.com."""

import ctypes
import json
import os
import re
import tempfile
from ctypes import wintypes
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlsplit

import httpx
from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse

ID = r"[0-9]{15,22}"


class Blob(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("data", ctypes.c_void_p)]


def protect(data, encrypt):
    buf = ctypes.create_string_buffer(data)
    source = Blob(len(data), ctypes.addressof(buf))
    result = Blob()
    crypto = ctypes.windll.crypt32
    fn = crypto.CryptProtectData if encrypt else crypto.CryptUnprotectData
    if not fn(ctypes.byref(source), None, None, None, None, 1, ctypes.byref(result)):
        raise OSError("Windows data protection failed")
    try:
        return ctypes.string_at(result.data, result.size)
    finally:
        ctypes.memset(result.data, 0, result.size)
        ctypes.windll.kernel32.LocalFree(ctypes.c_void_p(result.data))


def location(slot):
    if os.name != "nt" or not os.getenv("LOCALAPPDATA"):
        raise OSError("Windows host required")
    return (
        Path(os.environ["LOCALAPPDATA"])
        / "Dashboard"
        / (slot.lower() + "-reports.dpapi")
    )


@lru_cache(maxsize=5)
def load(slot):
    try:
        raw = location(slot).read_bytes()
    except FileNotFoundError:
        return {}
    except OSError:
        return {}
    try:
        data = json.loads(protect(raw, False))
        if (
            isinstance(data, dict)
            and isinstance(data.get("token"), str)
            and data["token"]
            and all(
                re.fullmatch(ID, str(data.get(k, "")))
                for k in ("channel", "guild", "bot")
            )
        ):
            return data
    except (OSError, ValueError):
        pass
    return {"disabled": True}


def store(slot, data):
    file = location(slot)
    file.parent.mkdir(parents=True, exist_ok=True)
    raw = protect(json.dumps(data).encode(), True)
    with tempfile.NamedTemporaryFile(dir=file.parent, delete=False) as tmp:
        tmp.write(raw)
    try:
        os.replace(tmp.name, file)
    finally:
        Path(tmp.name).unlink(missing_ok=True)
    load.cache_clear()


def clear(slot):
    if load(slot):
        location(slot).unlink(missing_ok=True)
        load.cache_clear()


async def verify(client, token, channel):
    async def get(path):
        response = await client.get(
            "https://discord.com/api/v10/" + path,
            headers={"Authorization": "Bot " + token},
            timeout=8,
            follow_redirects=False,
        )
        if response.status_code != 200:
            raise HTTPException(
                400,
                {
                    401: "Discord rejected this bot token.",
                    429: "Discord is rate limited. Try again later.",
                }.get(
                    response.status_code,
                    "Check the channel ID, View Channel and Read Message History permissions.",
                ),
            )
        return response.json()

    try:
        me = await get("users/@me")
        room = await get("channels/" + channel)
        if (
            not me.get("bot")
            or room.get("id") != channel
            or not all(
                re.fullmatch(ID, x or "") for x in (me.get("id"), room.get("guild_id"))
            )
        ):
            raise HTTPException(400, "Choose a server channel accessible to this bot.")
        await get("channels/" + channel + "/messages?limit=1")
        return me["id"], room["guild_id"]
    except (httpx.HTTPError, ValueError, TypeError, AttributeError):
        raise HTTPException(502, "Discord could not be reached. Try again.") from None


def install(router, db_path):
    from dashboard_api import Slot
    import revo_reports as rr
    from storage import connect

    @router.api_route("/accounts/{slot}/reports", methods=["GET", "PUT", "DELETE"])
    async def settings(request: Request, slot: Slot):
        if request.headers.get("x-dashboard-settings") != "1" or request.headers.get(
            "sec-fetch-site"
        ) not in (None, "same-origin"):
            raise HTTPException(403, "Open Dashboard directly on the host.")
        peer = (
            request.headers.get("x-forwarded-for", request.client.host)
            .split(",")[0]
            .strip()
        )
        origin = urlsplit(
            request.headers.get("origin") or request.headers.get("referer", "")
        )
        local = peer in (
            "127.0.0.1",
            "::1",
            "::ffff:127.0.0.1",
        ) and origin.hostname in ("127.0.0.1", "localhost", "::1")
        if not local and not (
            origin.scheme == "https" and os.getenv("DASHBOARD_PASSWORD")
        ):
            raise HTTPException(
                403, "Open localhost on the host or use password-protected HTTPS."
            )
        if os.getenv("DASHBOARD_DEMO") == "1":
            raise HTTPException(403, "Connections are disabled in demo mode.")
        db = await connect(db_path)
        try:

            async def check():
                if not await db.execute_fetchall(
                    "SELECT 1 FROM accounts WHERE active=1 AND id=?", (slot,)
                ):
                    raise HTTPException(404, "Account unavailable.")

            await check()
            previous = load(slot)
            if request.method == "PUT":
                try:
                    body = await request.json()
                    token = body.get("token", "").strip()
                    channel = body.get("channel", "").strip()
                    user = body.get("user", "").strip()
                except (ValueError, AttributeError):
                    raise HTTPException(400, "Invalid connection details.") from None
                if not re.fullmatch(ID, channel) or (
                    user and not re.fullmatch(ID, user)
                ):
                    raise HTTPException(400, "Use numeric Discord IDs.")
                if not token and channel == previous.get("channel"):
                    token = previous["token"]
                if not re.fullmatch(r"[a-zA-Z0-9._-]{15,256}", token):
                    raise HTTPException(
                        400, "Enter the raw bot token without a Bot prefix."
                    )
                bot, guild = await verify(request.app.state.client, token, channel)
                data = dict(
                    token=token, channel=channel, user=user, bot=bot, guild=guild
                )
            if request.method != "GET":
                await db.execute("BEGIN IMMEDIATE")
                await check()
                if load(slot) != previous:
                    raise HTTPException(409, "Connection changed. Reopen this form.")
                if request.method == "PUT" and any(
                    rr.channel_for(a) == channel for a in rr.ACCOUNTS if a != slot
                ):
                    raise HTTPException(
                        409, "That channel is already connected to another profile."
                    )
                try:
                    store(slot, data if request.method == "PUT" else {"disabled": True})
                except OSError:
                    raise HTTPException(
                        500, "Could not save to this Windows profile. Check the host."
                    ) from None
                await db.execute("DELETE FROM rev_sync WHERE account=?", (slot,))
                await db.commit()
                if hasattr(request.app.state, "report_wake"):
                    request.app.state.report_wake.set()
            current = load(slot)
            return JSONResponse(
                dict(
                    channel=rr.channel_for(slot),
                    user=current.get("user", ""),
                    saved=bool(rr.token_for(slot) and rr.channel_for(slot)),
                    status=await rr.sync_status(db, slot),
                ),
                headers={"Cache-Control": "no-store"},
            )
        finally:
            await db.close()
