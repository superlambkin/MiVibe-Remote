from __future__ import annotations

from pathlib import Path
import sys
import unittest


SOURCE = Path(__file__).resolve().parents[1] / "source"
sys.path.insert(0, str(SOURCE))

from standalone.screen_capture import (
    DEFAULT_TIMEOUT_S,
    MouseClickWatcher,
    capture_click_position,
)


class _Watcher:
    """A watcher that reports a click without a real mouse."""

    def __init__(self, position):
        self.position = position
        self.started = False
        self.stopped = False

    def start(self) -> bool:
        self.started = True
        return True

    def stop(self) -> None:
        self.stopped = True

    def wait(self, _timeout: float):
        return self.position


class CaptureClickPositionTests(unittest.TestCase):
    def test_the_default_wait_is_ten_seconds(self) -> None:
        self.assertEqual(DEFAULT_TIMEOUT_S, 10.0)

    def test_a_click_returns_the_position_of_the_pointer(self) -> None:
        watcher = _Watcher((30, 40))

        result = capture_click_position(timeout=5.0, watcher=watcher)

        self.assertEqual(result, {"x": 30, "y": 40, "captured": True})
        self.assertTrue(watcher.started)
        self.assertTrue(watcher.stopped)

    def test_a_timeout_returns_the_last_position(self) -> None:
        class _Silent:
            def start(self) -> bool:
                return False

            def stop(self) -> None:
                return None

            def wait(self, _timeout: float):
                return None

        result = capture_click_position(
            timeout=0.0,
            position=lambda: (7, 8),
            button_pressed=lambda: False,
            sleep=lambda _seconds: None,
            watcher=_Silent(),
        )

        self.assertEqual(result, {"x": 7, "y": 8, "captured": False})

    def test_a_hook_without_a_click_returns_the_last_position(self) -> None:
        result = capture_click_position(
            timeout=0.1,
            position=lambda: (5, 6),
            button_pressed=lambda: False,
            sleep=lambda _seconds: None,
            watcher=_Watcher(None),
        )

        self.assertEqual(result, {"x": 5, "y": 6, "captured": False})


if __name__ == "__main__":
    unittest.main()
