from __future__ import annotations

import json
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
    def __init__(self, data: bytes) -> None:
        self._data = data

    def read(self, _size: int = -1) -> bytes:
        return self._data


class GlassRouteTests(unittest.TestCase):
    """The routes of the AI glasses of POC_028."""

    def setUp(self) -> None:
        self._temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self._temporary.cleanup)
        self.root = Path(self._temporary.name)
        self.glass_config = self.root / "glass.json"
        self.glass_config.write_text(
            json.dumps(
                {
                    "glasses": {"name": "HS600"},
                    "agent": {"save_captures_dir": str(self.root / "captures")},
                }
            ),
            encoding="utf-8",
        )
        self.captures = self.root / "captures"
        self.captures.mkdir()
        (self.captures / "photo.jpg").write_bytes(b"\xff\xd8\xff\xd9")

        self._old_config = glass_bridge.config_path
        self._old_captures = glass_bridge.captures_dir
        self._old_ask = glass_bridge._ask_json
        glass_bridge.config_path = lambda: self.glass_config
        glass_bridge.captures_dir = lambda config=None: self.captures
        glass_bridge._ask_json = lambda *args, **kwargs: None
        glass_bridge._offline_until = 0.0

        self.context = ApiContext(
            config_path=self.root / "xiaomi.json",
            keys_path=self.root / "xiaomi_keys.json",
            log_dir=self.root / "logs",
            worker_status=lambda: {"bridge_alive": True, "audio_alive": True},
            run_action=lambda actions: "ok",
            foreground_app=lambda: None,
            apply_preset=lambda preset: preset,
            cycle_preset=lambda: "codex",
            available_presets=lambda: ["codex"],
            autostart_command=lambda: "",
        )
        (self.root / "xiaomi.json").write_text("{}", encoding="utf-8")
        (self.root / "xiaomi_keys.json").write_text("{}", encoding="utf-8")
        (self.root / "logs").mkdir(exist_ok=True)

    def tearDown(self) -> None:
        glass_bridge.config_path = self._old_config
        glass_bridge.captures_dir = self._old_captures
        glass_bridge._ask_json = self._old_ask

    def _call(self, method: str, path: str, body: bytes = b""):
        request = _Request(method, path, body)
        status, payload = handle_request(request, self.context)
        return status, json.loads(payload.decode("utf-8"))

    def test_the_settings_are_served(self) -> None:
        status, payload = self._call("GET", "/api/glass/config")
        self.assertEqual(status, 200)
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["data"]["config"]["glasses"]["name"], "HS600")
        self.assertTrue(payload["data"]["available"])

    def test_the_settings_are_saved(self) -> None:
        body = json.dumps({"config": {"glasses": {"name": "HS600-B"}}}).encode("utf-8")
        status, payload = self._call("POST", "/api/glass/config", body)
        self.assertEqual(status, 200)
        self.assertEqual(payload["data"]["config"]["glasses"]["name"], "HS600-B")
        saved = json.loads(self.glass_config.read_text(encoding="utf-8"))
        self.assertEqual(saved["glasses"]["name"], "HS600-B")

    def test_a_body_without_settings_is_refused(self) -> None:
        status, payload = self._call("POST", "/api/glass/config", b"{}")
        self.assertEqual(status, 400)
        self.assertFalse(payload["ok"])

    def test_the_pictures_are_listed(self) -> None:
        status, payload = self._call("GET", "/api/glass/captures")
        self.assertEqual(status, 200)
        captures = payload["data"]["captures"]
        self.assertEqual([item["name"] for item in captures], ["photo.jpg"])
        self.assertEqual(str(self.captures), payload["data"]["captures_dir"])

    def test_a_picture_can_be_deleted(self) -> None:
        status, payload = self._call("DELETE", "/api/glass/captures/photo.jpg")
        self.assertEqual(status, 200)
        self.assertTrue(payload["ok"])
        self.assertFalse((self.captures / "photo.jpg").exists())

    def test_deleting_an_unknown_picture_is_refused(self) -> None:
        status, payload = self._call("DELETE", "/api/glass/captures/nothing.jpg")
        self.assertEqual(status, 404)
        self.assertFalse(payload["ok"])

    def test_a_name_that_leaves_the_folder_is_refused(self) -> None:
        status, payload = self._call("DELETE", "/api/glass/captures/..%2Fglass.json")
        self.assertEqual(status, 404)
        self.assertFalse(payload["ok"])


if __name__ == "__main__":
    unittest.main()
