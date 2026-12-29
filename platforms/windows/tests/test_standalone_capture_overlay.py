"""The countdown overlay of the click capture (POC_027A).

The window of the countdown is driven by a thread of its own, so the
caller only reads the seconds that are left.  The tests stand in for
Windows, and they drive the clock by hand, so nothing waits for real
seconds.
"""

from __future__ import annotations

from pathlib import Path
import subprocess
import sys
import unittest


SOURCE = Path(__file__).resolve().parents[1] / "source"
sys.path.insert(0, str(SOURCE))

from standalone import capture_overlay


class _FakeUser32:
    """A Windows that remembers the windows it was asked about."""

    def __init__(self) -> None:
        self.registered: list[str] = []
        self.created: list[tuple] = []
        self.windows: list[int] = []
        self.destroyed: list[int] = []
        self.posted: list[tuple] = []
        self.shown: list[int] = []

    def RegisterClassW(self, _pointer):  # noqa: N802 - the name of Windows
        self.registered.append("class")
        return 1

    def GetSystemMetrics(self, _index):  # noqa: N802 - the name of Windows
        return 1920

    def CreateWindowExW(self, *args):  # noqa: N802 - the name of Windows
        self.created.append(args)
        handle = 1000 + len(self.windows)
        self.windows.append(handle)
        return handle

    def ShowWindow(self, handle, _command):  # noqa: N802 - the name of Windows
        self.shown.append(handle)
        return 1

    def SetWindowPos(self, *args):  # noqa: N802 - the name of Windows
        return 1

    def PeekMessageW(self, *args):  # noqa: N802 - the name of Windows
        return 0

    def TranslateMessage(self, *args):  # noqa: N802 - the name of Windows
        return 0

    def DispatchMessageW(self, *args):  # noqa: N802 - the name of Windows
        return 0

    def PostMessageW(self, handle, message, wparam, lparam):  # noqa: N802 - the name of Windows
        self.posted.append((handle, message))
        return 1

    def DestroyWindow(self, handle):  # noqa: N802 - the name of Windows
        self.destroyed.append(handle)
        return 1

    def GetDC(self, _handle):  # noqa: N802 - the name of Windows
        return 42

    def ReleaseDC(self, _handle, _dc):  # noqa: N802 - the name of Windows
        return 1

    def ValidateRect(self, _handle, _rect):  # noqa: N802 - the name of Windows
        return 1

    def DefWindowProcW(self, *args):  # noqa: N802 - the name of Windows
        return 0


class _FakeGdi32:
    """A GDI that keeps the texts it was asked to write."""

    def __init__(self) -> None:
        self.texts: list[str] = []

    def CreateSolidBrush(self, *_args):  # noqa: N802 - the name of Windows
        return 1

    def GetStockObject(self, _index):  # noqa: N802 - the name of Windows
        return 7

    def SelectObject(self, *_args):  # noqa: N802 - the name of Windows
        return 0

    def SetBkMode(self, *_args):  # noqa: N802 - the name of Windows
        return 1

    def SetBkColor(self, *_args):  # noqa: N802 - the name of Windows
        return 1

    def SetTextColor(self, *_args):  # noqa: N802 - the name of Windows
        return 1

    def TextOutW(self, _dc, _x, _y, text, _length):  # noqa: N802 - the name of Windows
        self.texts.append(str(text))
        return 1


class _FakeKernel32:
    def GetModuleHandleW(self, *_args):  # noqa: N802 - the name of Windows
        return 1


class _Clock:
    """A clock that only moves when the wait of the pump sleeps."""

    def __init__(self, step: float = 1.0) -> None:
        self.now = 0.0
        self.step = step

    def __call__(self) -> float:
        return self.now

    def sleep(self, _seconds) -> None:
        self.now += self.step


def _overlay(seconds, user32, gdi32, clock) -> "capture_overlay.Overlay":
    return capture_overlay.show_overlay(
        seconds,
        user32=user32,
        gdi32=gdi32,
        kernel32=_FakeKernel32(),
        clock=clock,
        sleep=clock.sleep,
    )


class OverlayCountdownTests(unittest.TestCase):
    """The number on the overlay counts the seconds down to zero."""

    def setUp(self) -> None:
        capture_overlay._CLASS_ATOM = 0
        capture_overlay._CALLBACK = None
        capture_overlay._ACTIVE.clear()

    def test_the_countdown_starts_at_the_seconds_asked(self) -> None:
        # The clock is frozen, so the only way the overlay could know a
        # smaller number is a mistake of the count.
        overlay = _overlay(10, _FakeUser32(), _FakeGdi32(), _Clock(0.0))
        try:
            self.assertTrue(overlay.wait_ready(2.0))
            self.assertEqual(overlay.remaining(), 10)
        finally:
            overlay.close()
            overlay.join(2.0)

    def test_the_countdown_goes_down_once_per_second(self) -> None:
        clock = _Clock(1.0)
        gdi32 = _FakeGdi32()
        overlay = _overlay(3, _FakeUser32(), gdi32, clock)

        overlay.join(5.0)

        self.assertEqual(overlay.remaining(), 0)
        # The number was drawn again for every second that went by.
        self.assertIn("3", gdi32.texts)
        self.assertIn("2", gdi32.texts)
        self.assertIn("1", gdi32.texts)
        self.assertIn(capture_overlay.INSTRUCTION, gdi32.texts)

    def test_the_instruction_is_in_the_language_of_the_user(self) -> None:
        # The window is on the screen of the user, so the words on it
        # have to be in the language of the user.
        clock = _Clock(1.0)
        gdi32 = _FakeGdi32()
        overlay = capture_overlay.show_overlay(
            2,
            user32=_FakeUser32(),
            gdi32=gdi32,
            kernel32=_FakeKernel32(),
            clock=clock,
            sleep=clock.sleep,
            instruction="右クリックで場所を選んでください",
        )

        overlay.join(5.0)

        self.assertIn("右クリックで場所を選んでください", gdi32.texts)

    def test_the_window_is_destroyed_when_the_seconds_are_over(self) -> None:
        clock = _Clock(1.0)
        user32 = _FakeUser32()
        overlay = _overlay(2, user32, _FakeGdi32(), clock)

        overlay.join(5.0)

        # The window that was made is the window that was taken away,
        # and the overlay never comes back on the screen.
        self.assertEqual(user32.destroyed, user32.windows)

    def test_the_close_ends_the_wait_from_another_thread(self) -> None:
        # The clock is frozen, so the countdown cannot end on its own.
        # Only the close from the thread of the caller can end it.
        clock = _Clock(0.0)
        user32 = _FakeUser32()
        overlay = _overlay(30, user32, _FakeGdi32(), clock)
        self.assertTrue(overlay.wait_ready(2.0))

        overlay.close()
        overlay.join(2.0)

        self.assertEqual(user32.destroyed, user32.windows)
        # The close woke the pump of the window with a message, because
        # a window is destroyed by the thread that made it.
        self.assertEqual(user32.posted[0][1], capture_overlay.WM_CLOSE)

    def test_the_close_is_safe_to_call_twice(self) -> None:
        clock = _Clock(0.0)
        user32 = _FakeUser32()
        overlay = _overlay(30, user32, _FakeGdi32(), clock)
        self.assertTrue(overlay.wait_ready(2.0))

        overlay.close()
        overlay.close()
        overlay.join(2.0)

        # The second close finds no window any more, so the window was
        # asked to go away once and the close did not raise.
        self.assertEqual(len(user32.destroyed), 1)


class OverlayWindowTests(unittest.TestCase):
    """The window of the overlay behaves like the window of the marker."""

    def setUp(self) -> None:
        capture_overlay._CLASS_ATOM = 0
        capture_overlay._CALLBACK = None
        capture_overlay._ACTIVE.clear()

    def test_the_window_stays_above_and_never_takes_the_focus(self) -> None:
        user32 = _FakeUser32()
        overlay = _overlay(30, user32, _FakeGdi32(), _Clock(0.0))
        try:
            self.assertTrue(overlay.wait_ready(2.0))
            ex_style = user32.created[0][0]
            style = user32.created[0][3]
        finally:
            overlay.close()
            overlay.join(2.0)

        # The clicks go through the overlay to the windows behind it,
        # and the window of the user keeps the focus.
        self.assertTrue(ex_style & capture_overlay.WS_EX_NOACTIVATE)
        self.assertTrue(ex_style & capture_overlay.WS_EX_TOPMOST)
        self.assertTrue(ex_style & capture_overlay.WS_EX_TRANSPARENT)
        self.assertEqual(style, capture_overlay.WS_POPUP)
        self.assertEqual(user32.shown, user32.windows)

    def test_the_class_of_the_window_is_registered_only_once(self) -> None:
        # If the class were registered again, Windows would keep the
        # address of a callback that is gone, and the program would fall
        # over the next time a message arrives.
        user32 = _FakeUser32()
        clock = _Clock(0.0)
        for _ in range(3):
            overlay = _overlay(30, user32, _FakeGdi32(), clock)
            overlay.close()
            overlay.join(2.0)

        self.assertEqual(len(user32.registered), 1)

    def test_the_callback_stays_alive_after_the_overlay_is_shown(self) -> None:
        overlay = _overlay(30, _FakeUser32(), _FakeGdi32(), _Clock(0.0))
        try:
            self.assertTrue(overlay.wait_ready(2.0))
            self.assertIsNotNone(capture_overlay._CALLBACK)
        finally:
            overlay.close()
            overlay.join(2.0)


class OverlayRealTests(unittest.TestCase):
    """The countdown runs on the real Windows, without a stand-in."""

    def test_the_countdown_runs_and_ends_on_the_real_windows(self) -> None:
        script = (
            "import sys\n"
            f"sys.path.insert(0, {str(SOURCE)!r})\n"
            "from standalone.capture_overlay import show_overlay\n"
            "overlay = show_overlay(2)\n"
            "overlay.wait_ready(5)\n"
            "left = overlay.remaining()\n"
            "import time\n"
            "while overlay.remaining() > 0:\n"
            "    time.sleep(0.05)\n"
            "overlay.join(5)\n"
            "print(f'ok {left}')\n"
        )
        result = subprocess.run(
            [sys.executable, "-c", script],
            capture_output=True,
            text=True,
            timeout=60,
        )

        self.assertEqual(result.returncode, 0, result.stderr[-800:])
        self.assertIn("ok 2", result.stdout)


if __name__ == "__main__":
    unittest.main()
