import asyncio
import io
import json
import os
import sqlite3
import tempfile
import time
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

import httpx
from fastapi import FastAPI
from fastapi.testclient import TestClient
from PIL import Image

import revo_reports as rr
from dashboard_api import install_routes
from revolution import Reader
from storage import analytics, connect, initialize


class GatheringTests(unittest.TestCase):
    def setUp(self):
        temp = self.enterContext(tempfile.TemporaryDirectory())
        self.root = Path(temp)
        self.path = self.root / "dashboard.sqlite3"
        asyncio.run(initialize(self.path))
        self.db = sqlite3.connect(self.path)
        self.addCleanup(self.db.close)
        self.reader = Reader(self.db, "Main", self.root)
        self.now = int(time.time())
        app = FastAPI()
        install_routes(app, self.path, self.root, lambda: None, None)
        self.client = self.enterContext(TestClient(app))

    def feed(self, *items):
        with (self.root / "run.log").open("a") as f:
            for offset, msg in items:
                f.write(
                    time.strftime("[%H:%M:%S]", time.localtime(self.now + offset))
                    + " INFO: "
                    + msg
                    + "\n"
                )
        self.reader.poll(self.now)
        res = self.client.get("/api/gathering/Main")
        self.assertEqual(res.status_code, 200)
        return res.json()

    def test_activity(self):
        data = self.feed(
            (-70, "Starting Macro"),
            (-61, "Bug Killed: Beetle"),
            (-57, "Bug Killed: Mantis in Pine Tree Field"),
            (-54, "Polar Bear Quest Completed: Picnic"),
            (-45, "Token Collected: Strawberry x4"),
            (-43, "Collected Token: Focus"),
            (-42, "Token Collected: secret"),
        )["activity"]
        self.assertEqual(
            data["fields"],
            {"Pine Tree": {"Mantis": 1}, "No field recorded": {"Beetle": 1}},
        )
        self.assertEqual(data["quests"], {"Polar Bear": {"Picnic": 1}})
        self.assertEqual(
            data["tokens"], {"Fruits": {"Strawberry": 4}, "Buffs": {"Focus": 1}}
        )

    def test_incidental_kills(self):
        data = self.feed(
            (-70, "Starting Macro"),
            (-60, "Gathering: Pine Tree Field"),
            (-59, "Defeated a Mantis!"),
            (-58, "Bug Killed: Mantis"),
            (-57, "Killed: Ladybug in Strawberry Field"),
            (-56, "Killing Bug: Spider"),
            (-55, "No Bugs Detected"),
            (-54, "Travelling To: Kill Spider"),
            (-53, "Werewolf defeated"),
            (-52, "Macro Paused"),
            (-51, "Killed Mantis"),
        )["activity"]
        self.assertEqual(data["fields"], {
            "Pine Tree": {"Mantis": 2},
            "Strawberry": {"Ladybug": 1},
            "No field recorded": {"Werewolf": 1},
        })
        totals = self.db.execute("SELECT totals FROM rev_sessions").fetchone()[0]
        self.assertEqual(json.loads(totals)["Total Bug Kills"], 4)

    def test_kills_before_history_limit(self):
        self.feed((-100, "Starting Macro"), (-90, "Bug Killed: Mantis"))
        with self.db:
            self.db.executemany(
                """INSERT INTO events(account,ts,received,summary,kind,raw)
                   VALUES('Main',?,?,'Honey reading','Revolution','{}')""",
                [(self.now - 40, self.now)] * 20000,
            )
        data = self.client.get("/api/gathering/Main").json()
        self.assertTrue(data["limited"])
        self.assertEqual(data["activity"]["bugs"], {"Mantis": {"No field recorded": 1}})

    def test_run_pickups(self):
        result = self.feed(
            (-80, "Starting Macro"),
            (-76, "Token Collected: Strawberry x4"),
            (-70, "Gathering: Pine Tree"),
            (-67, "Token Collected: Blueberry x30"),
            (-65, "Picked Up: Blueberries +30 (Total: 326.5K)"),
            (-64, "Token Collected: Sunflower Seed ×16"),
            (-63, "Collected Item: Snowflake +8 | Total: 2,500"),
            (-62, "Collected Token: Focus"),
            (-61, "Token Collected: secret x99"),
            (-60, "Gathering Finished"),
            (-57, "Token Collected: Blueberry x3"),
            (-54, "Converting Backpack"),
            (-53, "Token Collected: Ticket x7"),
            (-50, "Gathering: Pine Tree"),
            (-47, "Item Gain: Blueberry +3 Total: 326503"),
            (-46, "Token Collected: blueberry"),
            (-45, "Collected Tokens: Tickets x1"),
            (-44, "Macro Stopped"),
            (-42, "Token Collected: Ticket x5"),
        )
        last, first = result["runs"]
        self.assertEqual(first["items"], {
            "blueberry": {"gain": 60, "total": "326.5K"},
            "sunflower seed": {"gain": 16, "total": None},
            "snowflake": {"gain": 8, "total": "2500"},
        })
        self.assertEqual(last["items"], {
            "blueberry": {"gain": 4, "total": None},
            "ticket": {"gain": 1, "total": None},
        })
        self.assertEqual(result["activity"]["tokens"]["Fruits"]["Blueberry"], 67)

    def test_pickups_outlive_timeline(self):
        result = self.feed(
            (-99, "Starting Macro"), (-98, "Gathering: Bamboo"),
            *((i, "Picked Up Token: Royal Jelly") for i in range(-90, -10)),
            (-8, "Gathering: Clover"),
        )
        empty, earlier = result["runs"]
        self.assertFalse(empty["items"])
        self.assertEqual(earlier["items"]["royal jelly"]["gain"], 80)

    def test_live_stops_scrolling(self):
        self.feed(
            (-45, "Starting Macro"),
            (-35, "Detected Honey: 1000"),
            (-24, "Macro Stopped"),
            (-1, "Idle"),
        )
        feed = self.client.get("/api/monitor/Main").json()
        self.assertEqual(feed["state"], "Inactive")
        self.assertEqual(feed["now"], self.now - 24)
        self.assertEqual(
            self.db.execute("select count(*) from hud_demand").fetchone()[0], 0
        )
        self.assertIsNone(feed["frame"])

    def test_live_readings(self):
        self.feed(
            (-31, "Starting Macro"),
            (-30, "Detected Honey: 100000"),
            (-29, "Gathering: Pine Tree"),
            (-20, "Detected Honey: 101000"),
            (-19, "Pollen: 40%"),
            (-18, "Pop Star: stack 1 -> 2"),
        )
        series = self.client.get("/api/monitor/Main").json()["series"]
        self.assertEqual(series["honey"][0][1], 100)
        self.assertEqual(series["pollen"][0][1], 40)
        self.assertEqual(series["popstar"][0][1], 2)

    def test_pollen_sources(self):
        from live_capture import record_meter
        from hud import find_bars
        from PIL import ImageDraw

        self.feed(
            (-200, "Starting Macro"),
            (-170, "Backpack Fill: 0 %"),
            (-150, "Detected Pollen: 1,500 / 3,000"),
            (-135, "Backpack: 1/0"),
            (-130, "Pollen: 101%"),
            (-125, "Pollen: 55"),
            (-1, "Gathering: Pine Tree"),
        )
        image = Image.new("RGB", (800, 480), "#4cb859")
        d = ImageDraw.Draw(image)
        for x, word in [(107, "Honey"), (405, "Pollen")]:
            d.rectangle((x, 48, x + 293, 71), fill="#adadad")
            d.text((x + 1, 52), word, fill="#111111", font_size=14)
        d.text((170, 53), "747,843,100", fill="#ffda51", font_size=14)
        for offset, width in [(-140, 50), (-50, 0), (-40, 111), (-30, 222)]:
            d.rectangle((463, 48, 684, 71), fill="#575757")
            if width:
                d.rectangle((463, 48, 462 + width, 71), fill="#44bb33")
            d.text((470, 52), "1,500 / 3,000", fill="white", font_size=14)
            record_meter(self.db, "Main", self.now + offset, find_bars(image))
        d.rectangle((500, 48, 540, 71), fill="#575757")
        record_meter(self.db, "Main", self.now - 20, find_bars(image))
        self.db.commit()
        readings = self.client.get("/api/monitor/Main").json()["series"]["pollen"]
        self.assertEqual([r[1] for r in readings], [0, 50, 0, 50, 100])
        self.assertEqual(readings[-1][2], "Meter estimate")

    def test_default_pause_and_quest(self):
        out = self.feed(
            (-210, "Starting Macro"),
            (-208, "Detected Honey: 200000"),
            (-202, "Travelling To: Pine Tree Field"),
            (-200, "Gathering: Pine Tree"),
            (-170, "Macro Paused"),
            (-130, "Macro Resumed"),
            (-100, "Exiting Field"),
            (-90, "Converting Balloon"),
            (-82, "Detected Honey: 202000"),
            (-80, "Finished Converting Balloon"),
            (-79, "Travelling To: Collect Pollen In Rose (Polar Bear)"),
            (-71, "Gathering: Rose"),
            (-60, "Gathering Finished"),
            (-45, "Travelling To: Bamboo Field"),
            (-41, "Gathering: Clover"),
            (-20, "Resetting Character: Attempt 1"),
        )
        last, quest, normal = out["runs"]
        self.assertEqual(
            (normal["profile"], normal["flags"], normal["gather"], normal["gain"]),
            ("Kettle", [], 60, 2000),
        )
        self.assertEqual(
            (quest["purpose"], quest["profile"]), ("Polar Bear", "Unspecified")
        )
        self.assertEqual(last["flags"], ["Expected Bamboo", "Resetting Character"])
        url = "/api/gathering/Main/" + str(quest["id"])
        self.assertEqual(
            self.client.put(url, json={"profile": "AI - Polar Bear"}).status_code, 200
        )
        self.assertEqual(
            self.client.get("/api/gathering/Main").json()["runs"][1]["profile"],
            "AI - Polar Bear",
        )
        self.assertEqual(
            self.client.put(
                url.replace("Main", "Alt1"), json={"profile": "Kettle"}
            ).status_code,
            404,
        )
        self.assertEqual(self.client.put(url, json={"profile": ""}).status_code, 200)
        self.assertEqual(
            self.client.get("/api/gathering/Main").json()["runs"][1]["profile"],
            "Unspecified",
        )

    def test_signals_and_planters(self):
        out = self.feed(
            (-31, "Starting Macro"),
            (-30, "Relay Connected"),
            (-29, "Tad Sync: Waiting"),
            (-28, "Travelling To: Planting Tacky Planter (Sunflower)"),
            (-26, "Planted: Tacky Planter"),
            (-22, "Planter growth: Tacky in Sunflower read 55%"),
            (-16, "Gathering: Pepper"),
            (-15, "Movement Profile: Red hive"),
            (-10, "Off Field"),
            (-8, "Macro Stopped"),
        )
        self.assertEqual(out["relay"]["text"], "Relay Connected")
        self.assertIn("Sunflower", out["planters"][1]["text"])
        self.assertEqual(out["runs"][0]["flags"], ["Drift reported"])
        self.assertEqual(out["runs"][0]["profile"], "AI · Red hive")
        self.assertFalse(out["runs"][0]["live"])

    def test_stale_cycle_is_not_zero_honey(self):
        out = self.feed(
            (-310, "Starting Macro"),
            (-305, "Detected Honey: 250000"),
            (-300, "Gathering: Pine Tree"),
            (-230, "Gathering Finished"),
            (-180, "Converting Balloon"),
            (-115, "Finished Converting Balloon"),
            (-100, "Travelling To: Pine Tree Field"),
        )
        run = out["runs"][0]
        self.assertFalse(run["verified"])
        self.assertIsNone(run["gain"])

    def test_invalid_readings(self):
        report = rr.parse(
            [
                {
                    "title": "Hourly Report",
                    "fields": [
                        {
                            "name": "Buffs",
                            "value": "Wealth Clock: 6x\nMondo Blessing: 0x\nBubble Bloat: -1x\nComforting: 110%",
                        }
                    ],
                }
            ]
        )
        self.assertEqual(report["buffs"], {"mondo": 0})
        self.assertFalse(report["nectars"])
        self.assertIsNone(rr.parse([{"title": "Other"}]))

    def test_discord(self):
        async def check():
            im = io.BytesIO()
            Image.new("RGB", (256, 256), "black").save(im, format="PNG")
            requests = []

            def handler(req):
                requests.append(req)
                if req.url.host == "discord.com":
                    self.assertEqual(req.headers.get("Authorization"), "Bot fake")
                    return httpx.Response(
                        200,
                        json=[
                            {
                                "webhook_id": "123",
                                "id": "321",
                                "timestamp": datetime.now(timezone.utc).isoformat(),
                                "embeds": [
                                    {
                                        "title": "[20:00:00] Hourly Report",
                                        "fields": [
                                            {
                                                "name": "Hourly",
                                                "value": "<:honey:9> **Honey Earned:** 1.21T",
                                            },
                                            {
                                                "name": "Buffs",
                                                "value": "Wealth Clock: 5x\nBubble Bloat: 5.77x",
                                            },
                                            {
                                                "name": "Nectar",
                                                "value": "Comforting: 56%",
                                            },
                                            {"name": "Planters", "value": "Tacky: 20%"},
                                        ],
                                    }
                                ],
                                "attachments": [
                                    {
                                        "url": "https://other.invalid/attachments/skip.png"
                                    },
                                    {
                                        "url": "https://cdn.discordapp.com/attachments/1/chart.png"
                                    },
                                ],
                            }
                        ],
                    )
                self.assertEqual(req.url.host, "cdn.discordapp.com")
                self.assertNotIn("Authorization", req.headers)
                return httpx.Response(200, content=im.getvalue())

            db = await connect(self.path)
            try:
                async with httpx.AsyncClient(
                    transport=httpx.MockTransport(handler)
                ) as client:
                    for _ in range(2):
                        await rr.sync(db, client, self.root, "Main", "1234", "fake")
                self.assertEqual(len(requests), 3)
                self.assertEqual(requests[-1].url.params["after"], "321")
                data = await analytics(db, "Main", "24h", False)
                self.assertEqual(data["effects"][0]["buffs"]["clock"], 5)
                self.assertEqual(data["nectars"]["Comforting"], 56)
                self.assertEqual(len(data["reports"]), 1)
                images = list((self.root / "uploads" / "Main").glob("*.png"))
                self.assertEqual(len(images), 1)
                self.assertEqual(images[0].read_bytes(), im.getvalue())
            finally:
                await db.close()

        with patch.dict(os.environ, {"REVO_WEBHOOK_ID_MAIN": ""}):
            asyncio.run(check())
        report = self.client.get("/api/gathering/Main").json()["reports"][0]
        self.assertEqual(report["earned"], 1210000000000)
        self.assertEqual(report["planters"]["Tacky"], 20)

    def test_private_main_only(self):
        private = dict(token="private", channel="123", bot="456", guild="789")
        with (
            patch.object(rr, "private_main", return_value=private),
            patch.dict(
                os.environ,
                {
                    "REVO_CHANNEL_ALT1": "222",
                    "REVO_REPORT_TOKEN": "other",
                    "REVO_WEBHOOK_ID_MAIN": "",
                },
            ),
        ):
            self.assertEqual(rr.channel_for("Main"), "123")
            self.assertEqual(rr.token_for("Main"), "private")
            self.assertEqual(rr.channel_for("Alt1"), "222")
            self.assertEqual(rr.token_for("Alt1"), "other")

            async def check():
                db = await connect(self.path)
                try:
                    for who in ("000", "456"):
                        await rr.ingest(
                            db,
                            None,
                            self.root,
                            "Main",
                            dict(
                                id=who,
                                author=dict(id=who, bot=True),
                                timestamp=datetime.now(timezone.utc).isoformat(),
                                embeds=[dict(title="Hourly Report")],
                            ),
                        )
                    self.assertEqual(
                        [
                            r[0]
                            for r in await db.execute_fetchall(
                                "SELECT message FROM rev_reports"
                            )
                        ],
                        ["456"],
                    )
                finally:
                    await db.close()

            asyncio.run(check())
