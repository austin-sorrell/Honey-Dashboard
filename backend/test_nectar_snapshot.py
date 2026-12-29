import json
import unittest

import aiosqlite
from nectar_snapshot import snapshot


class NectarTests(unittest.IsolatedAsyncioTestCase):
    async def test_snapshot_boundaries(self):
        async with aiosqlite.connect(":memory:") as db:
            db.row_factory = aiosqlite.Row
            await db.executescript("""
                CREATE TABLE rev_reports(account, ts, payload);
                CREATE TABLE hourly(account, end, payload);
                CREATE TABLE metrics(account, ts, name, value);
                CREATE TABLE events(id INTEGER PRIMARY KEY, account, ts, summary);
                INSERT INTO metrics VALUES ('Alt1', 106, 'Refreshing', '77');
                INSERT INTO events(account,ts,summary) VALUES
                    ('Main',70,'Planted: Tacky Planter (Sunflower)'),
                    ('Main',82,'Planter growth: Tacky in Sunflower read 25%'),
                    ('Main',88,'Planted: Petal Planter (Dandelion)'),
                    ('Main',92,'Harvested: Petal Planter'),
                    ('Main',110,'Harvested: Tacky Planter');
            """)
            await db.execute("INSERT INTO rev_reports VALUES ('Main',100,?)",
                             (json.dumps(dict(nectars=dict(Comforting=42), planters=dict(Tacky=56))),))
            result = await snapshot(db, 'Main', 109)
            self.assertEqual(result['levels'], {'Comforting': 42})
            self.assertEqual(result['active'], [dict(name='tacky', field='Sunflower', progress=56, ts=100)])
            self.assertEqual((await snapshot(db, 'Alt1', 109))['levels'], {'Refreshing': 77})
            await db.execute("INSERT INTO metrics VALUES ('Main',115,'Invigorating','10')")
            self.assertFalse((await snapshot(db, 'Main', 116))['active'])
