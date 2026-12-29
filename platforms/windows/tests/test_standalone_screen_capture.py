from __future__ import annotations

from pathlib import Path
import sys
import unittest


SOURCE = Path(__file__).resolve().parents[1] / "source"
sys.path.insert(0, str(SOURCE))

from standalone.screen_capture import (
    BUTTON_DOWN,
    BUTTON_PRESSED,
    DEFAULT_TIMEOUT_S,
    capture_click_position,
    right_button_pressed,
)


def down(*_bits: int) -> int:
    """A state that tells that the button is held down."""

    return BUTTON_DOWN


def pressed(*_bits: int) -> int:
    """A state that tells that the button was pressed since the last call."""

    return BUTTON_PRESSED


class CaptureClickPositionTests(unittest.TestCase):
    def test_the_default_wait_is_ten_seconds(self) -> None:
        self.assertEqual(DEFAULT_TIMEOUT_S, 10.0)

    def test_a_click_returns_the_position_of_the_pointer(self) -> None:
        positions = iter([(10, 20), (30, 40)])
        states = iter([0, 0, BUTTON_DOWN])

        result = capture_click_position(
            timeout=5.0,
            position=lambda: next(positions),
            button_state=lambda: next(states),
            sleep=lambda _seconds: None,
            window_of=lambda _x, _y: {
                "window_class": "TheClass",
                "window_title": "TheTitle",
            },
        )

        self.assertEqual(result["x"], 30)
        self.assertEqual(result["y"], 40)
        self.assertTrue(result["captured"])
        self.assertEqual(result["button"], "right")
        # The window of the place is told, so the keys can go there.
        self.assertEqual(result["window_class"], "TheClass")
        self.assertEqual(result["window_title"], "TheTitle")

    def test_a_timeout_returns_the_last_position(self) -> None:
        result = capture_click_position(
            timeout=0.0,
            position=lambda: (7, 8),
            button_state=lambda: 0,
            sleep=lambda _seconds: None,
        )

        self.assertEqual(result["x"], 7)
        self.assertEqual(result["y"], 8)
        self.assertFalse(result["captured"])

    def test_the_button_of_the_click_is_reported(self) -> None:
        positions = iter([(10, 20), (30, 40)])
        states = iter([0, 0, BUTTON_DOWN])

        result = capture_click_position(
            timeout=5.0,
            position=lambda: next(positions),
            button_state=lambda: next(states),
            sleep=lambda _seconds: None,
        )

        self.assertEqual(result["button"], "right")

    def test_a_click_between_two_calls_is_not_missed(self) -> None:
        # The button was pressed and let go between two calls, so only the
        # low bit of the state tells that it happened.
        positions = iter([(10, 20), (30, 40)])
        states = iter([0, 0, BUTTON_PRESSED])

        result = capture_click_position(
            timeout=5.0,
            position=lambda: next(positions),
            button_state=lambda: next(states),
            sleep=lambda _seconds: None,
        )

        self.assertEqual(result["captured"], True)
        self.assertEqual(result["x"], 30)

    def test_an_older_click_does_not_end_the_wait(self) -> None:
        # The edge of an older click is cleared first, so the wait does not
        # end at once with a click that happened before it started.
        positions = iter([(1, 1), (2, 2), (3, 3), (4, 4)])
        states = iter([BUTTON_PRESSED, 0, 0, 0, BUTTON_DOWN])

        result = capture_click_position(
            timeout=5.0,
            position=lambda: next(positions),
            button_state=lambda: next(states),
            sleep=lambda _seconds: None,
        )

        self.assertEqual(result["captured"], True)
        self.assertEqual(result["x"], 4)

    def test_a_button_that_is_held_down_does_not_end_the_wait_at_once(self) -> None:
        # The button was already down when the wait began, so the edge
        # comes later and the wait keeps going.
        positions = iter([(1, 1), (2, 2), (3, 3), (30, 40)])
        states = iter([0, BUTTON_DOWN, BUTTON_DOWN, 0, BUTTON_DOWN])

        result = capture_click_position(
            timeout=5.0,
            position=lambda: next(positions),
            button_state=lambda: next(states),
            sleep=lambda _seconds: None,
        )

        self.assertEqual(result["captured"], True)
        self.assertEqual(result["x"], 30)

    def test_the_right_button_is_watched(self) -> None:
        # The click on the button of the screen would be caught by the
        # left button, so the right button is watched instead.
        import standalone.screen_capture as module

        source = Path(module.__file__).read_text(encoding="utf-8")

        self.assertIn("0x02", source)
        self.assertIn("right_button_state", source)

    def test_the_click_is_caught_with_a_hook(self) -> None:
        # The state of the mouse is not enough: a click that is made and
        # let go between two reads is missed, so a low level mouse hook
        # reports the point of the click.
        import standalone.screen_capture as module

        source = Path(module.__file__).read_text(encoding="utf-8")

        self.assertIn("SetWindowsHookExW", source)
        self.assertIn("WH_MOUSE_LL", source)
        self.assertIn("WM_RBUTTONDOWN", source)

    def test_the_hook_is_only_up_while_the_wait_lasts(self) -> None:
        import standalone.screen_capture as module

        source = Path(module.__file__).read_text(encoding="utf-8")

        # The hook is taken away when the wait is over, so it cannot take
        # the application down.
        self.assertIn("UnhookWindowsHookEx", source)
        self.assertIn("hook.stop()", source)


class MouseButtonTests(unittest.TestCase):
    def test_the_point_of_the_hook_is_used(self) -> None:
        # The hook knows the exact point of the click, so it is used
        # instead of the position of the pointer.
        import standalone.screen_capture as module

        class FakeHook:
            def __init__(self) -> None:
                self.point = (300, 400)
                self.stopped = False

            def start(self) -> bool:
                return True

            def stop(self) -> None:
                self.stopped = True

        fake = FakeHook()
        original = module._Hook
        module._Hook = lambda: fake
        try:
            result = module.capture_click_position(
                timeout=5.0,
                position=lambda: (1, 2),
                button_state=lambda: 0,
                sleep=lambda _seconds: None,
            )
        finally:
            module._Hook = original

        self.assertEqual(result["captured"], True)
        self.assertEqual(result["x"], 300)
        self.assertEqual(result["y"], 400)
        self.assertTrue(fake.stopped)

    def test_the_right_button_is_told_apart_from_the_left_one(self) -> None:
        import standalone.screen_capture as module

        class FakeUser32:
            def __init__(self) -> None:
                self.states: dict[int, int] = {}

            def GetAsyncKeyState(self, vk: int) -> int:
                return self.states.get(vk, 0)

        fake = FakeUser32()
        original = module.ctypes.windll.user32
        module.ctypes.windll.user32 = fake
        try:
            fake.states[0x01] = BUTTON_PRESSED
            fake.states[0x02] = 0
            self.assertFalse(module.right_button_pressed())

            fake.states[0x02] = BUTTON_PRESSED
            self.assertTrue(module.right_button_pressed())
            self.assertTrue(module.mouse_button_pressed())
        finally:
            module.ctypes.windll.user32 = original

    def test_the_state_of_the_right_button_is_read_with_one_call(self) -> None:
        # The low bit is cleared by the next call, so both bits have to be
        # read with one call.
        import standalone.screen_capture as module

        class FakeUser32:
            def __init__(self) -> None:
                self.calls = 0

            def GetAsyncKeyState(self, vk: int) -> int:
                self.calls += 1
                return BUTTON_DOWN | BUTTON_PRESSED

        fake = FakeUser32()
        original = module.ctypes.windll.user32
        module.ctypes.windll.user32 = fake
        try:
            state = module.right_button_state()
            self.assertEqual(fake.calls, 1)
            self.assertTrue(state & module.BUTTON_DOWN)
            self.assertTrue(state & module.BUTTON_PRESSED)
        finally:
            module.ctypes.windll.user32 = original


if __name__ == "__main__":
    unittest.main()
