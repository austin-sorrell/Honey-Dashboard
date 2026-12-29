"""Account-local starting conditions for the planter simulator."""
import json
import re

from storage import rows
from telemetry import NECTARS


def key(s):
    return re.sub("[^a-z]", "", s.lower()).removesuffix("planter")


async def snapshot(db, account, now):
    # Never merge different hours into a single starting reading.
    reports = await rows(db, """
        SELECT ts,payload FROM rev_reports WHERE account=? AND ts<=?
        UNION ALL SELECT end,payload FROM hourly WHERE account=? AND end<=?
        ORDER BY ts DESC LIMIT 12""", (account, now, account, now))
    at, report, levels = 0, {}, {}
    for row in reports:
        item = json.loads(row["payload"])
        levels = {name.capitalize(): v for name, v in item.get("nectars", {}).items()
                  if name.capitalize() in NECTARS and isinstance(v, (int, float)) and 0 <= v <= 100}
        if levels:
            at, report = row["ts"], item
            break
    metrics = await rows(db, """SELECT name,value,ts FROM metrics WHERE account=?
        AND name IN (?,?,?,?,?) AND ts>? AND ts<=? ORDER BY ts DESC""",
                         (account, *NECTARS, at, now))
    for row in metrics:
        value = json.loads(row["value"])
        if isinstance(value, (float, int)) and 0 <= value <= 100:
            if row["ts"] > at:
                at, report, levels = row["ts"], {}, {}
            if row["ts"] == at:
                levels[row["name"]] = value

    planted = {}
    anchor = at or now
    for row in await rows(db, """SELECT summary,ts FROM events WHERE account=? AND ts BETWEEN ? AND ?
        AND (summary LIKE 'Planted:%' OR summary LIKE 'Harvested:%' OR summary LIKE 'Planter growth:%')
        ORDER BY ts,id""", (account, anchor - 86400, anchor)):
        text = row["summary"]
        action = re.fullmatch(r"(Planted|Harvested): (.+?)(?: \((.+)\))?", text)
        growth = re.fullmatch(r"Planter growth: (.+?) in (.+) read (\d+)%", text)
        if action:
            name = key(action[2])
            planted.pop(name, None)
            if action[1] == "Planted" and action[3]:
                planted[name] = dict(name=name, field=action[3], progress=0, ts=row["ts"])
        elif growth:
            name = key(growth[1])
            planted[name] = dict(name=name, field=growth[2], progress=int(growth[3]), ts=row["ts"])

    reported = report.get("planters", {})
    if isinstance(reported, list):
        planted = {key(p["name"]): dict(name=key(p["name"]), field=p["field"], harvest=p["harvest"])
                   for p in reported if p.get("harvest", 0) > 0}
    else:
        for name, progress in reported.items():
            if key(name) in planted:
                planted[key(name)].update(progress=progress, ts=anchor)
    return dict(at=at, now=now, levels=levels, active=list(planted.values())[-3:],
                projected={k.capitalize(): v for k, v in report.get("projected", {}).items()})
