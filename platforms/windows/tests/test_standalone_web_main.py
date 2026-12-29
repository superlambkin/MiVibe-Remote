from __future__ import annotations

from pathlib import Path
import sys
import unittest
from unittest import mock


SOURCE = Path(__file__).resolve().parents[1] / "source"
sys.path.insert(0, str(SOURCE))

import standalone.web_main as web_main


class ClosingTests(unittest.TestCase):
    """The X button asks whether the window goes to the tray or the app ends."""

    def test_the_close_asks_whether_to_minimize_or_to_quit(self) -> None:
        source = Path(web_main.__file__).read_text(encoding="utf-8")
        self.assertIn("events=self._window_events()", source)
        self.assertIn("_ask_minimize_or_quit", source)
        self.assertIn("minimize_to_tray", source)

    def test_the_window_can_be_hidden(self) -> None:
        app = web_main.WebApp()
        app.window = mock.Mock()
        app.minimize_to_tray()
        app.window.hide.assert_called_once()

    def test_the_close_keeps_the_app_when_the_tray_is_chosen(self) -> None:
        app = web_main.WebApp()
        app.window = mock.Mock()
        with mock.patch.object(
            web_main, "_ask_minimize_or_quit", return_value=True
        ), mock.patch.object(app, "shutdown") as shutdown:
            answer = app.on_closing()
        self.assertFalse(answer)
        shutdown.assert_not_called()

    def test_the_close_ends_the_app_when_the_end_is_chosen(self) -> None:
        app = web_main.WebApp()
        app.window = mock.Mock()
        with mock.patch.object(
            web_main, "_ask_minimize_or_quit", return_value=False
        ), mock.patch.object(app, "shutdown") as shutdown:
            answer = app.on_closing()
        self.assertTrue(answer)
        shutdown.assert_called_once()


if __name__ == "__main__":
    unittest.main()
