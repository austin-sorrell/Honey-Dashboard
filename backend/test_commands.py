import asyncio
import sqlite3
import os
from pathlib import Path
import tempfile
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
from fastapi import FastAPI
from fastapi.testclient import TestClient
from dashboard_api import install_routes
from command_catalog import ACTIONS, process_command
from storage import initialize


class Commands(unittest.TestCase):
    def setUp(self):
        path = Path(self.enterContext(tempfile.TemporaryDirectory())) / "test.db"
        asyncio.run(initialize(path))
        self.db = sqlite3.connect(path)
        self.addCleanup(self.db.close)
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO accounts VALUES('Main','test',1)")
            self.db.execute(
                "INSERT OR REPLACE INTO workers VALUES('Main',?)", (int(time.time()),)
            )
        self.enterContext(
            patch.dict(os.environ, {"DASHBOARD_PASSWORD": "", "DASHBOARD_DEMO": "0"})
        )
        app = FastAPI()
        install_routes(app, path, None, lambda: None, None)
        self.client = self.enterContext(TestClient(app))
        self.headers = {
            "X-Dashboard-Command": "1",
            "origin": "http://localhost:3000",
            "x-forwarded-for": "127.0.0.1",
        }

    def test_dispatch(self):
        sent = []
        with ThreadPoolExecutor(1) as pool:
            result = pool.submit(
                self.client.post, "/api/commands/Main/move-2", headers=self.headers
            )
            for _ in range(80):
                if self.db.execute("select id from local_commands").fetchone():
                    break
                time.sleep(0.02)
            for slot in ("Alt1", "Main", "Main"):
                process_command(
                    self.db, slot, True, lambda action: sent.append(action) or ""
                )
            self.assertEqual(sent, ["move-2"])
            self.assertEqual(result.result().json(), {"state": "sent"})

    def test_planter_view(self):
        path = "/api/commands/Main/planter-view"
        self.assertEqual(self.client.post(path).status_code, 403)
        with (
            patch("planter_view.capture_studio", return_value=b"cropped") as grab,
            ThreadPoolExecutor(1) as pool,
        ):
            job = pool.submit(self.client.post, path, headers=self.headers)
            for _ in range(80):
                if self.db.execute("select id from local_commands").fetchone():
                    break
                time.sleep(0.02)
            process_command(self.db, "Alt1", True)
            grab.assert_not_called()
            process_command(self.db, "Main", True)
            response = job.result()
            grab.assert_called_once()
            self.assertEqual(response.content, b"cropped")
            self.assertIn("no-store", response.headers["cache-control"])
            self.assertFalse(self.db.execute("select * from planter_frames").fetchall())

    def test_guards(self):
        for action in ["start", "stop", "pause", "unknown"]:
            self.assertEqual(
                self.client.post(
                    "/api/commands/Main/" + action, headers=self.headers
                ).status_code,
                404,
            )
        self.assertEqual(
            self.client.post("/api/commands/Main/pattern").status_code, 403
        )
        self.assertEqual(
            self.client.post(
                "/api/commands/Alt1/pattern", headers=self.headers
            ).status_code,
            409,
        )
        self.assertEqual(
            self.client.post(
                "/api/commands/Main/pattern",
                headers={**self.headers, "sec-fetch-site": "cross-site"},
            ).status_code,
            403,
        )

    def test_shortcuts(self):
        sent = []
        for action in ACTIONS:
            for present, age in ((False, 0), (True, 30), (True, 0)):
                with self.db:
                    self.db.execute(
                        "insert or replace into local_commands values('Main','abc',?,?,'pending','')",
                        (action, time.time() - age),
                    )
                process_command(
                    self.db, "Main", present, lambda a: sent.append(a) or ""
                )
        self.assertEqual(sent, list(ACTIONS))

    def test_windows_input_mapping(self):
        from command_catalog import send_shortcut
        from unittest.mock import MagicMock
        import ctypes

        user = MagicMock()
        user.GetForegroundWindow.return_value = 91
        user.GetAsyncKeyState.return_value = 0
        user.SendInput.return_value = 6
        with (
            patch.object(ctypes, "windll", create=True) as windows,
            patch("psutil.Process") as proc,
        ):
            windows.user32 = user
            proc.return_value.name.return_value = "RevolutionMacro(1).exe"
            for number, action in enumerate(ACTIONS, 1):
                self.assertEqual(send_shortcut(action), "")
                count, events, size = user.SendInput.call_args.args
                digit = ord(str(number))
                self.assertEqual(
                    [e.event.key.vk for e in events], [17, 16, digit, digit, 16, 17]
                )
                self.assertEqual(
                    [e.event.key.flags for e in events], [0, 0, 0, 2, 2, 2]
                )
            user.GetAsyncKeyState.return_value = 0x8000
            self.assertTrue(send_shortcut("pattern"))
            self.assertEqual(user.SendInput.call_count, 6)
