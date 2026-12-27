from __future__ import annotations

from pathlib import Path
import sys
import unittest


SOURCE = Path(__file__).resolve().parents[1] / "source"
sys.path.insert(0, str(SOURCE))

from standalone.screen_capture import (
    DEFAULT_TIMEOUT_S,
    capture_click_position,
)


class CaptureClickPositionTests(unittest.TestCase):
    def test_the_default_wait_is_ten_seconds(self) -> None:
        self.assertEqual(DEFAULT_TIMEOUT_S, 10.0)

    def test_a_click_returns_the_position_of_the_pointer(self) -> None:
        positions = iter([(10, 20), (30, 40), (30, 40)])
        presses = iter([False, True])

        result = capture_click_position(
            timeout=5.0,
            position=lambda: next(positions),
            button_pressed=lambda: next(presses),
            sleep=lambda _seconds: None,
        )

        self.assertEqual(result, {"x": 30, "y": 40, "captured": True})

    def test_a_timeout_returns_the_last_position(self) -> None:
        result = capture_click_position(
            timeout=0.0,
            position=lambda: (7, 8),
            button_pressed=lambda: False,
            sleep=lambda _seconds: None,
        )

        self.assertEqual(result, {"x": 7, "y": 8, "captured": False})

    def test_no_hook_is_installed(self) -> None:
        # A low level mouse hook can take the application down, so the
        # capture only reads the mouse state.
        import standalone.screen_capture as module

        source = Path(module.__file__).read_text(encoding="utf-8")

        self.assertNotIn("SetWindowsHookEx", source)
        self.assertNotIn("WH_MOUSE_LL", source)


if __name__ == "__main__":
    unittest.main()
