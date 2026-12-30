"""The three things of the glasses can be tried from the screen.

The screen of the AI glasses has buttons to try the things that are
hard to believe without trying them: a picture over BLE, a picture over
Wi-Fi and the agent.  The bridge of the glasses is what does them, so
the program only asks the bridge.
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


class GlassTryTests(unittest.TestCase):
    """The screen can try the three things of the glasses."""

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
            if path == "/capture/ble":
                return {"ok": True, "data": {"ok": True, "name": "ble_x.jpg", "seconds": 1.5}}
            if path == "/capture/wifi":
                return {"ok": True, "data": {"ok": True, "name": "fullres_x.jpg", "seconds": 12.0}}
            if path == "/agent/ask":
                return {"ok": True, "data": {"answer": "はい", "model": "sonnet", "seconds": 1.1}}
            return None

        self.original = glass_bridge._ask_json
        glass_bridge._ask_json = fake_ask
        self.addCleanup(setattr, glass_bridge, "_ask_json", self.original)
        self.context = ApiContext(
            config_path=self.config_path,
            keys_path=self.keys_path,
            log_dir=root / "logs",
        )

    def _call(self, method: str, path: str, body: bytes = b""):
        status, payload = handle_request(_Request(method, path, body), self.context)
        return status, payload.decode("utf-8")

    def test_a_picture_over_ble_can_be_tried(self) -> None:
        status, payload = self._call("POST", "/api/glass/capture/ble", b"{}")

        self.assertEqual(status, 200)
        self.assertIn("ble_x.jpg", payload)
        self.assertIn(("/capture/ble", "POST"), self.asked)

    def test_a_picture_over_wifi_can_be_tried(self) -> None:
        status, payload = self._call("POST", "/api/glass/capture/wifi", b"{}")

        self.assertEqual(status, 200)
        self.assertIn("fullres_x.jpg", payload)
        self.assertIn(("/capture/wifi", "POST"), self.asked)

    def test_the_agent_can_be_asked(self) -> None:
        status, payload = self._call(
            "POST", "/api/glass/agent/ask", '{"question": "こんにちは"}'.encode("utf-8")
        )

        self.assertEqual(status, 200)
        self.assertIn("はい", payload)
        self.assertIn(("/agent/ask", "POST"), self.asked)

    def test_a_bridge_that_does_not_answer_says_so(self) -> None:
        glass_bridge._ask_json = lambda *a, **k: None

        status, payload = self._call("POST", "/api/glass/capture/ble", b"{}")

        self.assertEqual(status, 200)
        self.assertIn("ブリッジ", payload)
        self.assertIn('"ok": false', payload)


if __name__ == "__main__":
    unittest.main()
