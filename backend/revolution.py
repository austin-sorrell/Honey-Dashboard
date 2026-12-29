"""Read only explicitly selected Revolution logs. Persist cursor and observations together."""

import datetime as dt
import hashlib
import json
import re
import time
import uuid
from pathlib import Path

from telemetry import NECTARS, nectar_levels
from storage import SAVE_NECTAR, TRIM_NECTAR

# Ignore goals, settings and planner diagnostics even if they contain percentages.
NECTAR_LINE = re.compile(
    r"^(?:(?:Detected|Current) )?(?:Nectar(?:s| levels)?|(?:"
    + "|".join(NECTARS) + r")(?: Nectar)?)\s*[:=]", re.I
)

LINE = re.compile(
    r"^\[?([0-2]\d:[0-5]\d:[0-5]\d)\]\s+(?:\[\w+\] )?(DEBUG|INFO|SUCCESS|WARN(?:ING)?|ERROR):\s*(.*)"
)
BALLOON = re.compile(
    r"^(?::honey:\s*)?Balloon Honey:\s*(\d{1,24}(?:,\d{3}){0,6}(?:\.\d{1,8})?)([KMBTQ]?)\s*$",
    re.I,
)
PICKUP = re.compile(
    r"(?:Token Collected|Collected Tokens?|Picked Up Token|Item Collected|Collected Item|Picked Up(?: Item)?|Item Gain):\s*"
    r"([a-z -]{2,30}?)(?:\s*:?\s*[x×+]([\d,]{1,11}))?"
    r"(?:\s*[,·|(-]?\s*Total:?\s*([\d,]{1,20}(?:\.\d{1,3})?[KMBTQ]?)\)?)?",
    re.I,
)
PRIVATE = re.compile(
    r"https?://|cookie|token|password|webhook|roblosecurity|[A-Za-z]:\\|[a-z0-9_-]{40,}",
    re.I,
)
SCHEMA = """
CREATE TABLE IF NOT EXISTS hud_demand(account TEXT PRIMARY KEY, seen INTEGER);
CREATE TABLE IF NOT EXISTS rev_sources(account TEXT PRIMARY KEY, folder TEXT, state TEXT, status TEXT);
CREATE TABLE IF NOT EXISTS rev_sessions(account TEXT, id TEXT, uptime INTEGER, totals TEXT, PRIMARY KEY(account,id));
"""


# Accept explicit outcomes only. Travel targets, attempts and drops don't prove a kill.
_BUG = (
    r"Ladybug|Rhino Beetle|Beetle|Mantis|Scorpion|Spider|Werewolf|"
    r"Vicious Bee|Gifted Vicious Bee|Mondo Chick|King Beetle|Tunnel Bear|"
    r"Stump Snail|Coconut Crab|Commando Chick|Cave Monster|Mechsquito|"
    r"Snowbear|Ant|Giant Ant|Army Ant|Flying Ant|Fire Ant|Stick Bug"
)
_OUTCOME = re.compile(
    rf"(?:(?:(?:Bug|Mob|Enemy) (?:Killed|Defeated):\s*|"
    rf"(?:You |Successfully )?(?:Killed|Defeated)(?: (?:Bug|Mob|Enemy))?:?\s+(?:an? )?)"
    rf"({_BUG})|({_BUG}) (?:was |has been )?(?:killed|defeated))"
    r"(?: (?:in |at |@ )([a-z ]{2,40})| \(([a-z ]{2,40})\))?[!.]?",
    re.I,
)


def kill_summary(body, state):
    match = _OUTCOME.fullmatch(body)
    if not match:
        return body
    bug = (match[1] or match[2]).title()
    field = match[3] or match[4]
    if not field and state.get("category") == "Gathering":
        task = state.get("task", "")
        if task.startswith("Gathering: "):
            field = task[11:].removesuffix(" (Polar Bear)").strip()
    return f"Bug Killed: {bug}" + (f" in {field}" if field else "")


def fingerprint(data):
    return hashlib.sha256(data).hexdigest()


def line_time(clock, anchor):
    # Log times are Windows local time. Pick the nearest day across midnight.
    wall = dt.datetime.combine(
        dt.date.fromtimestamp(anchor), dt.time.fromisoformat(clock)
    )
    return min(
        (int((wall + dt.timedelta(days=d)).timestamp()) for d in (0, -1, 1)),
        key=lambda t: abs(t - anchor),
    )


class Reader:
    def __init__(self, db, slot, folder):
        self.db, self.slot = db, slot
        self.folder = Path(folder).resolve()
        self.key = fingerprint(str(self.folder).casefold().encode())
        with db:
            db.execute(
                "INSERT OR IGNORE INTO accounts(id,name) VALUES(?,?)", (slot, slot)
            )
        self.file = None
        self.check = 0

    def offline(self):
        """Freeze the last confirmed sample on process exit without inventing uptime."""
        with self.db:
            row = self.db.execute(
                "SELECT state,status FROM rev_sources WHERE account=? AND folder=?",
                (self.slot, self.key),
            ).fetchone()
            if not row or row[1] == "Revolution closed":
                return
            st = json.loads(row[0])
            if st.get("running"):
                st.update(running=False, task="Stopped", label="Stopped")
                self.save_metrics(st)
                self.save_session(st)
            self.write(st, "Revolution closed")

    def poll(self, now=None):
        now = int(time.time()) if now is None else now
        row = self.db.execute(
            "SELECT folder,state,status FROM rev_sources WHERE account=?", (self.slot,)
        ).fetchone()
        st = json.loads(row[1]) if row and row[0] == self.key else {}
        try:
            if now >= self.check or self.file is None:
                files = sorted(
                    (
                        (p.stat().st_mtime, p)
                        for p in self.folder.glob("*.log")
                        if p.is_file()
                    ),
                    reverse=True,
                )
                if not files:
                    return self.status(row, st, "Waiting for a .log file")
                if len(files) > 1 and files[1][0] > now - 10:
                    self.file = None
                    return self.status(row, st, "Multiple active logs · check folder")
                self.file = files[0][1]
                self.check = now + 4
            with self.file.open("rb") as f:
                stat = self.file.stat()
                identity = fingerprint(f"{self.file.name}:{stat.st_ino}".encode())
                pos = st.get("offset", 0)
                f.seek(max(0, pos - 96))
                if (
                    identity != st.get("file")
                    or stat.st_size < pos
                    or fingerprint(f.read(min(pos, 96))) != st.get("tail")
                ):
                    pos = max(0, stat.st_size - 8 * 1024 * 1024)
                    if pos:
                        f.seek(pos)
                        f.readline(65536)
                        pos = f.tell()
                    st = dict(file=identity)
                f.seek(pos)
                chunk = f.read(512 * 1024)
                length = chunk.rfind(b"\n") + 1
                if not length:
                    if len(chunk) == 512 * 1024:
                        length = len(chunk)
                    else:
                        return self.status(
                            row, st, st.get("label", "Waiting for Revolution")
                        )
                pos += length
                f.seek(max(0, pos - 96))
                st.update(offset=pos, tail=fingerprint(f.read(min(pos, 96))))
        except OSError:
            self.file = None
            return self.status(row, st, "Cannot read logs · check access")
        records = []
        for raw in chunk[:length].decode("utf-8-sig", "replace").splitlines():
            line = raw.strip()
            m = LINE.match(line)
            if m and int(m[1][:2]) < 24:
                records.append(m.groups())
            elif BALLOON.fullmatch(line):
                records.append((None, None, line))
        anchor = st.get("last")
        if anchor is None or int(stat.st_mtime) - anchor > 43200:
            # Work back from the newest timestamp before replaying the first block.
            anchor = min(now, int(stat.st_mtime))
            for clock, _, _ in reversed(records):
                if clock:
                    anchor = line_time(clock, anchor)
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            if not self.active():
                return
            if not row or row[0] != self.key or not st.get("last"):
                self.clear()
            from monitor import observe as record_live, pollen_percent

            for clock, level, body in records:
                t = line_time(clock, anchor) if clock else anchor
                if t > now + 10 or t < anchor - 1:
                    continue
                anchor = max(t, anchor)
                if clock and st.get("last", 0) > anchor:
                    continue
                # Scheduler dumps are internal diagnostics, not gameplay events.
                if body.startswith("Macro stall") and any(
                    marker in body for marker in ("phase=", "slot_pool", "stack=[")
                ):
                    continue
                # A cursor timestamp is not proof of macro activity. Idle debug
                # output must not move the session clock or refresh its heartbeat.
                if len(body) <= 220 and not PRIVATE.search(body):
                    if "%" in body and NECTAR_LINE.match(body):
                        levels = nectar_levels(body)
                        if levels:
                            self.db.executemany(SAVE_NECTAR, [
                                (self.slot, anchor // 60, name, anchor, value, "Revolution log")
                                for name, value in levels.items()
                            ])
                            self.db.execute(TRIM_NECTAR, (self.slot, now // 60 - 2880))
                    body = kill_summary(body, st)
                if clock and (
                    pollen_percent(body) is not None
                    or ": stack " in body
                    or body.startswith(
                        (
                            "Balloon Honey:",
                            "Starting Macro",
                            "Macro Stopped",
                            "Macro Paused",
                            "Macro Resumed",
                            "Gathering:",
                            "Gathering Finished",
                            "Walk:",
                            "Key Press:",
                            "Detected Honey:",
                            "Converting ",
                            "Finished Converting",
                            "Travelling To:",
                            "Returning To Hives",
                            "Exiting Field",
                            "Killing Bug:",
                            "Bug Killed:",
                            "Harvested:",
                            "Planted:",
                            "Collected From:",
                            "Resetting Character:",
                            "Disconnection Detected",
                            "Game Loaded",
                            "Opening Roblox",
                            "Out of Field",
                            "Field Drift",
                            "Macro stall",
                        )
                    )
                ):
                    if st.get("running"):
                        self.advance(st, anchor)
                self.observe(st, anchor, level, body)
                record_live(self, st, anchor, body)
            if st.get("running") and now >= st.get("trim", 0):
                self.db.execute(
                    "DELETE FROM live_samples WHERE account=? AND ts<?",
                    (self.slot, now - 3600),
                )
                st["trim"] = now + 60
            if st.get("id"):
                self.save_metrics(st)
                self.save_session(st)
            label = st.get("task", "No supported events yet")
            if st.get("running") and "balance" not in st:
                label += " · awaiting honey"
            st["label"] = label
            self.write(st, label)

    def active(self):
        return self.db.execute(
            "SELECT 1 FROM accounts WHERE id=? AND active=1", (self.slot,)
        ).fetchone()

    def clear(self):
        for table in ("metrics", "honey_frames"):
            self.db.execute(f"DELETE FROM {table} WHERE account=?", (self.slot,))

    def write(self, st, label):
        self.db.execute(
            "INSERT OR REPLACE INTO rev_sources VALUES(?,?,?,?)",
            (self.slot, self.key, json.dumps(st), label),
        )

    def status(self, row, st, label):
        if row and row[0] == self.key and row[2] == label:
            return
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            if self.active():
                if not row or row[0] != self.key:
                    self.clear()
                self.write(st, label)

    def advance(self, s, t):
        delta = t - s.get("last", t)
        if s.get("running") and 0 < delta <= 90:
            s["uptime"] += delta
            self.add(s, s["category"], delta)
        s["last"] = t

    def save_session(self, s):
        self.db.execute(
            "INSERT OR REPLACE INTO rev_sessions VALUES(?,?,?,?)",
            (self.slot, s["id"], s["uptime"], json.dumps(s["totals"])),
        )

    def begin(self, s, t):
        if s.get("id"):
            self.save_session(s)
        self.clear()
        keep = {k: s[k] for k in ("file", "tail", "offset") if k in s}
        s.clear()
        s.update(
            keep,
            id=uuid.uuid4().hex,
            uptime=0,
            last=t,
            task="Starting",
            category="Other",
            running=True,
            totals={},
        )
        self.event(s, t, "Begin: Macro")

    def save_metrics(self, s):
        vals = {
            k: s[k] for k in ("balance", "session", "hph", "uptime", "task") if k in s
        }
        vals["clock"] = [s["uptime"], s["running"]]
        self.db.executemany(
            "INSERT OR REPLACE INTO metrics VALUES(?,?,?,?)",
            [(self.slot, k, json.dumps(v), s["last"]) for k, v in vals.items()],
        )

    def add(self, s, key, n=1):
        s["totals"][key] = s["totals"].get(key, 0) + n

    def event(self, s, t, summary, kind="Status update"):
        cur = self.db.execute(
            """INSERT INTO events(account,ts,received,summary,kind,raw,hph,session,uptime)
             VALUES(?,?,?,?,?,?,?,?,?)""",
            (
                self.slot,
                t,
                t,
                summary,
                kind,
                json.dumps(
                    {
                        "content": summary,
                        "source": "Revolution",
                        "balance_at": s.get("balance_at"),
                    }
                ),
                s.get("hph") if summary == "Honey reading" else None,
                s.get("session"),
                s.get("uptime"),
            ),
        )
        return cur.lastrowid

    def honey(self, s, t, value):
        if not s.get("running") or value <= 0:
            return
        prev = s.get("balance", value)
        if value < prev or value > prev * 1.1:
            # Reject isolated OCR spikes. A confirmed discontinuity resets the
            # baseline without crediting a windfall or reporting negative HPH.
            if abs(value - s.get("suspect", 0)) > value * 0.01:
                s["suspect"] = value
                return
            prev = value
        s.pop("suspect", None)
        s["balance_at"] = t
        s["balance"] = value
        s["session"] = s.get("session", 0) + max(0, value - prev)
        s.setdefault("base_time", s["uptime"])
        elapsed = s["uptime"] - s["base_time"]
        if elapsed >= 60:
            s["hph"] = round(s["session"] * 3600 / elapsed)
        if t - s.get("sample", 0) >= 60:
            s["sample"] = t
            self.event(s, t, "Honey reading")

    def error(self, s, t, text):
        # Classify locally. Never send arbitrary Revolution log lines to the UI.
        topic = next(
            (
                name
                for name, pattern in (
                    ("Connection", r"disconnect|timeout|http|network|socket"),
                    ("Roblox window", r"roblox|window"),
                    ("Screen capture", r"capture|screenshot|ocr"),
                    ("Movement", r"movement|pathfind|walk"),
                    ("File access", r"file|permission|directory"),
                )
                if re.search(pattern, text, re.I)
            ),
            "Revolution",
        )
        signature = fingerprint(re.sub(r"\d+", "#", text.lower()).encode())
        recent = s["errors"] = {
            k: v for k, v in s.get("errors", {}).items() if t - v[1] < 300
        }
        if signature in recent:
            row, first, count = recent[signature]
            count += 1
            summary = (
                f"Error: {topic} · {count} occurrences. Check Revolution’s local log."
            )
            updated = self.db.execute(
                """UPDATE events SET summary=?,raw=json_set(raw,
                '$.content',?,'$.occurrences',?,'$.last_seen',?)
                WHERE account=? AND id=? AND ts=? AND kind='Revolution'""",
                (summary, summary, count, t, self.slot, row, first),
            )
            if updated.rowcount:
                recent[signature][2] = count
                return
        if len(recent) >= 64:
            recent.pop(next(iter(recent)))
        row = self.event(
            s, t, f"Error: {topic} · Check Revolution’s local log.", "Revolution"
        )
        recent[signature] = [row, t, 1]

    def observe(self, s, t, level, b):
        if b == "Starting Macro":
            if s.get("task") == "Paused":
                b = "Macro Resumed"
            else:
                self.begin(s, t)
                return
        honey = re.match(r"Detected Honey: ([\d,]{1,26})(?:\s|$)", b)
        # Only accept explicitly named game pickups, never arbitrary token strings.
        pickup = PICKUP.fullmatch(b)
        if pickup and s.get("running"):
            from gathering import pickup_name, token_group

            name = pickup_name(pickup[1])
            amount = (pickup[2] or "1").replace(",", "")
            if token_group(name) and amount.isdecimal() and 0 < int(amount) < 10**9:
                summary = f"Token Collected: {name.title()} ×{int(amount)}"
                if pickup[3]:
                    summary += " · Total: " + pickup[3].replace(",", "").upper()
                self.event(s, t, summary, "Revolution")
            return
        if len(b) > 220 or PRIVATE.search(b):
            return
        if not s.get("id") and (
            honey
            or b.startswith(
                (
                    "Gathering: ",
                    "Converting ",
                    "Travelling To: ",
                    "Macro Resumed",
                    "Gather Pattern:",
                    "Gathering Pattern:",
                    "Pattern:",
                    "Movement Profile:",
                    "AI Gather:",
                )
            )
        ):
            self.begin(s, t)
        if not s.get("id") or s["task"] == "Stopped":
            return
        if b in ("Macro Stopped", "Macro Paused"):
            if s["running"]:
                s["before"] = s["task"]
            s.update(running=False, task=b.split()[1], paused_at=t)
            s.pop("rate_base", None)
            self.event(s, t, "End: Macro" if b.endswith("Stopped") else b)
            return
        if b == "Macro Resumed":
            s.update(running=True, task=s.pop("before", "Running"), last=t)
            self.event(s, t, b)
            return
        if not s["running"]:
            # Ignore trailing movement and key events after a pause.
            if not (
                s["task"] == "Paused"
                and b.startswith("Gathering: ")
                and t - s.get("paused_at", 0) >= 2
            ):
                return
            s.update(running=True, task=s.pop("before", "Running"), last=t)
            self.event(s, t, "Macro Resumed (activity detected)")
        if honey:
            n = honey[1].replace(",", "")
            if n:
                self.honey(s, t, int(n))
            return
        amount = BALLOON.fullmatch(b)
        if amount:
            end = s.pop("balloon_end", None)
            if end is not None and 0 <= t - end <= 15 and "balloon_duration" in s:
                n = s.pop("balloon_duration")
                self.add(
                    s,
                    "balloon_honey",
                    float(amount[1].replace(",", ""))
                    * 1000 ** " KMBTQ".index(amount[2].upper() or " "),
                )
                self.event(
                    s,
                    t,
                    f"Converting: Balloon Refreshed\nTime: {n // 60:02}:{n % 60:02}\nBalloon Honey: {amount[1]}{amount[2]}",
                )
            return
        if b.startswith("Gathering: "):
            s.update(task=b, category="Gathering")
        elif b in ("Converting Balloon", "Converting Backpack"):
            s.update(task=b, category="Converting")
            if b.endswith("Balloon"):
                s["balloon"] = s["uptime"]
        elif b.startswith("Finished Converting"):
            if "balloon" in s:
                s.update(balloon_duration=s["uptime"] - s.pop("balloon"), balloon_end=t)
            s.update(task="Returning", category="Other")
        elif b.startswith(
            (
                "Travelling To:",
                "Gathering Finished",
                "Exiting Field",
                "Returning To Hives",
                "Game Loaded",
                "Opening Roblox",
            )
        ):
            s.update(task=b, category="Other")
            visit = re.match(
                r"Travelling To: (?:Planting|Harvesting) .+ Planter \((.+)\)", b
            )
            if visit:
                s["field"] = visit[1]
        elif b.startswith("Planted:"):
            field = s.pop("field", None)
            if field and "(" not in b:
                b += f" ({field})"
        elif b.startswith(("Planting:", "Harvesting:")):
            s.update(task=b, category="planter_time")
        elif b.startswith("Planter growth:"):
            m = re.search(r" in (.+) read \d+%", b)
            if m:
                s["field"] = m[1]
                if s.get("last_growth") != b:
                    self.event(s, t, b, "Revolution")
                    s["last_growth"] = b
            return
        elif b.startswith("Harvested:"):
            self.add(s, "Total Planters")
            field = s.pop("field", None)
            if field and "(" not in b:
                b += f" ({field})"
        elif b.startswith("Killing Bug:"):
            s.update(task=b, category="combat")
        elif b.startswith("Bug Killed:"):
            self.add(
                s,
                "Total Vic Kills"
                if "Vicious" in b
                else "Total Boss Kills"
                if "Mondo" in b
                else "Total Bug Kills",
            )
        elif "Quest Completed:" in b:
            self.add(s, "Quests Done")
            b = "Starting: Quest: " + b
        elif b.startswith("Collected From:"):
            b = b.replace("Collected From:", "Collected:", 1)
        elif b.startswith("Disconnection Detected"):
            self.add(s, "Disconnects")
            b = "Disconnected: Reconnecting"
            s.update(task="Reconnecting", category="Other")
        elif b.startswith(
            (
                "Resetting Character:",
                "Macro stall",
                "Full Bag Detected",
                "Out of Field",
                "Field Drift",
                "Off Field",
                "Returned to Field",
                "Drift Detected",
                "Relay Connected",
                "Relay Disconnected",
                "Tad Sync:",
                "Gather Pattern:",
                "Gathering Pattern:",
                "Movement Profile:",
                "AI Gather:",
                "Pattern:",
            )
        ):
            if b.startswith("Resetting Character:"):
                s.update(task="Resetting", category="Other")
        elif level == "ERROR":
            self.error(s, t, b)
            return
        elif not b.startswith(("Quest Received:", "Planted:", "You Died!")):
            return
        self.event(s, t, b, "Revolution")
