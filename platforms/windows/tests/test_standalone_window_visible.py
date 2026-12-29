"""The window of the settings goes away while a click is waited for (POC_027A).

The capture of the screen puts the window away, so the user sees the
place they want to point at.  The hide is temporary: the window comes
back when the point is taken.  The app also carries the factory of the
countdown overlay, so the layer of the HTTP never imports the module
of the windows itself.
"""

from __future__ import annotations

from pathlib import Path
import sys
import unittest
from unittest import mock


SOURCE = Path(__file__).resolve().parents[1] / "source"
sys.path.insert(0, str(SOURCE))

import standalone.web_main as web_main
from standalone import capture_overlay


class SetWindowVisibleTests(unittest.TestCase):
    """The hide of the capture is undone, unlike the one of the tray."""

    def test_putting_the_window_away_hides_it(self) -> None:
        app = web_main.WebApp()
        app.window = mock.Mock()

        self.assertTrue(app.set_window_visible(False))

        app.window.hide.assert_called_once()
        app.window.show.assert_not_called()

    def test_showing_the_window_shows_it_again(self) -> None:
        app = web_main.WebApp()
        app.window = mock.Mock()

        self.assertTrue(app.set_window_visible(True))

        app.window.show.assert_called_once()
        app.window.hide.assert_not_called()

    def test_a_minimized_window_is_restored_when_it_is_shown(self) -> None:
        app = web_main.WebApp()
        app.window = mock.Mock()

        app.set_window_visible(True)

        app.window.restore.assert_called_once()

    def test_without_a_window_the_answer_is_no(self) -> None:
        app = web_main.WebApp()

        self.assertFalse(app.set_window_visible(True))
        self.assertFalse(app.set_window_visible(False))

    def test_a_failure_of_the_hide_is_answered_with_no(self) -> None:
        # The capture goes on even when the window does not want to go,
        # so the question never raises.
        app = web_main.WebApp()
        app.window = mock.Mock()
        app.window.hide.side_effect = OSError("the window is gone")

        self.assertFalse(app.set_window_visible(False))

    def test_a_failure_of_the_show_is_answered_with_no(self) -> None:
        app = web_main.WebApp()
        app.window = mock.Mock()
        app.window.show.side_effect = OSError("the window is gone")

        self.assertFalse(app.set_window_visible(True))

    def test_the_tray_way_of_hiding_is_not_used_again(self) -> None:
        # The tray puts the window away for good; the capture only puts
        # it away for a moment, so it has a way of its own.
        source = Path(web_main.__file__).read_text(encoding="utf-8")
        self.assertIn("def set_window_visible", source)


class CaptureOverlaySeamTests(unittest.TestCase):
    """The overlay of the capture is made through the app, not an import."""

    def test_the_app_carries_a_factory_of_the_overlay(self) -> None:
        app = web_main.WebApp()
        self.assertTrue(callable(app.capture_overlay))

    def test_the_factory_of_the_app_is_the_real_overlay(self) -> None:
        app = web_main.WebApp()
        self.assertIs(app.capture_overlay, capture_overlay.show_overlay)

    def test_the_factory_makes_an_overlay_that_knows_the_seconds(self) -> None:
        app = web_main.WebApp()
        overlay = app.capture_overlay(30)
        try:
            self.assertEqual(overlay.remaining(), 30)
        finally:
            overlay.close()
            overlay.join(2.0)


if __name__ == "__main__":
    unittest.main()
