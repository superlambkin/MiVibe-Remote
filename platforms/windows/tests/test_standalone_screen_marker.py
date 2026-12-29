"""The circle that shows a place on the screen (POC_027A).

The window of the circle is made of a class that Windows keeps.  If the
class is registered again with a new callback, the old callback is
freed while Windows still calls it, and the application falls over.  So
the class is registered once, and the callback stays alive.
"""

from __future__ import annotations

import ctypes
from pathlib import Path
import subprocess
import sys
import unittest


SOURCE = Path(__file__).resolve().parents[1] / "source"
sys.path.insert(0, str(SOURCE))

from standalone import screen_marker


class _FakeUser32:
    """A Windows that counts what the marker asks of it."""

    def __init__(self) -> None:
        self.registered: list[str] = []
        self.windows: list[int] = []

    def RegisterClassW(self, pointer):  # noqa: N802 - the name of Windows
        self.registered.append("class")
        return 1

    def CreateWindowExW(self, *args):  # noqa: N802 - the name of Windows
        self.windows.append(1000 + len(self.windows))
        return 1000 + len(self.windows)

    def ShowWindow(self, *args):  # noqa: N802 - the name of Windows
        return 1

    def SetWindowPos(self, *args):  # noqa: N802 - the name of Windows
        return 1

    def SetWindowRgn(self, *args):  # noqa: N802 - the name of Windows
        return 1

    def PeekMessageW(self, *args):  # noqa: N802 - the name of Windows
        return 0

    def TranslateMessage(self, *args):  # noqa: N802 - the name of Windows
        return 0

    def DispatchMessageW(self, *args):  # noqa: N802 - the name of Windows
        return 0

    def DestroyWindow(self, *args):  # noqa: N802 - the name of Windows
        return 1

    def DefWindowProcW(self, *args):  # noqa: N802 - the name of Windows
        return 0


class _FakeGdi32:
    def CreateSolidBrush(self, *args):  # noqa: N802 - the name of Windows
        return 1

    def CreateEllipticRgn(self, *args):  # noqa: N802 - the name of Windows
        return 1


class _FakeKernel32:
    def GetModuleHandleW(self, *args):  # noqa: N802 - the name of Windows
        return 1


class MarkerClassTests(unittest.TestCase):
    """The class of the window is registered once."""

    def setUp(self) -> None:
        screen_marker._CLASS_ATOM = 0
        screen_marker._CALLBACK = None
        self.user32 = _FakeUser32()

    def test_the_class_of_the_window_is_registered_only_once(self) -> None:
        for _ in range(3):
            screen_marker.show_marker(
                10, 10, 60, 1, user32=self.user32, gdi32=_FakeGdi32(),
                kernel32=_FakeKernel32(),
            )

        self.assertEqual(len(self.user32.registered), 1)

    def test_the_callback_stays_alive_after_the_marker_is_shown(self) -> None:
        screen_marker.show_marker(
            10, 10, 60, 1, user32=self.user32, gdi32=_FakeGdi32(),
            kernel32=_FakeKernel32(),
        )

        self.assertIsNotNone(screen_marker._CALLBACK)


class MarkerRealTests(unittest.TestCase):
    """The circle is shown twice on the real Windows."""

    def test_showing_the_circle_twice_does_not_fall_over(self) -> None:
        script = (
            "import gc, sys\n"
            f"sys.path.insert(0, {str(SOURCE)!r})\n"
            "from standalone.screen_marker import show_marker\n"
            "show_marker(100, 100, 60, 200)\n"
            "gc.collect()\n"
            "show_marker(120, 120, 60, 200)\n"
            "print('ok')\n"
        )
        result = subprocess.run(
            [sys.executable, "-c", script],
            capture_output=True,
            text=True,
            timeout=60,
        )

        self.assertEqual(result.returncode, 0, result.stderr[-800:])
        self.assertIn("ok", result.stdout)


if __name__ == "__main__":
    unittest.main()
