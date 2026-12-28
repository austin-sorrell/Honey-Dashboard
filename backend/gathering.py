"""Reconstruct observed gathering cycles without treating ordinary exits as drift."""

import json, re, time
from fastapi import Depends, HTTPException
from pydantic import BaseModel, Field
from typing import Literal
from storage import connect, rows, account_states
from revo_reports import channel_link


class Label(BaseModel):
    profile: str = Field(max_length=48, pattern=r"^[\w .()/-]*$")


def field_name(text):
    return re.sub(r"\s+Field$", "", text.strip(), flags=re.I)


TOKEN_GROUPS = {
    "Buffs": (
        "buff",
        "buffs",
        "haste",
        "focus",
        "melody",
        "inspire",
        "baby love",
        "blue boost",
        "red boost",
        "white boost",
        "honey mark",
        "pollen mark",
        "bomb",
        "blue bomb",
        "red bomb",
    ),
    "Fruits": (
        "fruit",
        "fruits",
        "strawberry",
        "blueberry",
        "pineapple",
        "sunflower seed",
        "coconut",
    ),
    "Consumables": (
        "consumable",
        "consumables",
        "gumdrops",
        "gumdrop",
        "glitter",
        "glue",
        "oil",
        "enzymes",
        "tropical drink",
        "red extract",
        "blue extract",
        "stinger",
        "magic bean",
        "jelly beans",
        "royal jelly",
        "snowflake", "moon charm", "gingerbread bear", "treat", "star treat",
        "micro converter", "field dice", "loaded dice", "smooth dice",
        "bitterberry", "neonberry", "star jelly", "atomic treat", "cloud vial",
        "honeysuckle", "purple potion", "super smoothie", "marshmallow bee", "ant pass",
    ),
    "Eggs": (
        "egg",
        "eggs",
        "basic egg",
        "silver egg",
        "gold egg",
        "diamond egg",
        "mythic egg",
    ),
    "Token link": ("token link",),
    "Waxes": ("wax", "waxes", "soft wax", "hard wax", "caustic wax", "swirled wax"),
    "Tickets": ("ticket", "tickets"),
}


# Keep the same vocabulary for the log reader, Tokens and Run history.
TOKEN_NAMES = {name: group for group, names in TOKEN_GROUPS.items() for name in names}
ITEM_NAMES = {
    name for name, group in TOKEN_NAMES.items()
    if group not in ("Buffs", "Token link")
    and name not in ("fruit", "fruits", "egg", "eggs", "wax", "waxes",
                     "consumable", "consumables", "gumdrop", "tickets")
}
ALIASES = {name + "s": name for name in ITEM_NAMES}
ALIASES.update({"blueberries": "blueberry", "strawberries": "strawberry",
                "royal jellies": "royal jelly", "gumdrop": "gumdrops",
                "bitterberries": "bitterberry", "neonberries": "neonberry",
                "micro-converter": "micro converter"})


def pickup_name(name):
    key = name.strip().lower()
    return ALIASES.get(key, key)


def token_group(name):
    return TOKEN_NAMES.get(pickup_name(name))


def token_event(text):
    if not text.startswith("Token Collected: "):
        return None
    name, _, quantity = text[17:].partition(" ×")
    count, _, total = quantity.partition(" · Total: ")
    if token_group(name) and count.isdecimal() and 0 < len(count) <= 9:
        return pickup_name(name), int(count), total or None
    return None


def activity(events):
    stats = {key: {} for key in ("bugs", "fields", "quests", "tokens")}

    def add(key, name, sub, count=1):
        group = stats[key].setdefault(name, {})
        group[sub] = group.get(sub, 0) + count

    for e in events:
        text = e["summary"]
        if text.startswith("Bug Killed:"):
            bug, _, field = text[11:].strip().partition(" in ")
            if not field:
                explicit = re.fullmatch(r"(.+?) \((.+?)\)", bug)
                if explicit:
                    bug, field = explicit.groups()
            field = field_name(field) or "No field recorded"
            count = e.get("occurrences", 1)
            add("bugs", bug, field, count)
            add("fields", field, bug, count)
        elif "Quest Completed:" in text:
            bear, quest = text.removeprefix("Starting: Quest: ").split(
                "Quest Completed:", 1
            )
            add("quests", bear.strip() or "Completed", quest.strip() or "Quest")
        elif pickup := token_event(text):
            name, amount, _ = pickup
            add("tokens", TOKEN_NAMES[name], name.title(), amount)
    return stats


def summarize(events, account, now):
    runs = []
    planters = []
    current = None
    target = None
    polar = False
    mode = None
    relay = None
    tad = None
    for e in events:
        b = e["summary"]
        ts = e["ts"]
        if b.startswith(("Planted:", "Harvested:", "Planter growth:")):
            planters.append(dict(ts=ts, text=b))
        if b.startswith(("Relay Connected", "Relay Disconnected")):
            relay = {"text": b.split(":", 1)[0], "ts": ts}
        if b.startswith("Tad Sync:"):
            tad = {"text": b[9:].strip(), "ts": ts}
        if b.startswith(("Begin: Macro", "End: Macro")):
            if current:
                current["open"] = False
            current = target = mode = None
            polar = False
            continue
        if b.startswith("Travelling To:"):
            polar = "(Polar Bear)" in b and "Submit " not in b
            match = re.fullmatch(r"Travelling To: (.+?) Field(?: \(Polar Bear\))?", b)
            target = (
                match[1]
                if match and not match[1].startswith(("Collect ", "Kill "))
                else None
            )
        pattern = re.match(
            r"^(?:Gather(?:ing)? Pattern|Pattern|Movement Profile|AI Gather): (.{1,48})$",
            b,
        )
        if pattern:
            p = pattern[1]
            if b.startswith(("AI Gather:", "Movement Profile:")):
                p = "AI · " + p if p.lower() not in ("off", "disabled") else None
            if current and current["gathering"]:
                if current["origin"] != "Edited" and p:
                    current.update(profile=p, origin="Log")
            else:
                mode = p
        if b.startswith("Gathering: "):
            if current:
                current["open"] = False
            field = field_name(b[11:].replace(" (Polar Bear)", ""))
            polar = polar or "(Polar Bear)" in b
            label = e.get("label")
            current = dict(
                id=e["id"],
                field=field,
                start=ts,
                profile=label or mode or ("Unspecified" if polar else "Kettle"),
                origin="Edited" if label else "Log" if mode else "Default",
                purpose="Polar Bear" if polar else "Gather",
                active=0,
                gain=None,
                gather=0,
                open=True,
                gathering=True,
                converted=False,
                flags=[],
                steps=[],
                items={},
                baseline=e["session"],
                sampled=e.get("sampled"),
                initial=e["uptime"],
            )
            if target and field.casefold() != target.casefold():
                current["flags"].append("Expected " + target)
            target = mode = None
            polar = False
            runs.append(current)
        if not current:
            continue
        r = current
        if e["uptime"] is not None and r["initial"] is not None:
            elapsed = int(e["uptime"] - r["initial"])
            if elapsed < r["active"]:
                current = None
                r["open"] = False
                continue
            r["active"] = elapsed
        if r["gathering"]:
            r["gather"] = r["active"]
        if (
            e["session"] is not None
            and r["baseline"] is not None
            and e["session"] >= r["baseline"]
        ):
            r["gain"] = e["session"] - r["baseline"]
        if b.startswith("Finished Converting"):
            first = r["sampled"]
            last = e.get("sampled")
            r["verified"] = bool(
                first
                and last
                and first < last
                and 0 <= r["start"] - first <= 90
                and 0 <= ts - last <= 90
            )
            r["final_gain"] = r["gain"]
            r["final_active"] = r["active"]
        if b.startswith(
            (
                "Gathering Finished",
                "Exiting Field",
                "Returning To Hives",
                "Converting ",
                "Travelling To:",
                "Finished Converting",
            )
        ):
            r["gathering"] = False
        if b.startswith(("Field Drift", "Off Field", "Out of Field", "Drift Detected")):
            r["flags"].append("Drift reported")
        elif b.startswith(
            ("Macro stall", "Resetting Character:", "Disconnected:", "You Died!")
        ):
            r["flags"].append(b.split(":")[0])
        if b.startswith("Finished Converting"):
            r["converted"] = True
        pickup = token_event(b)
        if pickup and pickup[0] in ITEM_NAMES:
            if r["gathering"]:
                name, gain, total = pickup
                item = r["items"].setdefault(name, {"gain": 0})
                item["gain"] += gain
                # Never carry a stale inventory reading across a later pickup.
                item["total"] = total
            continue
        if b != "Honey reading":
            r["steps"].append(dict(ts=ts, text=b.split("\n")[0]))
        if b.startswith(
            (
                "Disconnected:",
                "Resetting Character:",
                "You Died!",
                "Travelling To:",
                "Opening Roblox",
                "Planting:",
                "Harvesting:",
                "Killing Bug:",
            )
        ):
            r["open"] = False
            current = None
    for r in runs:
        r["flags"] = list(dict.fromkeys(r["flags"]))
        r["steps"] = r["steps"][-50:]
        r["live"] = (
            r["open"]
            and account["health"] == "Online"
            and account.get("running") is True
        )
        if r["live"] and account["uptime"] is not None and r["initial"] is not None:
            r["active"] = max(r["active"], int(account["uptime"] - r["initial"]))
            if r["gathering"]:
                r["gather"] = r["active"]
            if account["session"] is not None and r["baseline"] is not None:
                r["gain"] = max(0, account["session"] - r["baseline"])
        if r["converted"] and not r["open"]:
            r["gain"] = r["final_gain"] if r["verified"] else None
            r["active"] = r["final_active"]
        for k in ("initial", "baseline", "sampled"):
            del r[k]
    return dict(
        runs=runs[-300:][::-1], planters=planters[-40:][::-1], relay=relay, tad=tad
    )


def register_gathering(router, db_path, edit_db):
    from dashboard_api import Slot

    @router.put("/gathering/{slot}/{event}")
    async def label(slot: Slot, event: int, body: Label, db=Depends(edit_db)):
        if not await db.execute_fetchall(
            "SELECT 1 FROM events WHERE account=? AND id=? AND summary LIKE 'Gathering: %'",
            (slot, event),
        ):
            raise HTTPException(404, "Unknown run")
        await db.execute(
            "INSERT OR REPLACE INTO rev_labels VALUES(?,?,?)",
            (slot, event, body.profile.strip()),
        )
        await db.commit()
        return {"ok": True}

    @router.get("/gathering/{slot}")
    async def read(slot: Slot, period: Literal["12h", "24h", "7d", "30d"] = "24h"):
        db = await connect(db_path)
        try:
            await db.execute("BEGIN")
            now = int(time.time())
            start = (
                now - {"12h": 43200, "24h": 86400, "7d": 604800, "30d": 2592000}[period]
            )
            accounts = await account_states(db, now, brief=True)
            account = next((a for a in accounts if a["id"] == slot), None)
            if not account:
                raise HTTPException(404, "Unknown account")
            events = await rows(
                db,
                """SELECT e.id,e.ts,e.summary,e.session,e.uptime,l.profile AS label,
              CASE WHEN json_valid(e.raw) THEN json_extract(e.raw,'$.balance_at') END AS sampled
              FROM display_events e LEFT JOIN rev_labels l ON e.account=l.account AND e.id=l.event
              WHERE e.account=? AND e.ts>=? AND e.kind!='Hourly report'
              ORDER BY e.ts DESC,e.id DESC LIMIT 20000""",
                (slot, start),
            )
            result = summarize(reversed(events), account, now)
            result["activity"] = activity(events)
            if len(events) == 20000:
                # A busy account can exhaust the run-history budget in a few days.
                kills = await rows(
                    db,
                    """SELECT summary, COUNT(*) AS occurrences FROM display_events
                       WHERE account=? AND ts>=? AND summary GLOB 'Bug Killed:*'
                       AND kind!='Hourly report' GROUP BY summary""",
                    (slot, start),
                )
                full = activity(kills)
                for key in ("bugs", "fields"):
                    result["activity"][key] = full[key]
            result["limited"] = len(events) == 20000 or len(result["runs"]) == 300
            reports = await rows(
                db,
                "SELECT ts,payload FROM rev_reports WHERE account=? AND ts>=? ORDER BY ts DESC LIMIT 72",
                (slot, start),
            )
            result["reports"] = [
                dict(ts=r["ts"], **json.loads(r["payload"])) for r in reports
            ]
            from revo_reports import sync_status

            status = await sync_status(db, slot)
            result.update(sync=status, discord=channel_link(slot), now=now)
            return result
        finally:
            await db.close()
