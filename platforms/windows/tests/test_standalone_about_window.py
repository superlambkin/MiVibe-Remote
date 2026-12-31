"""The About window of this program.

It tells the name of the program and its version, and it can start the
update check.  There are no pictures of an author and no profiles of
social media in it, because this program does not have them.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest import mock


SOURCE = Path(__file__).resolve().parents[1] / "source"
if str(SOURCE) not in sys.path:
    sys.path.insert(0, str(SOURCE))

from standalone.about_window import (
    AboutWindow,
    about_lines,
    about_window_size,
)


class AboutLinesTests(unittest.TestCase):
    """The window tells what the program is."""

    def test_the_name_and_the_version_are_told(self) -> None:
        lines = about_lines("MyVibeRemote", "0.5.8")

        text = "\n".join(lines)
        self.assertIn("MyVibeRemote", text)
        self.assertIn("0.5.8", text)

    def test_the_lines_are_not_empty(self) -> None:
        self.assertTrue(about_lines("MyVibeRemote", "0.5.8"))


class AboutWindowTests(unittest.TestCase):
    """The window is one, and it is shown again when it is asked for."""

    def test_the_window_is_built_once(self) -> None:
        about = AboutWindow(
            mock.Mock(),
            "MyVibeRemote",
            "0.5.8",
            mock.Mock(),
            mock.Mock(),
        )
        with mock.patch.object(about, "_build") as build:
            about.show()

        build.assert_called_once()

    def test_repeated_show_activates_existing_toplevel(self) -> None:
        existing = mock.Mock()
        existing.winfo_exists.return_value = 1
        about = AboutWindow(
            mock.Mock(),
            "MyVibeRemote",
            "0.5.8",
            mock.Mock(),
            mock.Mock(),
        )
        about.window = existing
        with mock.patch.object(about, "_build") as build:
            about.show()

        build.assert_not_called()
        existing.deiconify.assert_called_once_with()
        existing.lift.assert_called_once_with()
        existing.focus_force.assert_called_once_with()

    def test_the_size_is_constrained_to_the_screen(self) -> None:
        self.assertEqual(about_window_size(1920, 1080), (520, 360))
        self.assertEqual(about_window_size(640, 480), (520, 360))
        self.assertEqual(about_window_size(300, 300), (300, 260))
        with self.assertRaises(ValueError):
            about_window_size(0, 1080)


if __name__ == "__main__":
    unittest.main()
