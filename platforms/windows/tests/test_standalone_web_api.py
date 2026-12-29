from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest


SOURCE = Path(__file__).resolve().parents[1] / "source"
sys.path.insert(0, str(SOURCE))

from unittest import mock

from standalone import web_api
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

    def test_the_bluetooth_settings_of_windows_can_be_opened(self) -> None:
        # The pairing and the removal of a device is the work of Windows,
        # so the app leads the user to the settings of Windows.
        opened: list[str] = []

        with mock.patch.object(
            web_api.os, "startfile", side_effect=opened.append
        ):
            status, payload = self._call(
                "POST", "/api/system/bluetooth-settings", b"{}"
            )

        self.assertEqual(status, 200)
        self.assertTrue(payload["data"]["opened"])
        self.assertEqual(opened, ["ms-settings:bluetooth"])

    def test_action_test_reports_the_result(self) -> None:
        body = json.dumps({"button": "power"}).encode("utf-8")
        status, payload = self._call("POST", "/api/action/test", body)

        self.assertEqual(status, 200)
        self.assertTrue(payload["ok"])
        self.assertIn("Obsidian.exe", payload["data"]["summary"])
        self.assertEqual(len(self.calls), 1)

    def test_the_action_test_says_what_the_key_does(self) -> None:
        # The words of the action are made by the screen, so they are in
        # the language of the user.  The server only says what the key
        # does.
        self.context.keys_path.write_text(
            json.dumps(
                {
                    "button_bindings": {
                        "power": [
                            {
                                "type": "command",
                                "label": "Obsidian.exe",
                                "args": ["C:/apps/Obsidian.exe"],
                            }
                        ]
                    }
                }
            ),
            encoding="utf-8",
        )
        body = json.dumps({"button": "power"}).encode("utf-8")
        status, payload = self._call("POST", "/api/action/test", body)

        self.assertEqual(status, 200)
        action = payload["data"]["action"]
        self.assertEqual(action["type"], "command")
        self.assertEqual(action["label"], "Obsidian.exe")
        self.assertEqual(payload["data"]["path"], "C:/apps/Obsidian.exe")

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

    def test_the_keys_of_a_profile_can_be_cleared(self) -> None:
        # Every profile keeps its own keys, so they can be cleared one
        # profile at a time.
        self.context.keys_path.write_text(
            json.dumps(
                {
                    "button_bindings": {"power": [{"type": "hotkey"}]},
                    "preset_bindings": {
                        "music": {"power": [{"type": "hotkey"}]},
                        "other": {"up": [{"type": "click", "x": 1, "y": 2}]},
                    },
                }
            ),
            encoding="utf-8",
        )

        body = json.dumps({"preset": "music"}).encode("utf-8")
        status, payload = self._call("POST", "/api/preset/clear-keys", body)

        self.assertEqual(status, 200)
        keys = json.loads(self.context.keys_path.read_text(encoding="utf-8"))
        self.assertEqual(keys["preset_bindings"]["music"], {})
        # The other profile keeps its keys.
        self.assertEqual(len(keys["preset_bindings"]["other"]["up"]), 1)

    def test_the_keys_of_the_profile_in_use_are_cleared_too(self) -> None:
        self.context.keys_path.write_text(
            json.dumps(
                {
                    "button_bindings": {"power": [{"type": "hotkey"}]},
                    "preset_bindings": {"music": {"power": [{"type": "hotkey"}]}},
                }
            ),
            encoding="utf-8",
        )
        self.context.config_path.write_text(
            json.dumps({"active_preset": "music"}), encoding="utf-8"
        )

        body = json.dumps({"preset": "music"}).encode("utf-8")
        status, _payload = self._call("POST", "/api/preset/clear-keys", body)

        self.assertEqual(status, 200)
        keys = json.loads(self.context.keys_path.read_text(encoding="utf-8"))
        self.assertEqual(keys["button_bindings"], {})

    def test_an_unknown_profile_is_refused(self) -> None:
        body = json.dumps({"preset": "nope"}).encode("utf-8")
        status, _payload = self._call("POST", "/api/preset/clear-keys", body)
        self.assertEqual(status, 404)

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


class LogTests(unittest.TestCase):
    """The logs of the status window can be copied and emptied."""

    def setUp(self) -> None:
        self._temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self._temporary.cleanup)
        self.context = _context(self._temporary.name)
        self.log = self.context.log_dir / "host.log"
        self.log.write_text("first line\nsecond line\n", encoding="utf-8")

    def _call(self, method: str, path: str, body: bytes = b""):
        request = _Request(method, path, body)
        status, payload = handle_request(request, self.context)
        return status, json.loads(payload.decode("utf-8"))

    def test_the_logs_are_listed(self) -> None:
        state = build_state(self.context)

        names = [entry["name"] for entry in state["logs"]]

        self.assertIn("host.log", names)
        entry = next(item for item in state["logs"] if item["name"] == "host.log")
        self.assertIn("first line", entry["lines"])

    def test_a_log_can_be_cleared(self) -> None:
        body = json.dumps({"name": "host.log"}).encode("utf-8")
        status, payload = self._call("POST", "/api/logs/empty", body)

        self.assertEqual(status, 200)
        self.assertTrue(payload["data"]["cleared"])
        self.assertEqual(self.log.read_text(encoding="utf-8"), "")

    def test_the_log_keeps_working_after_it_was_cleared(self) -> None:
        body = json.dumps({"name": "host.log"}).encode("utf-8")
        self._call("POST", "/api/logs/empty", body)

        with self.log.open("a", encoding="utf-8") as stream:
            stream.write("new line\n")

        self.assertIn("new line", self.log.read_text(encoding="utf-8"))

    def test_a_log_outside_the_folder_is_refused(self) -> None:
        body = json.dumps({"name": "../xiaomi.json"}).encode("utf-8")
        status, _payload = self._call("POST", "/api/logs/empty", body)

        self.assertEqual(status, 400)

    def test_a_file_that_is_not_a_log_is_refused(self) -> None:
        body = json.dumps({"name": "xiaomi.json"}).encode("utf-8")
        status, _payload = self._call("POST", "/api/logs/empty", body)

        self.assertEqual(status, 400)

    def test_an_unknown_log_is_refused(self) -> None:
        body = json.dumps({"name": "nothing.log"}).encode("utf-8")
        status, _payload = self._call("POST", "/api/logs/empty", body)

        self.assertEqual(status, 404)

    def test_a_request_without_a_name_is_refused(self) -> None:
        status, _payload = self._call("POST", "/api/logs/empty", b"{}")

        self.assertEqual(status, 400)

    def test_a_log_of_the_system_code_page_stays_readable(self) -> None:
        # A message of Windows comes in the code page of the system, which
        # is not UTF-8.
        message = (
            "OSError: [WinError 10048] 通常、各ソケット アドレスに対して"
            "プロトコル、ネットワーク アドレス"
        )
        self.log.write_bytes(message.encode("mbcs"))

        state = build_state(self.context)
        entry = next(item for item in state["logs"] if item["name"] == "host.log")
        text = "\n".join(entry["lines"])

        self.assertIn("アドレス", text)
        self.assertNotIn("\ufffd", text)

    def test_a_log_with_two_code_pages_stays_readable(self) -> None:
        self.log.write_bytes(
            "ブリッジを起動しました\n".encode("utf-8")
            + (
                "OSError: [WinError 10048] 通常、各ソケット アドレスに対して"
                "プロトコル、ネットワーク アドレス"
            ).encode("mbcs")
        )

        state = build_state(self.context)
        entry = next(item for item in state["logs"] if item["name"] == "host.log")
        text = "\n".join(entry["lines"])

        self.assertIn("ブリッジを起動しました", text)
        self.assertIn("アドレス", text)
        self.assertNotIn("\ufffd", text)

    def test_a_log_of_utf8_stays_readable(self) -> None:
        self.log.write_text("ブリッジを起動しました\n", encoding="utf-8")

        state = build_state(self.context)
        entry = next(item for item in state["logs"] if item["name"] == "host.log")

        self.assertIn("ブリッジを起動しました", "\n".join(entry["lines"]))


    def test_the_recording_devices_are_served(self) -> None:
        status, payload = self._call("GET", "/api/voice/devices")
        self.assertEqual(status, 200)
        self.assertIn("devices", payload["data"])
        self.assertIn("source", payload["data"])
        self.assertIn("device", payload["data"])

    def test_the_recording_devices_carry_a_name(self) -> None:
        status, payload = self._call("GET", "/api/voice/devices")
        self.assertEqual(status, 200)
        for device in payload["data"]["devices"]:
            self.assertIn("index", device)
            self.assertIn("name", device)


    def test_the_network_interfaces_are_served(self) -> None:
        status, payload = self._call("GET", "/api/glass/interfaces")
        self.assertEqual(status, 200)
        interfaces = payload["data"]["interfaces"]
        self.assertIsInstance(interfaces, list)
        for name in interfaces:
            self.assertIsInstance(name, str)
            self.assertTrue(name.strip())

    def test_the_network_interfaces_of_this_machine_are_named(self) -> None:
        status, payload = self._call("GET", "/api/glass/interfaces")
        self.assertEqual(status, 200)
        # この機械には WLAN と WLAN 2 がある
        self.assertIn("WLAN", payload["data"]["interfaces"])


if __name__ == "__main__":
    unittest.main()
