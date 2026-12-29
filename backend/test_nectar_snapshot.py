import json
import unittest

import aiosqlite
from PIL import Image, ImageDraw
from nectar_snapshot import snapshot
from planter_view import studio_crop
from revo_reports import parse
from storage import SCHEMA, insert_event
from revo_reports import SCHEMA as REPORTS


class NectarTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.db = await aiosqlite.connect(":memory:")
        self.addAsyncCleanup(self.db.close)
        self.db.row_factory = aiosqlite.Row
        await self.db.executescript(SCHEMA + REPORTS)

    async def test_snapshot_boundaries(self):
        db = self.db
        await db.executescript("""
          INSERT INTO metrics VALUES ('Alt1','Refreshing','77',106);
          INSERT INTO events(account,ts,summary,kind,received,raw) VALUES
            ('Main',70,'Planted: Tacky Planter (Sunflower)','Revolution',70,'{}'),
            ('Main',82,'Planter growth: Tacky in Sunflower read 25% (checked)','Revolution',82,'{}'),
            ('Main',88,'Planted: Petal Planter (Dandelion)','Revolution',88,'{}'),
            ('Main',92,'Harvested: Petal Planter','Revolution',92,'{}'),
            ('Main',110,'Harvested: Tacky Planter','Revolution',110,'{}'),
            ('Main',110,'Planted: Tacky Planter (Bamboo)','Revolution',110,'{}');
        """)
        await db.execute(
            "INSERT INTO rev_reports VALUES ('Main','a',100,?)",
            (json.dumps(dict(nectars=dict(Comforting=42), planters=dict(Tacky=56))),),
        )
        result = await snapshot(db, "Main", 109)
        self.assertEqual([s["value"] for s in result["samples"]], [42])
        self.assertEqual(result["events"][-1]["field"], "Sunflower")
        self.assertEqual(result["events"][1]["progress"], 25)
        self.assertEqual(result["events"][-1]["progress"], 56)
        self.assertEqual((await snapshot(db, "Alt1", 109))["events"], [])
        recent = (await snapshot(db, "Main", 111))["events"][-2:]
        self.assertEqual(
            [(e["action"], e["field"]) for e in recent],
            [("Harvested", "Sunflower"), ("Planted", "Bamboo")],
        )
        self.assertIsNone(recent[-1]["progress"])

    async def test_partial_and_absent_levels(self):
        db = self.db
        await db.execute(
            "INSERT INTO rev_reports VALUES ('Main','b',100,?)",
            (
                json.dumps(
                    dict(
                        nectars=dict(
                            Satisfying=0,
                            Comforting=68,
                            Motivating=101,
                            Refreshing=False,
                        )
                    )
                ),
            ),
        )
        await db.execute("INSERT INTO metrics VALUES ('Main','Comforting','70',114)")
        await db.execute(
            "INSERT INTO hourly(account,end,payload) VALUES ('Main',120,?)",
            (
                json.dumps(
                    dict(planters=[dict(name="Petal", field="Pineapple", harvest=350)])
                ),
            ),
        )
        result = await snapshot(db, "Main", 125)
        self.assertEqual(
            [(s["name"], s["ts"], s["value"]) for s in result["samples"]],
            [("Satisfying", 100, 0), ("Comforting", 100, 68), ("Comforting", 114, 70)],
        )
        self.assertEqual(result["events"][0]["harvest"], 350)
        self.assertEqual(
            await snapshot(db, "Main", 200000), dict(now=200000, samples=[], events=[])
        )

    async def test_preserve_telemetry_history(self):
        for ts, value in [(120, 20), (148, 30), (124, 10), (201, 0)]:
            await insert_event(
                self.db,
                "Main",
                ts,
                ts,
                "Updated",
                "Stats",
                {},
                {"Comforting": value},
                [],
            )
        readings = (await snapshot(self.db, "Main", 240))["samples"]
        self.assertEqual(
            [(r["ts"], r["value"]) for r in readings], [(148, 30), (201, 0)]
        )

    def test_report_names(self):
        report = parse(
            [
                dict(
                    title="Hourly Report",
                    fields=[
                        dict(
                            name="Nectars",
                            value="**Refreshing Nectar:** 65.5%\nSatisfying: 0%",
                        ),
                        dict(name="Planters", value="Heat-Treated Planter: 64%"),
                    ],
                )
            ]
        )
        self.assertEqual(report["nectars"], dict(Refreshing=65.5, Satisfying=0))
        self.assertEqual(report["planters"], {"Heat-Treated Planter": 64})

    def test_only_planters_layout(self):
        im = Image.new("RGB", (598, 424), "#262626")
        draw = ImageDraw.Draw(im)
        for y in (213, 246, 280):
            draw.rectangle((455, y - 10, 589, y + 10), fill="#166fc0")
        self.assertIsNone(studio_crop(im))
        for x, y in ((482, 135), (522, 135), (562, 135), (502, 173), (542, 173)):
            draw.ellipse((x - 15, y - 15, x + 15, y + 15), outline="white", width=4)
        for scale in (1, 1.25, 2):
            view = studio_crop(im.resize((round(598 * scale), round(424 * scale))))
            self.assertIsNotNone(view)
            self.assertLess(view.height, 300 * scale)
        self.assertIsNone(studio_crop(Image.new("RGB", (598, 424), "black")))
