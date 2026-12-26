"""Read-only discovery of the selected Revolution bot's Discord slash commands."""

import asyncio
import os
import re
import time
import httpx

BASE = "https://discord.com/api/v10"


def flatten(items, prefix=""):
    for item in items:
        if not prefix and item.get("type", 1) != 1:
            continue
        path = (prefix + " " + item["name"]).strip()
        options = item.get("options", [])
        children = [o for o in options if o.get("type") in (1, 2)]
        if children:
            yield from flatten(children, path)
        else:
            yield dict(
                name=path,
                description=item.get("description", ""),
                args=[
                    dict(
                        name=o["name"],
                        required=bool(o.get("required")),
                        description=o.get("description", ""),
                        choices=[str(c["name"]) for c in o.get("choices", [])],
                    )
                    for o in options
                ],
            )


async def registered(client, token, guild):
    async def read(path):
        res = await client.get(
            BASE + path,
            headers={"Authorization": "Bot " + token},
            timeout=6,
            follow_redirects=False,
        )
        res.raise_for_status()
        return res.json()

    app = (await read("/oauth2/applications/@me"))["id"]
    if not str(app).isdigit():
        raise ValueError()
    items = await read(f"/applications/{app}/commands")
    if guild:
        scoped = await read(f"/applications/{app}/guilds/{guild}/commands")
        override = {c["name"] for c in scoped}
        items = [c for c in items if c["name"] not in override] + scoped
    return list(flatten(items))


def install_catalog(router):
    from fastapi import Request
    from dashboard_api import Slot

    cache = {}
    lock = asyncio.Lock()

    @router.get("/commands/{slot}")
    async def commands(slot: Slot, request: Request):
        key = slot.upper()
        guild = os.getenv("REVO_SERVER_ID", "").strip()
        channel = os.getenv("REVO_COMMAND_CHANNEL_" + key, "").strip()
        token = (
            os.getenv("REVO_COMMAND_TOKEN_" + key)
            or os.getenv("REVO_COMMAND_TOKEN", "")
        ).strip()
        if not re.fullmatch(r"[0-9]{15,22}", guild):
            guild = ""
        url = (
            f"https://discord.com/channels/{guild}/{channel}"
            if guild and re.fullmatch(r"[0-9]{15,22}", channel)
            else None
        )
        result = dict(channel=url, commands=[], status="Guide")
        if not token:
            return result
        async with lock:
            if slot in cache and time.monotonic() < cache[slot][0]:
                return cache[slot][1]
            try:
                items = await registered(request.app.state.client, token, guild)
                result.update(
                    commands=items,
                    status="Bot connected" if items else "No slash commands registered",
                )
            except (httpx.HTTPError, ValueError, KeyError, TypeError):
                result["status"] = "Bot unavailable"
            cache[slot] = (time.monotonic() + 300, result)
            return result
