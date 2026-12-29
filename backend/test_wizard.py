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
        self.w.splash = Mock(drag_offset=None)
        self.w.user32 = Mock()
        self.w.busy = True
        self.w.activation_deadline = float("inf")
        self.w.tray = object()

    @patch.object(sys, "platform", "win32")
    def test_focus_and_tray_restore_between_phases(self):
        w = self.w
        w.user32.GetAncestor.return_value = 42
        w.user32.IsIconic.return_value = False
        w.user32.GetForegroundWindow.side_effect = [2, 42, None, 2, 42]
        for _ in range(3):
            w.check_foreground()
        w.window.withdraw.assert_not_called()
        w.user32.IsIconic.side_effect = [False, True]
        w.check_foreground()
        w.user32.IsIconic.side_effect = None
        w.user32.ShowWindow.assert_called_once_with(42, 7)
        w.user32.IsIconic.return_value = True
        w.show_progress("Installing", .5)
        w.window.deiconify.assert_not_called()
        w.tray_action(w.tray, "show")
        w.user32.ShowWindow.assert_called_with(42, 9)
        w.splash.focus_force.assert_called_once()
        self.assertTrue(w.busy)

    @patch.object(sys, "platform", "win32")
    @patch("time.monotonic", side_effect=[10, 10.1, 11, 11.2, 12])
    def test_tray_update_never_granted_foreground(self, clock):
        w = self.w
        w.user32.GetAncestor.return_value = 42
        w.user32.GetForegroundWindow.return_value = 99
        w.user32.IsIconic.return_value = False
        w.restore_progress()
        w.user32.ShowWindow.assert_not_called()
        w.splash.drag_offset = (5, 4)
        w.check_foreground()
        w.user32.ShowWindow.assert_not_called()
        w.splash.drag_offset = None
        w.check_foreground()
        w.user32.ShowWindow.assert_called_once_with(42, 7)
        w.window.withdraw.assert_called_once()
        w.window.state.return_value = "withdrawn"
        w.window.winfo_ismapped.return_value = False
        w.show_progress("Installing", .5)
        self.assertTrue(w.minimized())
        w.window.deiconify.assert_called_once()
        w.tray_action(w.tray, "show")
        self.assertEqual(w.window.deiconify.call_count, 2)
        self.assertTrue(w.busy)

    def test_success_always_hands_off_to_tray(self):
        w = self.w
        w.busy = False
        w.watching = False
        w.set_title = Mock()
        w.heading = Mock()
        w.tray_action(w.tray, "ready")
        self.assertTrue(w.tray_ready)
        w.window.withdraw.assert_called_once()
        w.splash.hide.assert_called_once()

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
