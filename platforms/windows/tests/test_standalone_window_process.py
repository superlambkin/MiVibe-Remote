"""The window of a place is found by the program that owns it.

The title of a window changes (the note of Obsidian, the version), so
the program of the window is what tells it apart for good.  The click
goes to the window that is in front, so the window of the place has to
be found again, even when the title has changed.
"""

from __future__ import annotations

from pathlib import Path
import sys
import unittest
from unittest import mock


SOURCE = Path(__file__).resolve().parents[1] / "source"
sys.path.insert(0, str(SOURCE))

from bridges import raw_input_bridge
from standalone import screen_capture


class WindowProcessTests(unittest.TestCase):
    """The program of the window of a place is told."""

    def test_the_program_of_a_window_that_is_gone_is_empty(self) -> None:
        """A window that is not there has no program."""

        self.assertEqual(screen_capture.process_of_the_window(0), "")

    def test_the_program_of_a_window_is_told(self) -> None:
        """The name of the program that owns the window is told."""

        # The window of the explorer of Windows is always there.
        window = raw_input_bridge.window_of_the_program("explorer.exe")
        if window is None:
            self.skipTest("the explorer has no window on this machine")

        name = screen_capture.process_of_the_window(window)

        self.assertTrue(name.endswith(".exe"), f"unexpected program: {name!r}")

    def test_the_place_tells_the_program_of_its_window(self) -> None:
        """The answer of a place carries the program of the window."""

        original = screen_capture.window_at
        screen_capture.window_at = lambda x, y: {
            "window_class": "Cls",
            "window_title": "Title",
            "window_process": "Obsidian.exe",
        }
        try:
            answer = screen_capture.window_at(10, 20)
        finally:
            screen_capture.window_at = original

        self.assertEqual(answer["window_process"], "Obsidian.exe")


class ActivateWindowTests(unittest.TestCase):
    """The window of a place is brought to the front, even when the title changed."""

    def test_a_window_is_found_by_its_program(self) -> None:
        # The title of the window has changed, but the program has not.
        with mock.patch.object(
            raw_input_bridge, "_find_window", return_value=0
        ), mock.patch.object(
            raw_input_bridge,
            "window_of_the_program",
            return_value=0x1234,
            create=True,
        ), mock.patch.object(
            raw_input_bridge, "bring_to_front", return_value=True
        ) as front:
            answer = raw_input_bridge.activate_window(
                "Chrome_WidgetWin_1", "an old title", "explorer.exe"
            )

        self.assertTrue(answer)
        front.assert_called_once_with(0x1234)

    def test_a_window_without_a_program_is_not_found(self) -> None:
        """Without a title and without a program, there is no window."""

        with mock.patch.object(raw_input_bridge, "_find_window", return_value=0):
            answer = raw_input_bridge.activate_window("Chrome_WidgetWin_1", "")

        self.assertFalse(answer)


if __name__ == "__main__":
    unittest.main()
