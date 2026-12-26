import tempfile
import unittest
import shutil
from unittest.mock import patch
from pathlib import Path
from guided import candidates, prepare, destination


class GuidedTests(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.download = self.home / "Downloads" / "RevolutionMacro(1).exe"
        self.download.parent.mkdir()
        self.download.write_bytes(b"simulation only")
        self.stable = self.home / "RevolutionMacro" / "RevolutionMacro.exe"

    def test_organizes_selected_exe_only(self):
        (self.home / "Downloads" / "other.exe").touch()
        self.assertEqual(candidates(self.home), [self.download])
        with patch("ctypes.windll", create=True) as dll:
            dll.kernel32.CopyFileW.side_effect = lambda src, out, fail: shutil.copyfile(
                src, out
            )
            self.assertEqual(prepare(self.download, self.home), self.stable)
            dll.kernel32.CopyFileW.assert_called_once_with(
                str(self.download), str(self.stable), True
            )
        self.assertEqual(self.stable.read_bytes(), self.download.read_bytes())
        self.assertEqual(candidates(self.home)[0], self.stable)

    def test_no_overwrite(self):
        self.stable.parent.mkdir()
        self.stable.write_bytes(b"existing build")
        with self.assertRaises(FileExistsError):
            prepare(self.download, self.home)
        self.assertEqual(self.stable.read_bytes(), b"existing build")
        self.assertEqual(prepare(self.stable, self.home), self.stable)

    def test_custom_location_and_bad_names(self):
        folder = self.home / "Tools"
        folder.mkdir()
        path = folder / "RevolutionMacro (3).exe"
        path.touch()
        self.assertEqual(destination(path, self.home), path)
        other = folder / "RevolutionMacro.exe.bat"
        other.touch()
        with self.assertRaises(ValueError):
            prepare(other, self.home)
