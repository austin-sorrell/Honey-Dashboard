"""Read-only nectar and planter observations for a single Dashboard slot."""

import json
import re

from storage import rows
from telemetry import NECTARS

WINDOW = 48 * 3600
ACTION = re.compile(r"(Planted|Harvested):\s*(.+?)(?:\s+\(([^()]+)\))?", re.I)
GROWTH = re.compile(r"Planter growth:\s*(.+?) in (.+?) read (\d+(?:\.\d+)?)%", re.I)


def key(s):
    return re.sub("[^a-z]", "", s.lower()).removesuffix("planter")


def percent(v):
    return type(v) in (int, float) and 0 <= v <= 100


def planter(ts, name, action, field="", progress=None, harvest=None):
    return dict(
        ts=ts,
        name=key(name),
        label=name.strip(),
        action=action,
        field=field,
        progress=progress,
        harvest=harvest,
    )


async def snapshot(db, account, now):
    start = now - WINDOW
    samples = {}
    events = []

    def record(ts, name, value, source):
        name = name.strip().lower().removesuffix(" nectar").capitalize()
        if name in NECTARS and percent(value):
            samples[ts, name] = dict(ts=ts, name=name, value=value, source=source)

    for row in await rows(
        db,
        """SELECT name,value,ts FROM metrics WHERE account=?
            AND name IN (?,?,?,?,?) AND ts BETWEEN ? AND ?""",
        (account, *NECTARS, start, now),
    ):
        record(row["ts"], row["name"], json.loads(row["value"]), "Telemetry")

    for row in await rows(
        db,
        """SELECT name,value,ts,source FROM nectar_samples WHERE account=?
           AND minute BETWEEN ? AND ? AND ts BETWEEN ? AND ?""",
        (account, start // 60, now // 60, start, now),
    ):
        record(row["ts"], row["name"], row["value"], row["source"])

    # Project out heavy graph series in SQLite. A report may have planters but no nectars.
    reports = await rows(
        db,
        """
        SELECT ts, json_extract(payload,'$.nectars') levels, json_extract(payload,'$.planters') pots,
               'Revolution' source FROM rev_reports WHERE account=? AND ts BETWEEN ? AND ?
        UNION ALL
        SELECT end, json_extract(payload,'$.nectars'), json_extract(payload,'$.planters'), 'StatMonitor'
        FROM hourly WHERE account=? AND end BETWEEN ? AND ?
        ORDER BY ts,source DESC""",
        (account, start, now) * 2,
    )
    for row in reports:
        ts = row["ts"]
        for name, value in json.loads(row["levels"] or "{}").items():
            record(ts, name, value, row["source"])
        pots = json.loads(row["pots"] or "{}")
        if isinstance(pots, list):
            for p in pots:
                due = p.get("harvest")
                events.append(
                    planter(
                        ts,
                        p["name"],
                        "Reported",
                        p["field"],
                        harvest=due if isinstance(due, int) and due > ts else None,
                    )
                )
        else:
            for name, value in pots.items():
                if percent(value):
                    events.append(planter(ts, name, "Growth", progress=value))

    # Never stop at the last hourly reading. The log can be many events newer.
    for row in await rows(
        db,
        """SELECT summary,ts FROM events WHERE account=? AND ts BETWEEN ? AND ?
        AND (summary LIKE 'Planted:%' OR summary LIKE 'Harvested:%' OR summary LIKE 'Planter growth:%')
        ORDER BY ts,id""",
        (account, start, now),
    ):
        text = row["summary"].strip()
        action = ACTION.fullmatch(text)
        growth = GROWTH.match(text)
        if action:
            events.append(
                planter(row["ts"], action[2], action[1].capitalize(), action[3] or "")
            )
        elif growth and percent(float(growth[3])):
            events.append(
                planter(row["ts"], growth[1], "Growth", growth[2], float(growth[3]))
            )

    # Carry the field only within the same observed planting. Preserve log order
    # for a harvest and replant that share a second.
    fields = {}
    events.sort(key=lambda e: e["ts"])
    for e in events:
        name = e["name"]
        if e["action"] == "Planted":
            fields.pop(name, None)
        if not e["field"]:
            e["field"] = fields.get(name, "")
        if e["action"] == "Harvested":
            fields.pop(name, None)
        elif e["field"]:
            fields[name] = e["field"]

    return dict(
        now=now, samples=sorted(samples.values(), key=lambda r: r["ts"]), events=events
    )
