import os
import unittest
from unittest.mock import patch
from fastapi import FastAPI
from fastapi.testclient import TestClient
import httpx
from dashboard_api import install_routes


class CatalogTests(unittest.TestCase):
    def setUp(self):
        self.app = FastAPI()
        install_routes(self.app, None, None, lambda: None, None)
        self.client = self.enterContext(TestClient(self.app))

    def test_guide(self):
        with patch.dict(
            os.environ, {"REVO_COMMAND_TOKEN": "", "REVO_COMMAND_TOKEN_MAIN": ""}
        ):
            data = self.client.get("/api/commands/Main").json()
            self.assertEqual(data["status"], "Guide")
            self.assertEqual(data["commands"], [])

    def test_read_only_bot_catalog(self):
        def handler(r):
            self.assertEqual(r.method, "GET")
            self.assertEqual(r.headers["authorization"], "Bot test-only-secret")
            if r.url.path.endswith("@me"):
                return httpx.Response(200, json={"id": "12345"})
            if "guilds" in r.url.path:
                return httpx.Response(
                    200,
                    json=[
                        {
                            "name": "plant",
                            "options": [
                                {
                                    "name": "collect",
                                    "type": 1,
                                    "options": [
                                        {"name": "field", "type": 3, "required": True}
                                    ],
                                }
                            ],
                        }
                    ],
                )
            return httpx.Response(
                200, json=[{"name": "start", "type": 1}, {"name": "user", "type": 2}]
            )

        self.app.state.client = httpx.AsyncClient(
            transport=httpx.MockTransport(handler)
        )
        with patch.dict(
            os.environ,
            {
                "REVO_COMMAND_TOKEN_MAIN": "test-only-secret",
                "REVO_SERVER_ID": "123456789012345678",
                "REVO_COMMAND_CHANNEL_MAIN": "111111111111111111",
            },
        ):
            response = self.client.get("/api/commands/Main")
            self.assertNotIn("test-only-secret", response.text)
            body = response.json()
            self.assertEqual(
                [r["name"] for r in body["commands"]], ["start", "plant collect"]
            )
            self.assertTrue(body["commands"][1]["args"][0]["required"])
            self.assertTrue(body["channel"].endswith("111111111111111111"))
