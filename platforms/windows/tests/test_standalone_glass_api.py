from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock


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


    def test_the_pictures_are_filtered(self) -> None:
        # 既存の photo.jpg は名前の規則外なので、一覧には入るが日付では
        # 探せない。	test_the_pictures_are_filtered_by_the_date で確かめる。
        (self.captures / "ble_20261226_010000.jpg").write_bytes(b"\xff\xd8\xff\xd9")
        (self.captures / "ocr_20261226_020000.jpg").write_bytes(b"\xff\xd8\xff\xd9")
        body = json.dumps({"kind": "ocr"}).encode("utf-8")
        status, payload = self._call("POST", "/api/glass/captures/query", body)
        self.assertEqual(status, 200)
        data = payload["data"]
        self.assertEqual(
            [item["name"] for item in data["captures"]], ["ocr_20261226_020000.jpg"]
        )
        self.assertEqual(data["total"], 3)
        self.assertEqual(data["shown"], 1)

    def test_the_pictures_are_filtered_by_the_date(self) -> None:
        # 規則外の photo.jpg は時刻が分からないので、日付では出ない
        (self.captures / "ocr_20261225_010000.jpg").write_bytes(b"\xff\xd8\xff\xd9")
        (self.captures / "ocr_20261226_010000.jpg").write_bytes(b"\xff\xd8\xff\xd9")
        body = json.dumps(
            {"date_from": "2026-12-26", "date_to": "2026-12-26"}
        ).encode("utf-8")
        status, payload = self._call("POST", "/api/glass/captures/query", body)
        self.assertEqual(status, 200)
        self.assertEqual(
            [item["name"] for item in payload["data"]["captures"]],
            ["ocr_20261226_010000.jpg"],
        )

    def test_the_kinds_are_counted(self) -> None:
        (self.captures / "ble_20261226_010000.jpg").write_bytes(b"\xff\xd8\xff\xd9")
        (self.captures / "ocr_20261226_020000.jpg").write_bytes(b"\xff\xd8\xff\xd9")
        status, payload = self._call(
            "POST", "/api/glass/captures/query", b"{}"
        )
        self.assertEqual(status, 200)
        self.assertEqual(payload["data"]["kinds"], {"ble": 1, "ocr": 1})

    def test_many_pictures_are_deleted_at_once(self) -> None:
        first = self.captures / "ble_20261226_010000.jpg"
        second = self.captures / "ocr_20261226_020000.jpg"
        first.write_bytes(b"\xff\xd8\xff\xd9")
        second.write_bytes(b"\xff\xd8\xff\xd9")
        body = json.dumps(
            {"names": [first.name, second.name, "nothing.jpg"]}
        ).encode("utf-8")
        status, payload = self._call("POST", "/api/glass/captures/delete", body)
        self.assertEqual(status, 200)
        data = payload["data"]
        self.assertEqual(sorted(data["deleted"]), sorted([first.name, second.name]))
        self.assertEqual(data["missing"], ["nothing.jpg"])
        self.assertFalse(first.exists())
        self.assertFalse(second.exists())

    def test_a_name_that_leaves_the_folder_is_not_deleted(self) -> None:
        body = json.dumps({"names": ["..%2Fglass.json"]}).encode("utf-8")
        status, payload = self._call("POST", "/api/glass/captures/delete", body)
        self.assertEqual(status, 200)
        self.assertEqual(payload["data"]["deleted"], [])
        self.assertEqual(payload["data"]["missing"], ["..%2Fglass.json"])
        self.assertTrue(self.glass_config.exists())


    def test_the_agent_of_the_glasses_is_tested(self) -> None:
        from standalone import glass_bridge

        answer = {
            "cli": "C:/fake/claude.cmd",
            "found": True,
            "answer": "pong",
            "seconds": 1.5,
            "model": "sonnet",
            "error": "",
        }
        with mock.patch.object(glass_bridge, "test_agent", return_value=answer):
            status, payload = self._call("POST", "/api/glass/agent/test", b"{}")
        self.assertEqual(status, 200)
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["data"]["answer"], "pong")
        self.assertTrue(payload["data"]["found"])

    def test_the_agent_test_says_when_the_bridge_is_silent(self) -> None:
        # The bridge of the glasses does not answer when it is not
        # running, so the test has to say so and not look like a success.
        from standalone import glass_bridge

        with mock.patch.object(glass_bridge, "test_agent", return_value={}):
            status, payload = self._call("POST", "/api/glass/agent/test", b"{}")
        self.assertEqual(status, 200)
        self.assertFalse(payload["data"]["found"])
        self.assertTrue(payload["data"]["error"])

    def test_a_picture_is_saved_where_the_user_wants(self) -> None:
        with mock.patch.object(
            self.context, "save_picture", return_value="D:\\pictures\\photo.jpg"
        ) as saver:
            body = json.dumps({"name": "ocr_20261226_023257.jpg"}).encode("utf-8")
            status, payload = self._call("POST", "/api/glass/captures/save", body)
        self.assertEqual(status, 200)
        self.assertEqual(payload["data"]["path"], "D:\\pictures\\photo.jpg")
        saver.assert_called_once_with("ocr_20261226_023257.jpg")

    def test_a_picture_that_cannot_be_saved_is_reported(self) -> None:
        with mock.patch.object(self.context, "save_picture", return_value=""):
            body = json.dumps({"name": "ocr_20261226_023257.jpg"}).encode("utf-8")
            status, payload = self._call("POST", "/api/glass/captures/save", body)
        self.assertEqual(status, 200)
        self.assertEqual(payload["data"]["path"], "")

    def test_the_words_of_the_error_carry_a_key(self) -> None:
        # The window says the error in the language of the user, so the
        # server sends the key of the words with it.
        status, payload = self._call("POST", "/api/glass/captures/save", b"{}")

        self.assertEqual(status, 400)
        self.assertTrue(payload["error_key"])
        self.assertEqual(payload["error_key"], "api.error.noPictureName")

    def test_a_picture_without_a_name_is_refused(self) -> None:
        status, payload = self._call("POST", "/api/glass/captures/save", b"{}")
        self.assertEqual(status, 400)
        self.assertFalse(payload["ok"])


if __name__ == "__main__":
    unittest.main()
