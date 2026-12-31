"""The screen can ask the glasses for a fresh answer.

The state of the glasses goes stale, so the screen shows the last
answer and the user can ask for a new one with a click.  The answer
says whether the glasses answer over Bluetooth and whether this
machine is on their network.
"""

from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest


SOURCE = Path(__file__).resolve().parents[1] / "source"
sys.path.insert(0, str(SOURCE))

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


class GlassesStateTests(unittest.TestCase):
    """The state of the glasses is in the state of the screen."""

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
            glasses_wifi=lambda: {
                "connected": True,
                "ssid": "MaayaKentoLab_5G",
                "interface": "WLAN",
                "bluetooth_connected": True,
            },
        )

    def _call(self, method: str, path: str, body: bytes = b""):
        request = _Request(method, path, body)
        status, payload = web_api.handle_request(request, self._context())
        return status, json.loads(payload.decode("utf-8"))

    def test_the_state_says_the_wifi_of_the_glasses(self) -> None:
        """The state carries the network of the glasses."""

        status, payload = self._call("GET", "/api/state")

        self.assertEqual(status, 200)
        state = payload["data"]
        self.assertIn("glasses_wifi", state)
        self.assertEqual(state["glasses_wifi"]["ssid"], "MaayaKentoLab_5G")
        self.assertIs(state["glasses_wifi"]["bluetooth_connected"], True)

    def test_the_glasses_can_be_asked_again(self) -> None:
        """The screen can ask the glasses for a new answer."""

        status, payload = self._call("POST", "/api/glass/refresh", b"{}")

        self.assertEqual(status, 200)
        self.assertTrue(payload["ok"])
        self.assertIn("data", payload)


if __name__ == "__main__":
    unittest.main()
