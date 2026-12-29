"""The capture of a point on the screen (POC_027A).

The settings window is put away while the user clicks on the screen, so
the click lands on the program the user wants.  The time that is left is
shown, and the window comes back afterwards.
"""

from __future__ import annotations

from pathlib import Path
import sys
import tempfile
import unittest


SOURCE = Path(__file__).resolve().parents[1] / "source"
sys.path.insert(0, str(SOURCE))

from standalone import screen_capture
from standalone.web_api import ApiContext, handle_request


class _Request:
    """Minimal request stand-in for the API handler."""

    def __init__(self, method: str, path: str, body: bytes = b"") -> None:
        self.command = method
        self.path = path
        self.rfile = _Body(body)
        self.headers = {"Content-Length": str(len(body))}


class _Body:
    def __init__(self, payload: bytes) -> None:
        self._payload = payload

    def read(self, size: int = -1) -> bytes:
        return self._payload


class CaptureWithCountdownTests(unittest.TestCase):
    """The window is put away, and the time that is left is shown."""

    def setUp(self) -> None:
        self._temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self._temporary.cleanup)
        root = Path(self._temporary.name)
        self.config_path = root / "xiaomi.json"
        self.keys_path = root / "xiaomi_keys.json"
        self.config_path.write_text("{}", encoding="utf-8")
        self.keys_path.write_text("{}", encoding="utf-8")
        self.shown = []
        self.overlays = []

        class _Overlay:
            def __init__(self, seconds: int) -> None:
                self.seconds = seconds

            def close(self) -> None:
                return None

        def overlay(seconds: int):
            self.overlays.append(seconds)
            return _Overlay(seconds)

        self.context = ApiContext(
            config_path=self.config_path,
            keys_path=self.keys_path,
            log_dir=root / "logs",
            set_window_visible=lambda visible: self.shown.append(visible) or True,
            capture_overlay=overlay,
        )

    def _call(self, method: str, path: str, body: bytes = b""):
        status, payload = handle_request(_Request(method, path, body), self.context)
        return status, payload.decode("utf-8")

    def test_the_window_is_put_away_and_shown_again(self) -> None:
        calls = []
        original = screen_capture.capture_click_position_with_countdown

        def fake(timeout=screen_capture.DEFAULT_TIMEOUT_S, **kwargs):
            calls.append(timeout)
            return {"x": 10, "y": 20, "captured": True, "remaining": 3}

        screen_capture.capture_click_position_with_countdown = fake
        self.addCleanup(
            setattr,
            screen_capture,
            "capture_click_position_with_countdown",
            original,
        )

        status, payload = self._call("POST", "/api/screen/capture", b"{}")

        self.assertEqual(status, 200)
        self.assertIn('"captured": true', payload)
        # The window goes away first, and it comes back afterwards.
        self.assertEqual(self.shown, [False, True])

    def test_the_time_that_is_left_is_shown(self) -> None:
        """The window that shows the time is given to the capture."""

        original = screen_capture.capture_click_position_with_countdown
        seen = {}

        def fake(timeout=screen_capture.DEFAULT_TIMEOUT_S, **kwargs):
            seen.update(kwargs)
            seen["timeout"] = timeout
            return {"x": 1, "y": 2, "captured": True, "remaining": 4}

        screen_capture.capture_click_position_with_countdown = fake
        self.addCleanup(
            setattr,
            screen_capture,
            "capture_click_position_with_countdown",
            original,
        )

        self._call("POST", "/api/screen/capture", b'{"timeout": 8}')

        self.assertEqual(seen.get("timeout"), 8.0)
        self.assertIs(seen.get("overlay"), self.context.capture_overlay)

    def test_the_window_comes_back_when_the_capture_fails(self) -> None:
        original = screen_capture.capture_click_position_with_countdown

        def fake(timeout=screen_capture.DEFAULT_TIMEOUT_S, **kwargs):
            raise OSError("the hook could not be set")

        screen_capture.capture_click_position_with_countdown = fake
        self.addCleanup(
            setattr,
            screen_capture,
            "capture_click_position_with_countdown",
            original,
        )

        status, _payload = self._call("POST", "/api/screen/capture", b"{}")

        self.assertEqual(status, 500)
        self.assertEqual(self.shown, [False, True])

    def test_the_time_that_is_left_is_in_the_answer(self) -> None:
        original = screen_capture.capture_click_position_with_countdown

        def fake(timeout=screen_capture.DEFAULT_TIMEOUT_S, **kwargs):
            return {"x": 5, "y": 6, "captured": True, "remaining": 2}

        screen_capture.capture_click_position_with_countdown = fake
        self.addCleanup(
            setattr,
            screen_capture,
            "capture_click_position_with_countdown",
            original,
        )

        _status, payload = self._call("POST", "/api/screen/capture", b"{}")

        self.assertIn('"remaining": 2', payload)


if __name__ == "__main__":
    unittest.main()
