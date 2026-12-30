"""The Wi-Fi of the glasses can be connected from the screen.

The glasses are reached over Bluetooth, and their pictures come over
Wi-Fi.  So the screen has a button that opens the Wi-Fi of the glasses
and connects this machine to it.  The button is only there when the
glasses answer over Bluetooth, because without that there is nothing to
connect to.
"""

from __future__ import annotations

from pathlib import Path
import sys
import tempfile
import unittest


SOURCE = Path(__file__).resolve().parents[1] / "source"
sys.path.insert(0, str(SOURCE))

from standalone import glass_bridge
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


class GlassWifiConnectTests(unittest.TestCase):
    """The Wi-Fi of the glasses can be opened and closed from the screen."""

    def setUp(self) -> None:
        self._temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self._temporary.cleanup)
        root = Path(self._temporary.name)
        self.config_path = root / "xiaomi.json"
        self.keys_path = root / "xiaomi_keys.json"
        self.config_path.write_text("{}", encoding="utf-8")
        self.keys_path.write_text("{}", encoding="utf-8")
        self.asked: list[tuple] = []

        def fake_ask(path, payload=None, method="GET", timeout=2.0, ignore_the_cache=False):
            self.asked.append((path, method))
            if path == "/wifi/connect":
                return {
                    "ok": True,
                    "data": {
                        "ok": True,
                        "ssid": "DH-wI-7587",
                        "interface": "WLAN",
                        "host": "http://192.168.1.254",
                    },
                }
            if path == "/wifi/disconnect":
                return {"ok": True, "data": {"ok": True, "interface": "WLAN"}}
            return None

        self.original = glass_bridge._ask_json
        glass_bridge._ask_json = fake_ask
        self.addCleanup(setattr, glass_bridge, "_ask_json", self.original)
        self.context = ApiContext(
            config_path=self.config_path,
            keys_path=self.keys_path,
            log_dir=root / "logs",
        )

    def _call(self, method: str, path: str):
        status, payload = handle_request(_Request(method, path, b""), self.context)
        return status, payload.decode("utf-8")

    def test_the_wifi_of_the_glasses_can_be_connected(self) -> None:
        status, payload = self._call("POST", "/api/glass/wifi/connect")

        self.assertEqual(status, 200)
        self.assertIn("DH-wI-7587", payload)
        self.assertIn(("/wifi/connect", "POST"), self.asked)

    def test_the_wifi_of_the_glasses_can_be_closed(self) -> None:
        status, payload = self._call("POST", "/api/glass/wifi/disconnect")

        self.assertEqual(status, 200)
        self.assertIn(("/wifi/disconnect", "POST"), self.asked)

    def test_a_bridge_that_does_not_answer_says_so(self) -> None:
        glass_bridge._ask_json = lambda *a, **k: None

        status, payload = self._call("POST", "/api/glass/wifi/connect")

        self.assertEqual(status, 200)
        self.assertIn("ブリッジ", payload)


if __name__ == "__main__":
    unittest.main()
