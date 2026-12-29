import os
import time
import sqlite3
import json
import tempfile
import unittest
import asyncio
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
import main, storage
from revolution import Reader


class Logs(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.dbpath = self.root / "test.db"
        asyncio.run(storage.initialize(self.dbpath))
        self.db = sqlite3.connect(self.dbpath)
        self.addCleanup(self.db.close)
        for mod, key, value in [
            (main, "DB", self.dbpath),
            (main, "DATA", self.root),
            (main, "PASSWORD", ""),
            (main, "DEMO", False),
        ]:
            self.enterContext(patch.object(mod, key, value))
        self.now = int(time.time())
        self.folder = self.root / "main"
        self.folder.mkdir()
        self.reader = Reader(self.db, "Main", self.folder)
        self.log = self.folder / "main.log"

    def line(self, t, b):
        stamp = time.strftime("[%H:%M:%S]", time.localtime(t))
        level = "DEBUG" if b.startswith("Detected") else "INFO"
        return f"{stamp} {level}: {b}\r\n"

    def feed(self, items):
        with self.log.open("a", encoding="utf8", newline="") as f:
            for offset, b in items:
                f.write(self.line(self.now + offset, b))
        self.reader.poll(self.now)

    def values(self, slot="Main"):
        return {
            k: json.loads(v)
            for k, v in self.db.execute(
                "select name,value from metrics where account=?", (slot,)
            )
        }

    def test_explicit_nectar_measurements(self):
        self.feed([
            (-180, "Starting Macro"),
            (-150, "Detected Comforting Nectar: 46%"),
            (-30, "Nectars: Comforting: 68% | Motivating: 71%"),
            (-10, "Nectar Goals: Comforting: 100%"),
            (-5, "Planter growth: Tacky in Pine Tree read 85%"),
        ])
        self.assertEqual(self.db.execute(
            "SELECT name,value FROM nectar_samples ORDER BY ts,name"
        ).fetchall(), [("Comforting",46), ("Comforting",68), ("Motivating",71)])

    def test_scheduler_dump_filtered_but_real_stalls_remain(self):
        dump = "Macro stall (phase=task_route task=dispenser-wealth-clock age=23s); slot_pool free=2 in_flight=0"
        self.feed([(-20, "Starting Macro"), (-10, "Macro stall: reconnecting"), (0, dump)])
        self.assertEqual(self.values()["clock"], [10, True])
        with self.db:
            self.db.execute("INSERT INTO events(account,ts,received,summary,kind,raw) VALUES ('Main',?,?,?,'Revolution','{}')", (self.now,self.now,dump))
        asyncio.run(storage.initialize(self.dbpath))
        self.assertEqual(self.db.execute("SELECT count(*) FROM events WHERE summary=?", (dump,)).fetchone()[0],1)
        self.assertEqual(self.db.execute("SELECT summary FROM display_events WHERE summary LIKE 'Macro stall%'").fetchall(),[("Macro stall: reconnecting",)])

    def test_idle_log_noise_does_not_advance_clock(self):
        self.feed(
            [
                (-50, "Starting Macro"),
                (-49, "Detected Honey: 1000"),
                (-40, "Macro Paused"),
                (-39, "Key Press: W"),
                (-20, "Detected Honey: 1050"),
                (-5, "Waiting for actions"),
            ]
        )
        self.assertEqual(self.values()["clock"], [10, False])
        self.assertEqual(self.values()["balance"], 1000)
        self.feed(
            [
                (-4, "Macro Resumed"),
                (-2, "Macro Stopped"),
                (-1, "Detected Honey: 1100"),
                (0, "Walk: idle"),
            ]
        )
        self.assertEqual(self.values()["clock"], [12, False])
        self.assertEqual(self.values()["balance"], 1000)

    def test_closed_process_freezes_clock(self):
        self.feed(
            [
                (-45, "Starting Macro"),
                (-25, "Gathering: Pine Tree"),
                (-1, "Background check"),
            ]
        )
        self.assertEqual(self.values()["clock"], [20, True])
        self.reader.offline()
        self.reader.offline()
        self.assertEqual(self.values()["clock"], [20, False])
        self.db.execute("insert into workers values('Main',?)", (self.now,))
        self.db.commit()
        with TestClient(main.app) as c:
            self.assertFalse(
                c.get("/api/live-readings").json()["accounts"][0]["clock"][1]
            )
            self.assertEqual(
                self.db.execute("select count(*) from hud_demand").fetchone()[0], 0
            )
            self.assertFalse(
                c.get("/api/analytics?brief=true").json()["accounts"][0]["running"]
            )

    def test_pause_and_spike(self):
        self.feed(
            [
                (-200, "Starting Macro"),
                (-200, "Detected Honey: 100000"),
                (-170, "Detected Honey: 1"),
                (-140, "Detected Honey: 101000"),
                (-140, "Macro Paused"),
                (-90, "Detected Honey: 99"),
                (-60, "Macro Resumed"),
                (0, "Detected Honey: 102000"),
                (0, "Macro Stopped"),
                (0, "Detected Honey: 10"),
            ]
        )
        m = self.values()
        self.assertEqual(
            (m["balance"], m["hph"], m["session"], m["clock"]),
            (102000, 60000, 2000, [120, False]),
        )

    def test_restart_partial_and_rotation(self):
        self.feed([(-20, "Starting Macro")])
        with self.log.open("ab") as f:
            f.write(self.line(self.now - 5, "Gathering: Pine Tree").encode()[:-2])
        self.reader.poll()
        self.assertEqual(self.values()["task"], "Starting")
        with self.log.open("ab") as f:
            f.write(b"\r\n")
        self.reader = Reader(self.db, "Main", self.folder)
        self.reader.poll()
        self.reader.poll()
        self.assertEqual(
            self.db.execute("select count(*) from events").fetchone()[0], 2
        )
        self.log.write_text(self.line(self.now, "Macro Stopped"))
        self.reader.poll()
        self.assertFalse(self.values())
        self.log.rename(self.log.with_suffix(".old"))
        self.feed([(0, "Starting Macro"), (0, "Detected Honey: 10200")])
        self.assertEqual(self.values()["session"], 0)

    def test_four_desktops(self):
        for i, slot in enumerate(["Main", "Alt1", "Alt2", "Alt3"]):
            folder = self.root / slot.upper()
            folder.mkdir()
            (folder / "log.log").write_text(
                self.line(self.now, "Detected Honey: " + str(5000 + i))
            )
            Reader(self.db, slot, folder).poll()
        for i, slot in enumerate(["Main", "Alt1", "Alt2", "Alt3"]):
            self.assertEqual(self.values(slot)["balance"], 5000 + i)

    def test_events(self):
        self.feed(
            [
                (-90, "Starting Macro"),
                (-80, "Converting Balloon"),
                (-10, "Finished Converting Balloon"),
            ]
        )
        with self.log.open("a") as f:
            f.write(":honey: Balloon Honey: 128.5B\n")
        self.feed(
            [
                (-9, "Planter growth: Tacky in Pine Tree read 100%"),
                (-8, "Harvested: Tacky Planter"),
                (-5, "Disconnection Detected"),
                (-1, "Gathering: https://example.com/private"),
            ]
        )
        with TestClient(main.app) as c:
            r = c.get("/api/analytics?account=Main").json()
            self.assertEqual(r["recent_activity"][0]["honey"], 128500000000)
            self.assertEqual(r["overview"]["Disconnects"], 1)
            self.assertEqual(r["planters"]["by_field"], {"Pine Tree": 1})
            self.assertNotIn("private", json.dumps(r))
            self.assertEqual(c.post("/api/webhook").status_code, 410)
            self.assertEqual(c.post("/api/accounts/Main/macro/start").status_code, 404)

    def test_midnight_and_report(self):
        midnight = int(time.mktime((*time.localtime()[:3], 0, 0, 0, 0, 0, -1)))
        self.now = midnight
        self.feed(
            [
                (-120, "Starting Macro"),
                (-120, "Detected Honey: 1000"),
                (-60, "Detected Honey: 1050"),
                (0, "Detected Honey: 1100"),
            ]
        )
        self.assertEqual(self.values()["clock"], [120, True])
        with TestClient(main.app) as c:
            r = c.get("/api/reports").json()
            self.assertEqual(r["items"], [])
            self.assertEqual(
                c.get("/api/live-readings").json()["accounts"][0]["session"], 100
            )

    def test_reports_filter_old_generated_charts(self):
        self.feed([(-12, "Starting Macro")])
        for original, summary in [
            ("Dashboard.png", "Hourly honey report"),
            ("Revolution-original.png", "Revolution hourly report"),
        ]:
            row = self.db.execute(
                "INSERT INTO events(account,ts,received,summary,kind,raw) VALUES('Main',?,?,?,'Hourly report','{}')",
                (self.now, self.now, summary),
            )
            self.db.execute(
                "INSERT INTO images(event_id,account,ts,filename,original,kind) VALUES(?,'Main',?,?,?,'Hourly report')",
                (row.lastrowid, self.now, original, original),
            )
        self.db.commit()
        with TestClient(main.app) as c:
            reports = c.get("/api/reports?account=Main").json()["items"]
            self.assertEqual(len(reports), 1)
            self.assertIn("Revolution-original.png", reports[0]["url"])

    def test_error_burst_and_history(self):
        self.feed([(-120, "Starting Macro")])
        with self.log.open("a") as log:
            for n in range(12):
                log.write(
                    self.line(self.now - 60 + n, "Capture failure " + str(n)).replace(
                        "INFO:", "ERROR:"
                    )
                )
            log.write(
                self.line(self.now - 30, "Network timeout").replace("INFO:", "ERROR:")
            )
        self.reader.poll(self.now)
        messages = self.db.execute(
            "SELECT raw FROM events WHERE summary LIKE 'Error:%' ORDER BY id"
        ).fetchall()
        self.assertEqual(len(messages), 2)
        self.assertEqual(json.loads(messages[0][0])["occurrences"], 12)
        self.assertNotIn("Capture failure", messages[0][0])
        for _ in range(10):
            self.db.execute(
                "INSERT INTO events(account,ts,received,summary,kind,raw) VALUES('Main',?,?,'Error: Revolution reported an error. Check the local log.','Revolution','{}')",
                (self.now, self.now),
            )
        self.db.commit()
        with TestClient(main.app) as c:
            events = c.get("/api/events").json()["items"]
            self.assertEqual(
                sum("reported an error" in e["summary"] for e in events), 1
            )
            with patch("dashboard_api.connect", lambda _: storage.connect(self.dbpath)):
                self.assertEqual(len(c.get("/api/notifications").json()), 3)

    def test_stale_and_missing(self):
        self.reader.poll()
        self.feed([(-900, "Starting Macro"), (-850, "Detected Honey: 1000")])
        self.db.execute("insert into workers values('Main',?)", (self.now,))
        self.db.commit()
        with TestClient(main.app) as c:
            a = c.get("/api/analytics?brief=true").json()["accounts"][0]
            self.assertEqual(a["health"], "Stale")

    def test_ambiguous_folder(self):
        self.log.write_text(self.line(self.now, "Starting Macro"))
        (self.folder / "other.log").write_text(
            self.line(self.now, "Detected Honey: 50")
        )
        self.reader.poll()
        self.assertFalse(self.values())

    def test_hud(self):
        from PIL import Image, ImageDraw
        from hud import find_bars, valid_hud

        for y in (48, 105):
            im = Image.new("RGB", (800, 480), "#4cb859")
            self.assertIsNone(find_bars(im))
            d = ImageDraw.Draw(im)
            for x, word in [(107, "Honey"), (405, "Pollen")]:
                d.rectangle((x, y, x + 48, y + 23), fill="#c9c9c9")
                d.text((x + 1, y + 4), word, fill="#111111", font_size=14)
            self.assertIsNone(find_bars(im))
            d.text((160, y + 5), "747,843,100", fill="#ffda51", font_size=14)
            self.assertTrue(valid_hud(find_bars(im)))

    def test_bad_amount(self):
        self.feed(
            [
                (-10, "Starting Macro"),
                (-9, "Converting Balloon"),
                (-1, "Finished Converting Balloon"),
                (0, "Balloon Honey: ,,,B"),
            ]
        )
        self.assertEqual(self.values()["clock"], [10, True])


if __name__ == "__main__":
    unittest.main()
