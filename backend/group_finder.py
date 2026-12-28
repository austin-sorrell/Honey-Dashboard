"""Read-only public listings. Keep private links, chat and player IDs out of Dashboard."""
import asyncio
import re
import time
from typing import Literal
from uuid import UUID

import httpx
from fastapi import HTTPException, Request

FEED = "https://groups.beeswarm.live/groups/list"
TYPES = {"puff-run", "sprout-party", "windy-bee", "stickbug", "retro-swarm",
         "chill", "macro-server", "private-server"}


def requirements(opts):
    for rule in (opts.get("requirements") or [])[:32]:
        def valid(value):
            return isinstance(value, str) and re.fullmatch(r"[a-z0-9_-]{1,48}", value)

        if not isinstance(rule, dict) or not valid(rule.get("kind")):
            continue
        minimum = rule.get("min")
        yield dict(kind=rule["kind"], preferred=rule.get("level") == "preferred",
                   target=rule.get("target") if valid(rule.get("target")) else "",
                   minimum=minimum if isinstance(minimum, int) else None,
                   choices=[v for v in (rule.get("any_of") or [])[:24] if valid(v)])


def listing(row):
    g = row["group"]
    if (g["visibility"] != "visible" or g.get("hidden_at") or g["type"] not in TYPES
            or g["status"] not in ("open", "full")):
        return None
    slots = [
        dict(field=s["kind"], filled=int(s["filled"]), capacity=int(s["capacity"]))
        for s in (row.get("slots") or [])[:12]
        if re.fullmatch("[a-z-]{1,32}", s["kind"])
    ]
    opts = g.get("options") or {}
    rules = list(requirements(opts))
    field = opts.get("field")
    if not slots and isinstance(field, str) and re.fullmatch("[a-z-]{1,32}", field):
        slots.append(dict(field=field, filled=1, capacity=1))
    players = g.get("honor_player_count")
    if players is None:
        players = g["member_count"]
    capacity = int(g["max_players"] or 0)
    return dict(
        id=str(UUID(g["id"])), title=str(g["title"] or "")[:120],
        type=g["type"], region=str(g["region"] or "")[:6].upper(),
        players=int(players), capacity=capacity, slots=slots,
        full=g["status"] == "full" or (capacity > 0 and int(players) >= capacity),
        approval=g["join_mode"] == "approval", active=int(g["last_activity_at"]),
        rules=rules, claimable=bool(row.get("slots")),
        level=int(g.get("min_hive_level") or 0),
        preferred=any(r.get("kind") == "hive_level" and r["preferred"]
                      for r in rules),
    )


async def fetch_board(client, board):
    params = {"lifecycle": "run"} if board == "run" else {"type": board}
    groups = {}
    for _ in range(6):
        response = await client.get(FEED, params=params, timeout=8)
        response.raise_for_status()
        data = response.json()
        if not isinstance(data["groups"], list):
            raise ValueError
        for row in data["groups"]:
            try:
                item = listing(row)
            except (ValueError, KeyError, TypeError, AttributeError, OverflowError):
                continue
            if item:
                groups[item["id"]] = item
        cursor = data.get("next_cursor")
        if not cursor or not isinstance(cursor, str) or cursor == params.get("cursor"):
            break
        params["cursor"] = cursor
    return dict(groups=list(groups.values()), partial=bool(cursor), updated=int(time.time()))


def register_groups(router):
    cache, retry, locks = {}, {}, {}

    @router.get("/groups")
    async def groups(request: Request, board: Literal["run", "macro-server", "private-server"] = "run"):
        async with locks.setdefault(board, asyncio.Lock()):
            result = cache.get(board)
            now = time.time()
            ttl = 25 if board == "run" else 90
            if (not result or now - result["updated"] >= ttl) and now >= retry.get(board, 0):
                try:
                    result = await asyncio.wait_for(fetch_board(request.app.state.client, board), 18)
                    cache[board] = result
                except (TimeoutError, httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError):
                    retry[board] = time.time() + 60
            if not result or time.time() - result["updated"] > 600:
                raise HTTPException(503, "Public board unavailable")
            return dict(**result, stale=time.time() - result["updated"] > ttl)
