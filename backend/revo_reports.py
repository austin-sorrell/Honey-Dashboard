"""Optional, read-only Discord history reader for dedicated Revolution channels."""

import asyncio
import io
import json
import os
import re
import time
import uuid
from datetime import datetime
from pathlib import Path
from functools import lru_cache
from urllib.parse import urlsplit

import httpx
from PIL import Image
from storage import connect
from telemetry import ACCOUNTS, NECTARS, MULTIPLIER

SCHEMA = """
CREATE TABLE IF NOT EXISTS rev_reports(account TEXT, message TEXT, ts INTEGER, payload TEXT, PRIMARY KEY(account,message));
CREATE INDEX IF NOT EXISTS rev_recent ON rev_reports(account,ts);
CREATE TABLE IF NOT EXISTS rev_sync(account TEXT PRIMARY KEY, channel TEXT, cursor TEXT, status TEXT, checked INTEGER);
CREATE TABLE IF NOT EXISTS rev_labels(account TEXT, event INTEGER, profile TEXT, PRIMARY KEY(account,event));
"""
BUFFS = {
    "balloon blessing": ("blessing", 1000),
    "mondo blessing": ("mondo", 10),
    "mondo chick": ("mondo", 10),
    "wealth clock": ("clock", 5),
    "bubble bloat": ("bloat", 6),
    "tide blessing": ("tideblessing", 1.2),
}


def clean(v):
    return re.sub(r"<a?:\w+:\d+>|[*_`]", "", str(v)).strip()


def parse(embeds):
    if not any(
        re.search(r"\bhourly report\b", clean(e.get("title", "")), re.I) for e in embeds
    ):
        return None
    report = {"buffs": {}, "nectars": {}, "planters": {}}
    for e in embeds:
        for f in e.get("fields", []):
            group = clean(f.get("name", "")).lower()
            for line in clean(f.get("value", "")).splitlines():
                key, sep, val = line.partition(":")
                if not sep:
                    continue
                key = key.strip().lower()
                m = re.match(r"\s*([\d,]+(?:\.\d+)?)\s*([kmbtq%x×]?)", val, re.I)
                if not m:
                    continue
                digits = m[1].replace(",", "")
                if not digits or len(digits) > 24:
                    continue
                v = float(digits)
                unit = m[2].lower()
                if key in BUFFS and unit in ("x", "×"):
                    name, limit = BUFFS[key]
                    if 0 <= v <= limit:
                        report["buffs"][name] = v
                elif unit == "%" and 0 <= v <= 100:
                    if key.capitalize() in NECTARS:
                        report["nectars"][key.capitalize()] = v
                    elif "planter" in group and re.fullmatch("[a-z ]{2,36}", key):
                        report["planters"][key.title()] = v
                elif key in ("honey earned", "hourly average") and unit in MULTIPLIER:
                    report["earned" if key == "honey earned" else "average"] = (
                        v * MULTIPLIER[unit]
                    )
    return report


@lru_cache(maxsize=1)
def private_main():
    """Read only this Windows user's protected report configuration on startup."""
    if os.name != "nt" or not os.getenv("LOCALAPPDATA"):
        return {}
    import ctypes
    from ctypes import wintypes

    class Blob(ctypes.Structure):
        _fields_ = [("size", wintypes.DWORD), ("data", ctypes.c_void_p)]

    path = Path(os.environ["LOCALAPPDATA"]) / "Dashboard" / "main-reports.dpapi"
    try:
        raw = path.read_bytes()
        buf = ctypes.create_string_buffer(raw)
        source = Blob(len(raw), ctypes.addressof(buf))
        plain = Blob()
        if not ctypes.windll.crypt32.CryptUnprotectData(
            ctypes.byref(source), None, None, None, None, 1, ctypes.byref(plain)
        ):
            return {}
        try:
            data = json.loads(ctypes.string_at(plain.data, plain.size))
        finally:
            ctypes.memset(plain.data, 0, plain.size)
            ctypes.windll.kernel32.LocalFree(ctypes.c_void_p(plain.data))
        if not isinstance(data, dict) or not all(
            isinstance(data.get(k), str) and data[k]
            for k in ("token", "channel", "bot", "guild")
        ):
            return {}
        if all(
            re.fullmatch(r"[0-9]{15,22}", data[k]) for k in ("channel", "bot", "guild")
        ):
            return data
    except (OSError, ValueError):
        pass
    return {}


def setting(slot, key, env):
    if slot == "Main" and private_main():
        return private_main()[key]
    return os.getenv(env, "").strip()


def channel_for(slot):
    return setting(slot, "channel", "REVO_CHANNEL_" + slot.upper())


def token_for(slot):
    return setting(slot, "token", "REVO_REPORT_TOKEN")


def channel_link(slot):
    guild = setting(slot, "guild", "REVO_SERVER_ID")
    channel = channel_for(slot)
    if all(re.fullmatch(r"\d{15,22}", v) for v in (guild, channel)):
        return f"https://discord.com/channels/{guild}/{channel}"


def decode(data):
    with Image.open(io.BytesIO(data)) as im:
        if (
            im.format not in ("PNG", "JPEG", "WEBP")
            or im.width * im.height > 13500000
            or min(im.size) < 200
        ):
            return None
        im.load()
        return {"PNG": "png", "JPEG": "jpg", "WEBP": "webp"}[im.format]


async def get_chart(client, message):
    # Prefer the chart referenced by the hourly embed over unrelated attachments.
    attachments = message.get("attachments", [])
    urls = []
    for embed in message.get("embeds", []):
        url = embed.get("image", {}).get("url", "")
        if url.startswith("attachment://"):
            url = next(
                (
                    a.get("url", "")
                    for a in attachments
                    if a.get("filename") == url[13:]
                ),
                "",
            )
        if url:
            urls.append(url)
    urls.extend(a.get("url", "") for a in attachments)
    urls = list(dict.fromkeys(urls))
    for url in urls:
        u = urlsplit(url)
        if (
            u.scheme != "https"
            or u.netloc not in ("cdn.discordapp.com", "media.discordapp.net")
            or not u.path.startswith("/attachments/")
        ):
            continue
        async with client.stream("GET", url, follow_redirects=False) as res:
            if res.status_code != 200:
                continue
            data = bytearray()
            async for part in res.aiter_bytes():
                data.extend(part)
                if len(data) > 12 * 1024**2:
                    break
            if len(data) > 12 * 1024**2:
                continue
        try:
            ext = await asyncio.to_thread(decode, data)
        except (OSError, ValueError, Image.DecompressionBombError):
            continue
        if ext:
            return uuid.uuid4().hex + "." + ext, data


async def ingest(db, client, root, slot, msg):
    expected = os.getenv("REVO_WEBHOOK_ID_" + slot.upper(), "")
    if msg.get("webhook_id"):
        if expected and expected != msg["webhook_id"]:
            return
    else:
        author = msg.get("author") or {}
        bot = setting(slot, "bot", "REVO_REPORT_BOT_ID_" + slot.upper())
        if expected or not bot or not author.get("bot") or author.get("id") != bot:
            return
    report = parse(msg.get("embeds", []))
    if report is None:
        return
    ts = int(datetime.fromisoformat(msg["timestamp"]).timestamp())
    if ts > time.time() + 60:
        return
    args = (slot, msg["id"])
    if await db.execute_fetchall(
        "SELECT 1 FROM rev_reports WHERE account=? AND message=?", args
    ):
        return
    chart = await get_chart(client, msg)
    path = None
    try:
        await db.execute("BEGIN IMMEDIATE")
        if not await db.execute_fetchall(
            "SELECT 1 FROM accounts WHERE active=1 AND id=?", (slot,)
        ):
            await db.rollback()
            return
        await db.execute(
            "INSERT INTO rev_reports VALUES(?,?,?,?)", (*args, ts, json.dumps(report))
        )
        if chart:
            filename, data = chart
            path = root / "uploads" / slot / filename
            path.parent.mkdir(parents=True, exist_ok=True)
            await asyncio.to_thread(path.write_bytes, data)
            cur = await db.execute(
                """INSERT INTO events(account,ts,received,summary,kind,raw) VALUES(?,?,?,'Revolution hourly report','Hourly report',?)""",
                (slot, ts, ts, json.dumps(report)),
            )
            await db.execute(
                "INSERT INTO images(event_id,account,ts,filename,original,kind) VALUES(?,?,?,?,?,'Hourly report')",
                (cur.lastrowid, slot, ts, filename, "Revolution-" + filename),
            )
        await db.commit()
    except Exception:
        await db.rollback()
        if path:
            path.unlink(missing_ok=True)
        raise


async def sync(db, client, root, slot, channel, token):
    previous = await db.execute_fetchall(
        "SELECT cursor FROM rev_sync WHERE account=? AND channel=?", (slot, channel)
    )
    cursor = previous[0][0] if previous else ""
    delay = 0
    try:
        params = {"limit": 100}
        if cursor:
            params["after"] = cursor
        res = await client.get(
            f"https://discord.com/api/v10/channels/{channel}/messages",
            headers={"Authorization": "Bot " + token},
            params=params,
        )
        if res.status_code == 429:
            delay = max(2, float(res.json().get("retry_after", 60)))
        res.raise_for_status()
        for msg in sorted(res.json(), key=lambda m: int(m["id"])):
            await ingest(db, client, root, slot, msg)
            cursor = msg["id"]
        status = "Connected"
    except httpx.HTTPStatusError as e:
        status = "Discord returned " + str(e.response.status_code)
    except Exception:
        await db.rollback()
        status = "Could not read reports"
    await db.execute(
        "INSERT OR REPLACE INTO rev_sync VALUES(?,?,?,?,?)",
        (slot, channel, cursor, status, int(time.time())),
    )
    await db.commit()
    return delay


async def watch(db_path, client, root):
    channels = [channel_for(s) for s in ACCOUNTS]
    if not any(token_for(slot) for slot in ACCOUNTS):
        return
    while True:
        db = await connect(db_path)
        try:
            for slot, ch in zip(ACCOUNTS, channels):
                token = token_for(slot)
                if (
                    not token
                    or not re.fullmatch(r"\d{15,22}", ch)
                    or channels.count(ch) != 1
                ):
                    continue
                if not await db.execute_fetchall(
                    "SELECT 1 FROM accounts WHERE active=1 AND id=?", (slot,)
                ):
                    continue
                delay = await sync(db, client, root, slot, ch, token)
                if delay:
                    await asyncio.sleep(delay)
        except Exception:
            import logging

            logging.warning("Report sync unavailable. Retrying in one minute.")
        finally:
            await db.close()
        await asyncio.sleep(60)


async def sync_status(db, slot):
    from storage import rows

    now = int(time.time())
    channel = channel_for(slot)
    sync = await rows(
        db,
        "SELECT status,checked FROM rev_sync WHERE account=? AND channel=?",
        (slot, channel),
    )
    status = "Not connected"
    if channel and token_for(slot):
        if not re.fullmatch(r"\d{15,22}", channel):
            status = "Invalid channel"
        elif sum(channel_for(a) == channel for a in ACCOUNTS) > 1:
            status = "Duplicate channel"
        elif sync and now - sync[0]["checked"] < 180:
            status = sync[0]["status"]
        else:
            status = "Waiting for sync"
    return status
