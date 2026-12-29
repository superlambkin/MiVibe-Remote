"""The capture of a click with the countdown of the seconds (POC_027A).

The wait itself is the one of capture_click_position.  The tests here
only look at what happens around it: the overlay is opened with the
seconds of the wait, it is closed on every way out, and the seconds
that were left are told with the position.
"""

from __future__ import annotations

from pathlib import Path
import sys
import unittest


SOURCE = Path(__file__).resolve().parents[1] / "source"
sys.path.insert(0, str(SOURCE))

from standalone.screen_capture import (
    BUTTON_DOWN,
    DEFAULT_TIMEOUT_S,
    capture_click_position_with_countdown,
)


class _OverlayFactory:
    """A stand-in for the overlay that remembers what happened to it."""

    def __init__(self, remaining: int = 7) -> None:
        self.seconds: float | None = None
        self.opened = 0
        self.closed = 0
        self._remaining = remaining

    def __call__(self, seconds: float) -> "_OverlayFactory":
        self.seconds = seconds
        self.opened += 1
        return self

    def remaining(self) -> int:
        return self._remaining

    def close(self) -> None:
        self.closed += 1


class CaptureWithCountdownTests(unittest.TestCase):
    def test_a_click_returns_the_position_and_the_seconds_left(self) -> None:
        positions = iter([(10, 20), (30, 40)])
        states = iter([0, 0, BUTTON_DOWN])
        factory = _OverlayFactory(remaining=7)

        result = capture_click_position_with_countdown(
            timeout=5.0,
            position=lambda: next(positions),
            button_state=lambda: next(states),
            sleep=lambda _seconds: None,
            window_of=lambda _x, _y: {
                "window_class": "TheClass",
                "window_title": "TheTitle",
            },
            overlay=factory,
        )

        self.assertEqual(result["x"], 30)
        self.assertEqual(result["y"], 40)
        self.assertTrue(result["captured"])
        self.assertEqual(result["button"], "right")
        self.assertEqual(result["window_class"], "TheClass")
        self.assertEqual(result["window_title"], "TheTitle")
        # The seconds that were left when the click came are told, so
        # the screen can say how long the user had.
        self.assertEqual(result["remaining"], 7)

    def test_the_overlay_is_opened_with_the_whole_wait(self) -> None:
        positions = iter([(10, 20), (30, 40)])
        states = iter([0, 0, BUTTON_DOWN])
        factory = _OverlayFactory()

        capture_click_position_with_countdown(
            timeout=DEFAULT_TIMEOUT_S,
            position=lambda: next(positions),
            button_state=lambda: next(states),
            sleep=lambda _seconds: None,
            overlay=factory,
        )

        self.assertEqual(factory.opened, 1)
        self.assertEqual(factory.seconds, DEFAULT_TIMEOUT_S)

    def test_a_timeout_closes_the_overlay_and_tells_zero_left(self) -> None:
        factory = _OverlayFactory(remaining=0)

        result = capture_click_position_with_countdown(
            timeout=0.0,
            position=lambda: (7, 8),
            button_state=lambda: 0,
            sleep=lambda _seconds: None,
            overlay=factory,
        )

        self.assertFalse(result["captured"])
        self.assertEqual(result["x"], 7)
        self.assertEqual(result["y"], 8)
        self.assertEqual(result["remaining"], 0)
        self.assertEqual(factory.seconds, 0.0)
        self.assertEqual(factory.closed, 1)

    def test_the_overlay_is_closed_on_a_click(self) -> None:
        positions = iter([(10, 20), (30, 40)])
        states = iter([0, 0, BUTTON_DOWN])
        factory = _OverlayFactory()

        capture_click_position_with_countdown(
            timeout=5.0,
            position=lambda: next(positions),
            button_state=lambda: next(states),
            sleep=lambda _seconds: None,
            overlay=factory,
        )

        self.assertEqual(factory.closed, 1)

    def test_the_overlay_is_closed_when_the_capture_raises(self) -> None:
        factory = _OverlayFactory()

        def broken() -> tuple[int, int]:
            raise OSError("the pointer is gone")

        with self.assertRaises(OSError):
            capture_click_position_with_countdown(
                timeout=5.0,
                position=broken,
                button_state=lambda: 0,
                sleep=lambda _seconds: None,
                overlay=factory,
            )

        self.assertEqual(factory.closed, 1)

    def test_the_wait_without_an_overlay_still_works(self) -> None:
        # The overlay is a bonus of the screen: the factory that is used
        # when none is given is the real one, and the wait stays the
        # same as before.
        states = iter([0, 0, BUTTON_DOWN])

        result = capture_click_position_with_countdown(
            timeout=5.0,
            position=lambda: (3, 4),
            button_state=lambda: next(states),
            sleep=lambda _seconds: None,
        )

        self.assertTrue(result["captured"])
        self.assertEqual(result["x"], 3)
        # The countdown just began, so the whole wait was still ahead.
        self.assertEqual(result["remaining"], 5)


if __name__ == "__main__":
    unittest.main()
