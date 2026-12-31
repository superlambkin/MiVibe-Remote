"""The window of a place of the screen is found.

The click goes to the window that is in front, so the window of the
place has to be known.  The place of a click is remembered with the
window it belongs to, so the tap can bring that window to the front
before it clicks.
"""

from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest


SOURCE = Path(__file__).resolve().parents[1] / "source"
sys.path.insert(0, str(SOURCE))

from standalone import screen_capture
from standalone import web_api


class _Body:
    """The body of the request."""

    def __init__(self, data: bytes) -> None:
        self._data = data

    def read(self, size: int = -1) -> bytes:
        return self._data


class _Request:
    """A request that the API can answer."""

    def __init__(self, method: str, path: str, body: bytes = b"") -> None:
        self.command = method
        self.path = path
        self.rfile = _Body(body)
        self.headers = {"Content-Length": str(len(body))}
        self.client_address = ("127.0.0.1", 12345)


class ScreenWindowTests(unittest.TestCase):
    """The window that is at a place of the screen is told."""

    def setUp(self) -> None:
        self._temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self._temporary.cleanup)

    def _context(self) -> web_api.ApiContext:
        root = Path(self._temporary.name)
        config_path = root / "xiaomi.json"
        config_path.write_text(json.dumps({"address": "AA:BB"}), encoding="utf-8")
        log_dir = root / "logs"
        log_dir.mkdir(parents=True, exist_ok=True)
        return web_api.ApiContext(
            config_path=config_path,
            keys_path=root / "xiaomi_keys.json",
            log_dir=log_dir,
        )

    def _call(self, request: _Request) -> tuple:
        status, payload = web_api.handle_request(request, self._context())
        return status, json.loads(payload.decode("utf-8"))

    def test_the_window_of_a_place_is_served(self) -> None:
        """The route tells the window that is at the place."""

        request = _Request(
            "POST",
            "/api/screen/window",
            json.dumps({"x": 2835, "y": 700}).encode("utf-8"),
        )

        status, payload = self._call(request)

        self.assertEqual(status, 200)
        self.assertTrue(payload["ok"])
        self.assertIn("window_class", payload["data"])
        self.assertIn("window_title", payload["data"])

    def test_a_place_without_a_window_is_told(self) -> None:
        """A place that has no window is answered with empty names."""

        request = _Request(
            "POST",
            "/api/screen/window",
            json.dumps({"x": 2835, "y": 700}).encode("utf-8"),
        )

        def no_window(x: int, y: int) -> dict:
            return {"window_class": "", "window_title": ""}

        original = screen_capture.window_at
        screen_capture.window_at = no_window
        try:
            status, payload = self._call(request)
        finally:
            screen_capture.window_at = original

        self.assertEqual(status, 200)
        self.assertEqual(payload["data"]["window_class"], "")
        self.assertEqual(payload["data"]["window_title"], "")


if __name__ == "__main__":
    unittest.main()
