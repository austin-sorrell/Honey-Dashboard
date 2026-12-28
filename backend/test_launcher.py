import hashlib
import io
import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import Mock, patch
import zipfile

import session_updates as updates
import start_session
from services import fingerprint


class LauncherTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(start_session, "STATE", self.root))
        self.app = self.root / "base"
        self.new = self.root / "1.7.1"

    def test_skipped_check_never_retries_during_setup(self):
        start = Mock()
        with patch.object(start_session, "candidate") as lookup:
            result = start_session.prepare_release(self.app, {}, start, checked=True)
        lookup.assert_not_called()
        self.assertEqual(result, self.app)
        start.assert_called_once_with(self.app, {})

    def test_cancelled_download_cannot_stage_a_late_release(self):
        cancelled = threading.Event()

        def late(*args):
            cancelled.set()
            return True

        with patch.object(updates, "package_version", return_value=(1, 7, 0)), \
             patch.object(updates, "download", side_effect=late), \
             patch.object(updates, "stage") as stage:
            self.assertIsNone(updates.candidate(self.root, self.app, cancelled))
        self.assertTrue(cancelled.is_set())
        stage.assert_not_called()

    def test_offline_launch(self):
        run = Mock()
        with patch.object(start_session, "candidate", side_effect=OSError("offline")):
            result = start_session.prepare_release(self.app, {}, run, warn=Mock())
        run.assert_called_once_with(self.app, {})
        self.assertEqual(result, self.app)

    def test_failed_build_preserves_active_release(self):
        pointer = self.root / "active.txt"
        pointer.write_text("1.7.0")
        run = Mock(side_effect=[RuntimeError("Build failed"), None])
        with patch.object(start_session, "candidate", return_value=self.new):
            result = start_session.prepare_release(self.app, {}, run, warn=Mock())
        self.assertEqual(result, self.app)
        self.assertEqual(pointer.read_text(), "1.7.0")

    def test_switch_after_build(self):
        pointer = self.root / "active.txt"

        def run(app, env):
            self.assertFalse(pointer.exists())
            self.assertEqual(app, self.new)

        with patch.object(start_session, "candidate", return_value=self.new):
            start_session.prepare_release(self.app, {}, run)
        self.assertEqual(pointer.read_text(), "1.7.1")

    def test_tray_reuses_download_and_never_downgrades(self):
        for app in (self.app, self.new):
            run = Mock()
            with patch.object(start_session, "candidate") as download, patch.object(
                start_session, "package_version", side_effect=lambda a: (1, 7, int(a == self.new))
            ):
                start_session.prepare_release(app, {}, run, staged=self.new)
            download.assert_not_called()
            run.assert_called_once_with(self.new, {})

    def test_release_verification(self):
        archive = io.BytesIO()
        with zipfile.ZipFile(archive, "w") as z:
            z.writestr(
                "Dashboard/frontend/package.json",
                '{"name":"dashboard","version":"1.7.1"}',
            )
        data = archive.getvalue()
        meta = json.dumps(
            dict(
                tag_name="v1.7.1",
                assets=[
                    dict(
                        name="Dashboard.zip",
                        digest="sha256:" + hashlib.sha256(data).hexdigest(),
                        browser_download_url=f"https://github.com/{updates.DEFAULT_REPO}/releases/download/v1.7.1/Dashboard.zip",
                    )
                ],
            )
        ).encode()
        path = self.root / "Dashboard.zip"
        with patch(
            "urllib.request.urlopen",
            side_effect=[io.BytesIO(meta), io.BytesIO(data + b"bad")],
        ):
            with self.assertRaises(ValueError):
                updates.download(updates.DEFAULT_REPO, path, (1, 7, 0))
        self.assertFalse(path.exists())
        with patch(
            "urllib.request.urlopen", side_effect=[io.BytesIO(meta), io.BytesIO(data)]
        ):
            self.assertTrue(updates.download(updates.DEFAULT_REPO, path, (1, 7, 0)))

        with patch(
            "urllib.request.urlopen", side_effect=[io.BytesIO(meta), io.BytesIO(data)]
        ):
            self.assertTrue(updates.download(updates.LEGACY_REPO, path, (1, 7, 0)))

        renamed = updates.DEFAULT_REPO.split("/")[0] + "/Dashboard-Renamed"
        moved = meta.replace(updates.DEFAULT_REPO.encode(), renamed.encode())
        info = json.dumps({"id": updates.REPO_ID, "full_name": renamed}).encode()
        with patch("urllib.request.urlopen", side_effect=[
            io.BytesIO(moved), io.BytesIO(info), io.BytesIO(data)
        ]) as request:
            self.assertTrue(updates.download(updates.DEFAULT_REPO, path, (1, 7, 0)))
            self.assertIn(f"/repositories/{updates.REPO_ID}", request.call_args_list[1].args[0])

        for bad in ({"id": 1, "full_name": renamed},
                    {"id": updates.REPO_ID, "full_name": updates.DEFAULT_REPO}):
            with patch("urllib.request.urlopen", side_effect=[
                io.BytesIO(moved), io.BytesIO(json.dumps(bad).encode())
            ]) as request:
                with self.assertRaises(ValueError):
                    updates.download(updates.DEFAULT_REPO, path, (1, 7, 0))
                self.assertEqual(request.call_count, 2)

    def test_same_version_source_change_requires_build(self):
        web = self.root / "frontend"
        web.mkdir()
        (web / "page.tsx").write_text("old")
        before = fingerprint(web)
        (web / ".next").mkdir()
        (web / ".next/BUILD_ID").touch()
        self.assertEqual(before, fingerprint(web))
        (web / "page.tsx").write_text("new")
        self.assertNotEqual(before, fingerprint(web))
