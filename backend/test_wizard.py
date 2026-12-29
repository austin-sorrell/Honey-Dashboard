import runpy
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from launcher_ui import Splash

Wizard = runpy.run_path(str(Path(__file__).with_name("wizard.pyw")))["Wizard"]


class WizardTests(unittest.TestCase):
    def setUp(self):
        self.w = Wizard.__new__(Wizard)
        self.w.window = Mock()
        self.w.splash = Mock()
        self.w.user32 = Mock()
        self.w.busy = True
        self.w.splash_active = False
        self.w.tray = object()

    @patch.object(sys, "platform", "win32")
    def test_focus_and_tray_restore_between_phases(self):
        w = self.w
        w.user32.GetActiveWindow.return_value = 1
        w.user32.GetForegroundWindow.side_effect = [2, 1, None, 2, 1]
        for _ in range(3):
            w.check_foreground()
        w.window.withdraw.assert_not_called()
        w.check_foreground()
        w.window.withdraw.assert_called_once()
        w.show_progress("Installing", .5)
        w.window.deiconify.assert_not_called()
        w.tray_action(w.tray, "show")
        w.window.deiconify.assert_called_once()
        w.splash.focus_force.assert_called_once()
        self.assertTrue(w.busy)

    def test_only_drag_from_top(self):
        canvas = Mock(drag_offset=None)
        event = Mock(x=70, y=110, x_root=500, y_root=300)
        Splash.begin_drag(canvas, event)
        Splash.drag(canvas, event)
        canvas.master.geometry.assert_not_called()
        event.y = 25
        Splash.begin_drag(canvas, event)
        Splash.drag(canvas, event)
        Splash.end_drag(canvas)
        Splash.drag(canvas, event)
        canvas.master.geometry.assert_called_once_with("+430+275")
