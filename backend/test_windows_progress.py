"""Run against real Tk and Win32 windows, with network and service startup disabled."""
import runpy
import sys
import time
import unittest
from pathlib import Path
from unittest.mock import patch


@unittest.skipUnless(sys.platform == "win32", "requires Windows")
class WindowTests(unittest.TestCase):
    def test_progress_window(self):
        import tkinter as tk
        wizard = runpy.run_path(str(Path(__file__).with_name("wizard.pyw")))["Wizard"]
        root = tk.Tk()
        self.addCleanup(root.destroy)

        def pump(seconds=.18):
            until = time.monotonic() + seconds
            while time.monotonic() < until:
                root.update()
                time.sleep(.01)

        with patch.object(wizard, "begin"):
            w = wizard(root)
        w.running = True
        w.app = Path(__file__).resolve().parents[1]
        w.tray = object()
        w.processes = [type('Service', (), {'poll': lambda self: None})()]
        root.report_callback_exception = lambda *args: self.fail(str(args))
        # Use the real tray action. Hold the lookup so all UI phases are testable.
        with patch.object(wizard, 'set_title'), patch('threading.Thread.start'):
            w.tray_action(w.tray, 'auto-update')
        pump()
        hwnd = w.progress_handle()
        self.assertTrue(root.winfo_ismapped())
        self.assertFalse(w.user32.GetWindowLongW(hwnd, -20) & 8, "WS_EX_TOPMOST")
        self.assertFalse(w.user32.GetWindowLongW(hwnd, -16) & 0x80000, "WS_SYSMENU")
        before = root.winfo_rootx(), root.winfo_rooty()
        w.splash.event_generate('<ButtonPress-1>', x=110, y=23)
        w.splash.event_generate('<B1-Motion>', x=159, y=47)
        w.splash.event_generate('<ButtonRelease-1>', x=159, y=47)
        pump()
        self.assertEqual((root.winfo_rootx(), root.winfo_rooty()), (before[0]+49, before[1]+24))
        other = tk.Toplevel(root)
        other.title('Second window')
        other.update()
        other.focus_force()
        pump(1)
        self.assertTrue(w.minimized())
        self.assertTrue(w.busy)
        w.show_progress('Installing', .6)
        pump()
        self.assertTrue(w.minimized())
        w.tray_action(w.tray, 'show')
        pump()
        self.assertFalse(w.minimized())
        w.minimize_button.invoke()
        pump()
        self.assertTrue(w.minimized())
        w.end_check()
        with patch.object(wizard, 'set_title'):
            w.tray_action(w.tray, 'ready')
        pump()
        self.assertEqual(root.state(), 'withdrawn')
