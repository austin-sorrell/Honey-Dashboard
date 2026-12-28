import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from macro_releases import installed_status, stable_releases, REPO


def build(tag, day, content, **flags):
    name = "RevolutionMacro.exe"
    return dict(tag_name=tag, published_at=day, assets=[dict(
        name=name, size=len(content), digest="sha256:" + hashlib.sha256(content).hexdigest(),
        browser_download_url=REPO + "download/" + tag + "/" + name,
    )], **flags)


class ReleaseTests(unittest.TestCase):
    def test_windows_update(self):
        items = stable_releases([
            build("v0.9d-hotfix5", "2026-12-25", b"older"),
            build("v0.9d-hotfix6", "2026-12-26", b"newest"),
            build("preview", "2026-12-27", b"beta", prerelease=True),
            build("PRO", "2026-12-28", b"pro"),
        ])
        self.assertEqual(len(items), 2)
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / "RevolutionMacro(1).exe"
            with patch("macro_releases.local_executable", return_value=exe):
                self.assertFalse(installed_status(items)["outdated"])
                exe.write_bytes(b"other")
                self.assertIsNone(installed_status(items)["installed"])
                exe.write_bytes(b"older")
                self.assertEqual(installed_status(items), dict(installed="v0.9d-hotfix5", outdated=True))
                exe.write_bytes(b"newest")
                self.assertEqual(installed_status(items), dict(installed="v0.9d-hotfix6", outdated=False))
