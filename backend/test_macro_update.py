import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx
from fastapi import FastAPI
from fastapi.testclient import TestClient
import macro_update as updater
from macro_releases import stable_releases
from test_macro_releases import build


class UpdateTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.path = self.root / "RevolutionMacro(1).exe"
        self.path.write_bytes(b"older")
        self.settings = self.root / "settings.json"
        self.settings.write_text("unchanged")
        self.items = stable_releases(
            [build("v1", "01", b"older"), build("v2", "02", b"newer")]
        )
        self.config = self.enterContext(
            patch("macro_update.configured_executable", return_value=self.path)
        )
        for module in ("macro_update", "macro_releases"):
            self.enterContext(
                patch(module + ".local_executable", return_value=self.path)
            )
        self.running = self.enterContext(
            patch("macro_update.in_use", return_value=False)
        )
        self.data = b"newer"

    def install(self):
        client = httpx.Client(
            transport=httpx.MockTransport(
                lambda req: httpx.Response(200, content=self.data)
            )
        )
        with patch("macro_update.httpx.Client", return_value=client):
            updater.install(self.path, self.items, {})

    def test_wait_backup_and_preservation(self):
        self.running.side_effect = [True, False]
        with patch("macro_update.time.sleep") as sleep:
            self.install()
            sleep.assert_called_once()
        self.assertEqual(self.path.read_bytes(), b"newer")
        self.assertEqual(self.settings.read_text(), "unchanged")
        self.assertEqual(Path(str(self.path) + ".dashboard.bak").read_bytes(), b"older")
        self.assertIsNone(updater.target(self.items))

    def test_invalid_file(self):
        for self.data in (b"shorter", b"short", b"bad"):
            with self.assertRaises(ValueError):
                self.install()
            self.assertEqual(self.path.read_bytes(), b"older")
        self.assertEqual(len(list(self.root.iterdir())), 2)

    def test_redirected_selection(self):
        self.running.return_value = True
        with patch(
            "macro_update.time.sleep",
            side_effect=lambda _: setattr(self.config, "return_value", None),
        ):
            with self.assertRaises(ValueError):
                self.install()
        self.assertEqual(self.path.read_bytes(), b"older")

    def test_local_host_only(self):
        app = FastAPI()

        async def releases(request, refresh):
            return dict(items=self.items, cached=False)

        updater.register_updates(app, releases)
        with TestClient(app, client=("127.0.0.1", 3000)) as client:
            url = "/releases/update?version=v2"
            headers = {"origin": "http://localhost:3000", "x-dashboard-command": "1"}
            headers["x-forwarded-for"] = "192.0.2.1"
            self.assertEqual(client.post(url, headers=headers).status_code, 403)
            headers["x-forwarded-for"] = "127.0.0.1"
            self.assertEqual(client.post(url + "old", headers=headers).status_code, 409)
            started = threading.Event()
            with patch("macro_update.install", side_effect=lambda *_: started.set()) as install:
                self.assertEqual(client.post(url, headers=headers).status_code, 200)
                self.assertTrue(started.wait(2))
                install.assert_called_once()
