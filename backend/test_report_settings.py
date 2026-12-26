import asyncio
import os
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx
from fastapi import FastAPI
from fastapi.testclient import TestClient

from dashboard_api import install_routes
from storage import initialize
import report_settings as rs
import revo_reports as rr


class Connections(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        path = self.root / "test.sqlite3"
        asyncio.run(initialize(path))
        db = sqlite3.connect(path)
        with db:
            for slot in ("Main", "Alt1"):
                db.execute(
                    "INSERT OR REPLACE INTO accounts VALUES(?,?,1)", (slot, slot)
                )
        db.close()
        rs.load.cache_clear()
        self.addCleanup(rs.load.cache_clear)
        self.enterContext(
            patch.object(rs, "location", side_effect=lambda s: self.root / s)
        )
        self.enterContext(patch.object(rs, "protect", side_effect=lambda b, e: b[::-1]))
        self.enterContext(
            patch.dict(
                os.environ,
                {
                    "DASHBOARD_DEMO": "0",
                    "REVO_REPORT_TOKEN": "",
                    "REVO_CHANNEL_MAIN": "",
                    "REVO_CHANNEL_ALT1": "",
                },
            )
        )
        app = FastAPI()
        install_routes(app, path, self.root, lambda: None, None)

        def discord(req):
            self.assertEqual(req.url.host, "discord.com")
            self.assertEqual(req.method, "GET")
            if req.headers["Authorization"] != "Bot " + self.secret:
                return httpx.Response(401)
            if req.url.path.endswith("@me"):
                return httpx.Response(200, json=dict(bot=True, id="8" * 18))
            if req.url.path.endswith("messages"):
                return httpx.Response(200, json=[])
            return httpx.Response(
                200, json=dict(id=req.url.path.split("/")[-1], guild_id="7" * 18)
            )

        self.secret = "test-secret-only"
        self.body = dict(token=self.secret, channel="1" * 18, user="2" * 18)
        app.state.client = httpx.AsyncClient(transport=httpx.MockTransport(discord))
        self.addCleanup(lambda: asyncio.run(app.state.client.aclose()))
        app.state.report_wake = asyncio.Event()
        self.client = self.enterContext(
            TestClient(
                app,
                headers={
                    "x-dashboard-settings": "1",
                    "origin": "http://localhost:3000",
                    "x-forwarded-for": "127.0.0.1",
                },
            )
        )
        self.url = "/api/accounts/Main/reports"

    def test_save_edit_disconnect(self):
        c = self.client
        r = c.put(self.url, json=self.body)
        self.assertEqual(r.status_code, 200, r.text)
        self.assertTrue(c.app.state.report_wake.is_set())
        self.assertNotIn(self.secret, r.text)
        rs.load.cache_clear()
        self.assertEqual(rr.token_for("Main"), self.secret)
        self.assertNotIn(self.secret, c.get(self.url).text)
        self.assertNotIn(self.secret.encode(), (self.root / "Main").read_bytes())
        self.assertEqual(
            c.put(self.url, json={**self.body, "token": "", "user": "3" * 18}).json()[
                "user"
            ],
            "3" * 18,
        )
        self.assertFalse(c.delete(self.url).json()["saved"])
        self.assertFalse(rr.token_for("Main"))

    def test_isolation(self):
        c = self.client
        self.assertTrue(c.put(self.url, json=self.body).json()["saved"])
        alt = self.url.replace("Main", "Alt1")
        self.assertEqual(c.put(alt, json=self.body).status_code, 409)
        self.assertFalse(rr.token_for("Alt1"))
        self.assertTrue(
            c.put(alt, json={**self.body, "channel": "4" * 18}).json()["saved"]
        )
        self.assertEqual(c.delete("/api/accounts/Alt1").status_code, 200)
        self.assertFalse(rr.token_for("Alt1"))
        self.assertEqual(rr.channel_for("Main"), "1" * 18)

    def test_failure_unchanged(self):
        c = self.client
        c.put(self.url, json=self.body)
        r = c.put(self.url, json={**self.body, "token": "x" * 30})
        self.assertEqual(r.status_code, 400)
        self.assertNotIn("x" * 30, r.text)
        self.assertEqual(rr.token_for("Main"), self.secret)
        self.assertEqual(
            c.put(self.url, json={**self.body, "channel": "bad"}).status_code, 400
        )
        self.assertEqual(
            c.get(self.url, headers={"sec-fetch-site": "cross-site"}).status_code, 403
        )
