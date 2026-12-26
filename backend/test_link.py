import os
import asyncio
import tempfile
import sqlite3
import unittest
import time
from pathlib import Path
from unittest.mock import patch
from revo_link import open_revolution, discover, connection
from revolution import Reader
from storage import initialize


class LinkTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.env = {"LOCALAPPDATA": str(self.root)}
        self.now = int(time.time())
        self.app = self.root / "RevolutionMacro"
        self.app.mkdir()
        self.exe = self.app / "RevolutionMacro(1).exe"
        self.exe.touch()

    def test_discovery(self):
        deep = self.app / "Profiles" / "Austin" / "logs" / "today"
        deep.mkdir(parents=True)
        (deep / "session.log").write_text(
            "[15:30:00] DEBUG: Detected Honey: 50000 (50000)\n"
        )
        (self.app / "random.log").write_text("unrelated log")
        self.assertEqual(
            discover("", self.env, self.now), {deep.resolve(): "session.log"}
        )
        self.assertEqual(discover(self.exe, {}, self.now + 100), {})
        (self.app / "other.log").write_text("[15:30:12] INFO: Starting Macro\n")
        self.assertEqual(len(discover(self.exe, self.env, self.now)), 2)

    def test_numbered_exe_and_duplicate(self):
        with (
            patch("revo_link.session_has_revolution", side_effect=[False, True]),
            patch("os.startfile", create=True) as start,
        ):
            self.assertTrue(open_revolution(self.exe))
            self.assertFalse(open_revolution(self.exe))
            start.assert_called_once_with(str(self.exe), cwd=str(self.app))
            other = self.root / "other.exe"
            other.touch()
            with self.assertRaises(OSError):
                open_revolution(other)
            self.exe.unlink()
            with self.assertRaises(OSError):
                open_revolution(self.exe)

    def test_live_feedback(self):
        path = self.root / "test.sqlite3"
        asyncio.run(initialize(path))
        db = sqlite3.connect(path)
        self.addCleanup(db.close)
        reader = Reader(db, "Main", self.app)

        def feed(seconds, line):
            ts = self.now + seconds
            with (self.app / "A.log").open("a") as log:
                log.write(
                    time.strftime("[%H:%M:%S] INFO: ", time.localtime(ts)) + line + "\n"
                )
            reader.poll(ts)
            return connection(db, "Main", ts, self.now)

        self.assertEqual(feed(-5, "Starting Macro")[0], "Waiting")
        self.assertEqual(feed(1, "Gathering: Pine Tree")[0], "Connected")
        self.assertIn("Honey received", feed(2, "Detected Honey: 500")[1])
        self.assertEqual(connection(db, "Alt1", self.now + 3, self.now)[0], "Waiting")
        self.assertEqual(connection(db, "Main", self.now + 93, self.now)[0], "Stale")
        self.assertEqual(feed(95, "Macro Paused")[0], "Inactive")
        (self.app / "B.log").write_text("[15:30:08] INFO: Starting Macro\n")
        reader.check = 0
        reader.poll(self.now)
        self.assertEqual(connection(db, "Main", self.now, self.now)[0], "Check source")
