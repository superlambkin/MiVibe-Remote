from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest import mock


SOURCE_ROOT = Path(__file__).resolve().parents[1] / "source"
if str(SOURCE_ROOT) not in sys.path:
    sys.path.insert(0, str(SOURCE_ROOT))

from bridges import raw_input_bridge  # noqa: E402


def _fill(buffer, text: str) -> int:
    for index, character in enumerate(text):
        buffer[index] = character
    return len(text)


class ForegroundWindowTests(unittest.TestCase):
    """The window that is in front is read with its class and its title."""

    def test_an_empty_desktop_gives_no_window(self) -> None:
        user32 = mock.Mock()
        user32.GetForegroundWindow.return_value = 0

        with mock.patch.object(raw_input_bridge, "user32", user32):
            self.assertEqual(raw_input_bridge.foreground_window(), (0, "", ""))

    def test_the_window_in_front_is_read_with_class_and_title(self) -> None:
        user32 = mock.Mock()
        user32.GetForegroundWindow.return_value = 4242
        user32.GetClassNameW.side_effect = lambda handle, buffer, size: _fill(
            buffer, "Notepad"
        )
        user32.GetWindowTextW.side_effect = lambda handle, buffer, size: _fill(
            buffer, "Documents - Notepad"
        )

        with mock.patch.object(raw_input_bridge, "user32", user32):
            self.assertEqual(
                raw_input_bridge.foreground_window(),
                (4242, "Notepad", "Documents - Notepad"),
            )

    def test_a_failing_desktop_gives_no_window(self) -> None:
        user32 = mock.Mock()
        user32.GetForegroundWindow.side_effect = OSError("no desktop")

        with mock.patch.object(raw_input_bridge, "user32", user32):
            self.assertEqual(raw_input_bridge.foreground_window(), (0, "", ""))

    def test_a_title_that_is_not_read_is_empty(self) -> None:
        user32 = mock.Mock()
        user32.GetForegroundWindow.return_value = 7
        user32.GetClassNameW.side_effect = lambda handle, buffer, size: _fill(
            buffer, "Chrome_WidgetWin_1"
        )
        user32.GetWindowTextW.side_effect = OSError("gone")

        with mock.patch.object(raw_input_bridge, "user32", user32):
            self.assertEqual(
                raw_input_bridge.foreground_window(),
                (7, "Chrome_WidgetWin_1", ""),
            )


class WindowAtPointTests(unittest.TestCase):
    """A window handle can be a window that was closed in the meantime."""

    def test_a_window_that_is_there_is_true(self) -> None:
        user32 = mock.Mock()
        user32.IsWindow.return_value = 1

        with mock.patch.object(raw_input_bridge, "user32", user32):
            self.assertTrue(raw_input_bridge.window_at_point(4242))

        user32.IsWindow.assert_called_once_with(4242)

    def test_a_window_that_is_gone_is_false(self) -> None:
        user32 = mock.Mock()
        user32.IsWindow.return_value = 0

        with mock.patch.object(raw_input_bridge, "user32", user32):
            self.assertFalse(raw_input_bridge.window_at_point(4242))

    def test_a_failing_desktop_gives_false(self) -> None:
        user32 = mock.Mock()
        user32.IsWindow.side_effect = OSError("no desktop")

        with mock.patch.object(raw_input_bridge, "user32", user32):
            self.assertFalse(raw_input_bridge.window_at_point(4242))


class BringTheWindowToTheFrontTests(unittest.TestCase):
    """The window of the press comes back through the shared way."""

    def test_a_window_that_is_there_is_brought_to_the_front(self) -> None:
        user32 = mock.Mock()
        user32.IsWindow.return_value = 1

        with mock.patch.object(raw_input_bridge, "user32", user32), \
                mock.patch.object(
                    raw_input_bridge, "bring_to_front", return_value=True
                ) as bring_to_front:
            self.assertTrue(raw_input_bridge.bring_the_window_to_the_front(4242))

        bring_to_front.assert_called_once_with(4242)

    def test_a_window_that_is_gone_is_not_brought_to_the_front(self) -> None:
        user32 = mock.Mock()
        user32.IsWindow.return_value = 0

        with mock.patch.object(raw_input_bridge, "user32", user32), \
                mock.patch.object(raw_input_bridge, "bring_to_front") as bring_to_front:
            self.assertFalse(raw_input_bridge.bring_the_window_to_the_front(4242))

        bring_to_front.assert_not_called()

    def test_a_window_that_cannot_come_to_the_front_gives_false(self) -> None:
        user32 = mock.Mock()
        user32.IsWindow.return_value = 1

        with mock.patch.object(raw_input_bridge, "user32", user32), \
                mock.patch.object(
                    raw_input_bridge, "bring_to_front", return_value=False
                ):
            self.assertFalse(raw_input_bridge.bring_the_window_to_the_front(4242))


if __name__ == "__main__":
    unittest.main()


class SurrogateTests(unittest.TestCase):
    """A character outside the basic plane is sent as two units."""

    def test_an_emoji_becomes_a_surrogate_pair(self) -> None:
        from bridges import raw_input_bridge

        self.assertEqual(
            raw_input_bridge.unicode_units("\U0001F600"), [0xD83D, 0xDE00]
        )
        self.assertEqual(raw_input_bridge.unicode_units("あ"), [0x3042])
