import asyncio
import base64
import os
import sqlite3
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

from dashboard_api import install_routes
from planter_view import MAX_AGE, sync
from storage import initialize


class ScheduleTests(unittest.TestCase):
    def setUp(self):
        path = Path(self.enterContext(tempfile.TemporaryDirectory())) / "db"
        asyncio.run(initialize(path))
        self.db = sqlite3.connect(path)
        self.addCleanup(self.db.close)
        with self.db:
            self.db.execute("INSERT INTO accounts VALUES('Main','Main',1)")
            self.db.execute("INSERT INTO accounts VALUES('Alt1','Alt',1)")
        self.enterContext(
            patch.dict(os.environ, DASHBOARD_DEMO="0", DASHBOARD_PASSWORD="")
        )
        app = FastAPI()
        install_routes(app, path, None, lambda: None, None)
        self.client = self.enterContext(TestClient(app, client=("127.0.0.1", 5000)))
        self.client.headers["referer"] = "http://localhost:3000/"
        self.url = "/api/nectars/Main/schedule"
        self.now = int(time.time())

    def test_latest_and_unchanged(self):
        grab = Mock(return_value=(b"tracks", b"rings"))
        self.assertIsNone(self.client.get(self.url).json())
        sync(self.db, "Main", self.now - 120, grab)
        sync(self.db, "Main", self.now, lambda: None)
        response = self.client.get(self.url)
        self.assertIn("no-store", response.headers["cache-control"])
        first = response.json()
        self.assertFalse(first["recent"])
        self.assertEqual(base64.b64decode(first["timeline"]), b"tracks")
        self.assertEqual(base64.b64decode(first["meters"]), b"rings")
        self.assertIsNone(self.client.get("/api/nectars/Alt1/schedule").json())
        sync(self.db, "Main", self.now, grab)
        url = self.url + "?version=" + first["version"]
        self.assertEqual(
            self.client.get(url).json(),
            dict(version=first["version"], seen=self.now, recent=True),
        )
        sync(self.db, "Main", self.now, lambda: (b"tracks", b"new rings"))
        self.assertNotEqual(self.client.get(url).json()["version"], first["version"])
        self.assertEqual(
            self.db.execute("SELECT count(*) FROM planter_schedule").fetchone()[0], 1
        )
        self.assertFalse(self.db.execute("SELECT * FROM local_commands").fetchall())

    def test_expiry_and_access(self):
        grab = Mock(return_value=(b"tracks", b"rings"))
        sync(self.db, "Main", self.now - MAX_AGE - 1, grab)
        self.assertIsNone(self.client.get(self.url).json())
        self.assertEqual(
            self.client.get(
                self.url, headers={"sec-fetch-site": "cross-site"}
            ).status_code,
            403,
        )
        self.assertEqual(
            self.client.get(
                self.url, headers={"x-forwarded-for": "192.0.2.1"}
            ).status_code,
            403,
        )
        with self.db:
            self.db.execute("UPDATE accounts SET active=0 WHERE id='Main'")
        sync(self.db, "Main", self.now, grab)
        grab.assert_called_once()
        self.assertIsNone(self.client.get(self.url).json())
