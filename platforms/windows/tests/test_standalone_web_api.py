from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest


SOURCE = Path(__file__).resolve().parents[1] / "source"
sys.path.insert(0, str(SOURCE))

from standalone.web_api import (
    ApiContext,
    build_state,
    handle_request,
)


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


class _Foreground:
    def __init__(self, process: str, title: str) -> None:
        self.process = process
        self.title = title
        self.executable = f"C:\\Program Files\\{process}"


def _context(temporary: str, calls: list | None = None) -> ApiContext:
    root = Path(temporary)
    config_path = root / "xiaomi.json"
    keys_path = root / "xiaomi_keys.json"
    config_path.write_text(
        json.dumps({"address": "AA:BB", "voice": {"text_mode": True}}),
        encoding="utf-8",
    )
    keys_path.write_text(
        json.dumps({"button_bindings": {"power": [{"type": "command"}]}}),
        encoding="utf-8",
    )
    log_dir = root / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)

    def run_action(actions):
        if calls is not None:
            calls.append(actions)
        return "打开应用：Obsidian.exe"

    applied: list[str] = []

    context = ApiContext(
        config_path=config_path,
        keys_path=keys_path,
        log_dir=log_dir,
        worker_status=lambda: {"bridge_alive": True, "audio_alive": False},
        run_action=run_action,
        foreground_app=lambda: _Foreground("Obsidian.exe", "Obsidian"),
        apply_preset=lambda preset: applied.append(preset) or preset,
        cycle_preset=lambda: 'codex',
        available_presets=lambda: ["codex", "workbuddy", "wechat", "qianwen"],
        autostart_command=lambda: '"C:\\app\\pythonw.exe" "C:\\app\\main.py" --minimized',
    )
    context.applied = applied
    return context


class StateTests(unittest.TestCase):
    def test_state_contains_config_bindings_and_status(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            context = _context(temporary)
            state = build_state(context)

        self.assertEqual(state["config"]["address"], "AA:BB")
        self.assertIn("power", state["bindings"]["button_bindings"])
        self.assertTrue(state["status"]["bridge_alive"])
        self.assertFalse(state["autostart"]["enabled"])
        self.assertIn("pythonw.exe", state["autostart"]["command"])


class RequestHandlingTests(unittest.TestCase):
    def setUp(self) -> None:
        self._temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self._temporary.cleanup)
        self.calls: list = []
        self.context = _context(self._temporary.name, self.calls)

    def _call(self, method: str, path: str, body: bytes = b""):
        request = _Request(method, path, body)
        status, payload = handle_request(request, self.context)
        return status, json.loads(payload.decode("utf-8"))

    def test_unknown_route_is_rejected(self) -> None:
        status, payload = self._call("GET", "/api/nothing")
        self.assertEqual(status, 404)
        self.assertFalse(payload["ok"])

    def test_state_is_served(self) -> None:
        status, payload = self._call("GET", "/api/state")
        self.assertEqual(status, 200)
        self.assertTrue(payload["ok"])
        self.assertIn("config", payload["data"])

    def test_missing_body_is_rejected(self) -> None:
        status, payload = self._call("POST", "/api/config", b"")
        self.assertEqual(status, 400)
        self.assertFalse(payload["ok"])

    def test_invalid_json_is_rejected(self) -> None:
        status, payload = self._call("POST", "/api/config", b"{not json")
        self.assertEqual(status, 400)

    def test_config_is_saved(self) -> None:
        body = json.dumps({"config": {"address": "CC:DD"}}).encode("utf-8")
        status, payload = self._call("POST", "/api/config", body)

        self.assertEqual(status, 200)
        self.assertTrue(payload["ok"])
        saved = json.loads(self.context.config_path.read_text(encoding="utf-8"))
        self.assertEqual(saved["address"], "CC:DD")

    def test_voice_settings_are_validated(self) -> None:
        body = json.dumps(
            {"config": {"address": "CC:DD", "voice": {"asr_url": "nope"}}}
        ).encode("utf-8")
        status, payload = self._call("POST", "/api/config", body)

        self.assertEqual(status, 400)
        self.assertFalse(payload["ok"])
        saved = json.loads(self.context.config_path.read_text(encoding="utf-8"))
        self.assertEqual(saved.get("address"), "AA:BB")

    def test_bindings_are_saved(self) -> None:
        body = json.dumps(
            {"bindings": {"button_bindings": {"power": [{"type": "hotkey"}]}}}
        ).encode("utf-8")
        status, payload = self._call("POST", "/api/bindings", body)

        self.assertEqual(status, 200)
        saved = json.loads(self.context.keys_path.read_text(encoding="utf-8"))
        self.assertEqual(
            saved["button_bindings"]["power"], [{"type": "hotkey"}]
        )

    def test_action_test_reports_the_result(self) -> None:
        body = json.dumps({"button": "power"}).encode("utf-8")
        status, payload = self._call("POST", "/api/action/test", body)

        self.assertEqual(status, 200)
        self.assertTrue(payload["ok"])
        self.assertIn("Obsidian.exe", payload["data"]["summary"])
        self.assertEqual(len(self.calls), 1)

    def test_action_test_rejects_an_unknown_button(self) -> None:
        body = json.dumps({"button": "nope"}).encode("utf-8")
        status, payload = self._call("POST", "/api/action/test", body)
        self.assertEqual(status, 400)

    def test_a_preset_cycle_action_switches_the_profile(self) -> None:
        self.context.keys_path.write_text(
            json.dumps(
                {
                    "button_bindings": {
                        "tv": [{"type": "preset_cycle", "label": "循环切换预设"}]
                    }
                }
            ),
            encoding="utf-8",
        )
        body = json.dumps({"button": "tv"}).encode("utf-8")
        status, payload = self._call("POST", "/api/action/test", body)

        self.assertEqual(status, 200)
        self.assertIn("codex", payload["data"]["summary"])

    def test_autostart_can_be_switched_off(self) -> None:
        body = json.dumps({"enabled": False}).encode("utf-8")
        status, payload = self._call("POST", "/api/autostart", body)
        self.assertEqual(status, 200)
        self.assertFalse(payload["data"]["enabled"])

    def test_preset_can_be_activated(self) -> None:
        body = json.dumps({"preset": "obsidian"}).encode("utf-8")
        status, payload = self._call("POST", "/api/preset/activate", body)

        self.assertEqual(status, 200)
        self.assertEqual(payload["data"]["preset"], "obsidian")
        self.assertIn("obsidian", self.context.applied)

    def test_available_presets_are_listed(self) -> None:
        status, payload = self._call("GET", "/api/presets")

        self.assertEqual(status, 200)
        self.assertIn("codex", payload["data"]["presets"])

    def test_the_foreground_application_is_reported(self) -> None:
        status, payload = self._call("GET", "/api/foreground")

        self.assertEqual(status, 200)
        self.assertEqual(payload["data"]["process"], "Obsidian.exe")
        self.assertIn("presets", payload["data"])

    def test_a_custom_profile_can_be_created(self) -> None:
        body = json.dumps({"name": "Obsidian"}).encode("utf-8")
        status, payload = self._call("POST", "/api/preset/create", body)

        self.assertEqual(status, 200)
        self.assertEqual(payload["data"]["name"], "Obsidian")
        self.assertTrue(payload["data"]["id"].startswith("custom_"))

    def test_an_empty_profile_name_is_rejected(self) -> None:
        body = json.dumps({"name": "  "}).encode("utf-8")
        status, payload = self._call("POST", "/api/preset/create", body)
        self.assertEqual(status, 400)

    def test_a_custom_profile_can_be_renamed(self) -> None:
        created = self._call(
            "POST", "/api/preset/create", json.dumps({"name": "A"}).encode()
        )[1]
        preset = created["data"]["id"]

        body = json.dumps({"preset": preset, "name": "B"}).encode("utf-8")
        status, payload = self._call("POST", "/api/preset/rename", body)

        self.assertEqual(status, 200)
        self.assertEqual(payload["data"]["name"], "B")

    def test_a_custom_profile_can_be_deleted(self) -> None:
        created = self._call(
            "POST", "/api/preset/create", json.dumps({"name": "A"}).encode()
        )[1]
        preset = created["data"]["id"]

        body = json.dumps({"preset": preset}).encode("utf-8")
        status, payload = self._call("POST", "/api/preset/delete", body)

        self.assertEqual(status, 200)
        self.assertNotIn(
            preset, [item["id"] for item in payload["data"]["presets"]]
        )

    def test_deleting_an_unknown_profile_is_rejected(self) -> None:
        body = json.dumps({"preset": "nope"}).encode("utf-8")
        status, _payload = self._call("POST", "/api/preset/delete", body)
        self.assertEqual(status, 404)


if __name__ == "__main__":
    unittest.main()
