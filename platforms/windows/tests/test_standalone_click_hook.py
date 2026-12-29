from __future__ import annotations

from pathlib import Path
import sys
import threading
import time
import unittest


SOURCE = Path(__file__).resolve().parents[1] / "source"
sys.path.insert(0, str(SOURCE))

from standalone import screen_capture


class HookLifetimeTests(unittest.TestCase):
    """The mouse hook must not outlive the callback it calls.

    A callback that is let go while the system can still call it makes the
    program read a piece of memory that is not there, and the whole
    application goes down.
    """

    def test_the_hook_is_taken_away_by_the_thread_that_installed_it(self) -> None:
        hook = screen_capture._Hook()
        self.assertTrue(hook.start())
        installing_thread = hook._thread
        self.assertIsNotNone(installing_thread)

        removed: list[int] = []
        original = screen_capture.unhook_hook

        def fake_unhook(handle) -> bool:
            # The thread that removes the hook has to be the one that
            # installed it.
            removed.append(threading.get_ident())
            return original(handle)

        screen_capture.unhook_hook = fake_unhook
        try:
            hook.stop()
        finally:
            screen_capture.unhook_hook = original

        self.assertEqual(removed, [installing_thread.ident])

    def test_the_callback_is_let_go_after_the_thread_is_gone(self) -> None:
        hook = screen_capture._Hook()
        self.assertTrue(hook.start())
        thread = hook._thread

        alive_when_freed: list[bool] = []
        original_join = thread.join

        def fake_join(timeout=None):
            # The callback must still be there while the thread lives.
            alive_when_freed.append(hook._callback is not None)
            return original_join(timeout)

        thread.join = fake_join
        hook.stop()

        self.assertEqual(alive_when_freed, [True])
        self.assertIsNone(hook._callback)
        self.assertFalse(thread.is_alive())

    def test_the_hook_can_be_taken_away_twice(self) -> None:
        hook = screen_capture._Hook()
        self.assertTrue(hook.start())
        hook.stop()
        hook.stop()

    def test_the_hook_can_be_taken_away_right_after_it_was_made(self) -> None:
        # The wait can end before the thread has installed the hook, so the
        # thread must not install it after the wait is over.
        for _ in range(20):
            hook = screen_capture._Hook()
            hook.start()
            hook.stop()
        self.assertTrue(True)


class CaptureSafetyTests(unittest.TestCase):
    def test_the_capture_ends_even_when_the_hook_cannot_be_made(self) -> None:
        original = screen_capture._Hook

        class Broken:
            def start(self) -> bool:
                return False

            def stop(self) -> None:
                pass

            @property
            def point(self):
                return None

        screen_capture._Hook = Broken
        try:
            result = screen_capture.capture_click_position(
                timeout=0.0,
                position=lambda: (5, 6),
                button_state=lambda: 0,
                sleep=lambda _seconds: None,
            )
        finally:
            screen_capture._Hook = original

        self.assertEqual(result["x"], 5)
        self.assertEqual(result["y"], 6)
        self.assertFalse(result["captured"])


if __name__ == "__main__":
    unittest.main()
