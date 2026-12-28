"""Bounded live series. Missing readings are gaps, never synthetic zeros."""

import json, re, time
from fastapi import HTTPException
from storage import connect, rows

BUFFS = {
    "boost": "boost",
    "balloon aura": "balloonaura",
    "festive mark": "festivemark",
    "focus": "focus",
    "haste": "haste",
    "melody": "melody",
    "baby love": "babylove",
    "balloon blessing": "blessing",
    "wealth clock": "clock",
    "bubble bloat": "bloat",
    "tide blessing": "tideblessing",
    "mondo chick": "mondo",
    "inspire": "inspire",
    "honey mark": "honeymark",
    "pollen mark": "pollenmark",
    "pop star": "popstar",
    "guiding star": "guiding",
    "bomb combo": "bombcombo",
    "bear morph": "bear",
}


_AMOUNT = r"(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?"
_POLLEN = re.compile(
    rf"(?:Detected )?(?:Pollen|Backpack)(?: Fill)?\s*:\s*({_AMOUNT})\s*(?:%.*|/\s*({_AMOUNT})(?:\s*\(\d+(?:\.\d+)?\s*%\))?)\s*$",
    re.I,
)


def pollen_percent(body):
    match = _POLLEN.fullmatch(body)
    if not match:
        return None
    amount = float(match[1].replace(",", ""))
    if not match[2]:
        return amount if amount <= 100 else None
    capacity = float(match[2].replace(",", ""))
    if 0 <= amount <= capacity < float("inf") and capacity > 0:
        return round(amount / capacity * 100, 2)


def sample(reader, s, t, key, value):
    reader.db.execute(
        "INSERT OR REPLACE INTO live_samples VALUES(?,?,?,?,?)",
        (reader.slot, t, key, value, s["category"]),
    )


def observe(reader, s, t, b):
    if not s.get("running"):
        return
    if b.startswith("Detected Honey:") and s.get("balance_at") == t:
        prev = s.get("rate_base")
        if not prev or t - prev[0] > 90:
            s["rate_base"] = [t, s["session"], s["uptime"]]
        elif t - prev[0] >= 5:
            delta = s["uptime"] - prev[2]
            if delta == t - prev[0]:
                sample(reader, s, t, "honey", (s["session"] - prev[1]) / delta)
            s["rate_base"] = [t, s["session"], s["uptime"]]
    elif (percentage := pollen_percent(b)) is not None:
        sample(reader, s, t, "pollen", percentage)
    elif ": stack " in b or b.startswith(("Pulse started ", "Buff: ")):
        match = re.fullmatch(
            r"(?:Buff: |Pulse started )?([A-Za-z ]+)(?:: stack -?\d+ -> | stack=|: )(-?\d+(?:\.\d+)?)(?:x| until=.*)?",
            b,
        )
        if (
            match
            and (key := BUFFS.get(match[1].lower()))
            and 0 <= float(match[2]) <= 100000
        ):
            sample(reader, s, t, key, float(match[2]))


def register_monitor(router, path):
    from dashboard_api import Slot

    @router.get("/monitor/{slot}")
    async def monitor(slot: Slot):
        db = await connect(path)
        try:
            now = int(time.time())
            if not await db.execute_fetchall(
                "SELECT 1 FROM accounts WHERE id=? AND active=1", (slot,)
            ):
                raise HTTPException(404)
            metrics = {
                m["name"]: json.loads(m["value"])
                for m in await rows(
                    db, "SELECT name,value FROM metrics WHERE account=?", (slot,)
                )
            }
            status = await rows(
                db,
                "SELECT ts,seen,status FROM metrics LEFT JOIN workers USING(account) LEFT JOIN rev_sources USING(account) WHERE account=? AND name='clock'",
                (slot,),
            )
            last = status[0] if status else {}
            state = "Waiting"
            if last:
                state = (
                    "Inactive"
                    if not metrics["clock"][1]
                    else "Stale"
                    if now - last["ts"] > 90 or now - (last["seen"] or 0) > 40
                    else "Running"
                )
                if (last["status"] or "").startswith(
                    ("Multiple active", "Cannot read", "Log reader error", "Waiting for a .log")
                ):
                    state = "Check source"
            if state=="Running":
                await db.execute("INSERT INTO hud_demand VALUES(?,?) ON CONFLICT(account) DO UPDATE SET seen=excluded.seen WHERE seen<=?",(slot,now,now-4))
                await db.commit()
            elif last:
                now=min(now,last["ts"])
            series = {}
            for t, k, v, phase in await db.execute_fetchall(
                "SELECT ts,key,value,phase FROM live_samples WHERE account=? AND ts BETWEEN ? AND ? ORDER BY ts",
                (slot, now - 3600, now),
            ):
                series.setdefault(k, []).append((t, v, phase))
            reports = await rows(
                db,
                "SELECT ts,payload FROM rev_reports WHERE account=? AND ts<=? ORDER BY ts DESC LIMIT 1",
                (slot, now),
            )
            report = {}
            if reports:
                t = reports[0]["ts"]
                report = dict(ts=t, **json.loads(reports[0]["payload"]))
                if t >= now - 3600:
                    for k, v in report["buffs"].items():
                        series.setdefault(k, []).append((t, v, "Hourly report"))
                        series[k].sort()
            logs = await rows(
                db,
                "SELECT id,ts,summary FROM display_events WHERE account=? AND summary!='Honey reading' ORDER BY ts DESC,id DESC LIMIT 100",
                (slot,),
            )
            frames = await rows(
                db,
                "SELECT received,version FROM honey_frames WHERE account=? AND received>=?",
                (slot, now - 30),
            )
            return dict(
                now=now,
                state=state,
                metrics=metrics,
                series=series,
                logs=logs[::-1],
                report=report,
                frame=frames[0] if frames and state == "Running" else None,
            )
        finally:
            await db.close()
