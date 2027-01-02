"""Every profile has its own switch key setting (POC_027A).

The switch key activates a profile and can start the application after
it.  Every profile keeps its own choice, so the profile in use decides
what the switch key does.
"""

from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest


SOURCE = Path(__file__).resolve().parents[1] / "source"
sys.path.insert(0, str(SOURCE))

from bridges.xiaomi.xiaomi_config import (
    apply_preset_switch_setting,
    preset_switch_setting,
)
from standalone.web_api import ApiContext, handle_request


class _Foreground:
    """The application in front, as the API reports it."""

    def __init__(self, process: str, title: str) -> None:
        self.process = process
        self.title = title
        self.executable = process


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


class PresetSwitchSettingTests(unittest.TestCase):
    """The setting of one profile is read and written on its own."""

    def test_a_profile_without_a_setting_follows_the_configuration(self) -> None:
        config = {"switch_target": "obsidian", "switch_launch": True}

        setting = preset_switch_setting(config, "music")

        self.assertEqual(setting["target"], "obsidian")
        self.assertTrue(setting["launch"])

    def test_every_profile_keeps_its_own_setting(self) -> None:
        config = {"active_preset": "music"}

        apply_preset_switch_setting(config, "music", "ie", True)
        apply_preset_switch_setting(config, "obsidian", "music", False)

        music = preset_switch_setting(config, "music")
        obsidian = preset_switch_setting(config, "obsidian")

        self.assertEqual(music["target"], "ie")
        self.assertTrue(music["launch"])
        self.assertEqual(obsidian["target"], "music")
        self.assertFalse(obsidian["launch"])

    def test_a_setting_of_another_profile_is_not_touched(self) -> None:
        config = {"active_preset": "music"}
        apply_preset_switch_setting(config, "music", "ie", True)

        apply_preset_switch_setting(config, "obsidian", "music", False)

        music = preset_switch_setting(config, "music")
        self.assertEqual(music["target"], "ie")

    def test_a_profile_without_a_name_is_refused(self) -> None:
        with self.assertRaises(ValueError):
            apply_preset_switch_setting({}, "", "obsidian", False)


class SwitchTargetApiTests(unittest.TestCase):
    """The API stores the setting of the profile that it is given."""

    def setUp(self) -> None:
        self._temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self._temporary.cleanup)
        root = Path(self._temporary.name)
        self.config_path = root / "xiaomi.json"
        self.keys_path = root / "xiaomi_keys.json"
        self.config_path.write_text(
            json.dumps({"active_preset": "music"}), encoding="utf-8"
        )
        self.keys_path.write_text(
            json.dumps({"custom_presets": {}}), encoding="utf-8"
        )
        self.context = ApiContext(
            config_path=self.config_path,
            keys_path=self.keys_path,
            log_dir=root / "logs",
        )

    def _call(self, method: str, path: str, body: bytes = b""):
        status, payload = handle_request(_Request(method, path, body), self.context)
        return status, json.loads(payload.decode("utf-8"))

    def test_the_setting_of_a_profile_is_stored(self) -> None:
        body = json.dumps(
            {"preset": "music", "target": "ie", "launch": True}
        ).encode("utf-8")

        status, payload = self._call("POST", "/api/switch-target", body)

        self.assertEqual(status, 200)
        self.assertEqual(payload["data"]["target"], "ie")
        self.assertTrue(payload["data"]["launch"])
        stored = json.loads(self.config_path.read_text(encoding="utf-8"))
        self.assertEqual(stored["switch_targets"]["music"]["target"], "ie")

    def test_the_list_carries_every_profile(self) -> None:
        status, payload = self._call("GET", "/api/switch-target")

        self.assertEqual(status, 200)
        names = [item["preset"] for item in payload["data"]["presets"]]
        self.assertIn("music", names)
        self.assertIn("ie", names)

    def test_the_setting_of_the_profile_in_use_is_reported(self) -> None:
        body = json.dumps(
            {"preset": "obsidian", "target": "music", "launch": False}
        ).encode("utf-8")
        self._call("POST", "/api/switch-target", body)

        _status, payload = self._call("GET", "/api/switch-target")

        self.assertEqual(payload["data"]["preset"], "music")
        rows = {item["preset"]: item for item in payload["data"]["presets"]}
        self.assertEqual(rows["obsidian"]["target"], "music")
        self.assertFalse(rows["obsidian"]["launch"])

    def test_the_cycle_target_is_the_target_of_the_profile_in_use(self) -> None:
        """A key with the switch action uses the target of the profile.

        The target is the one that the profile chose, and not the next
        profile of the order.
        """

        self.config_path.write_text(
            json.dumps({"active_preset": "music"}), encoding="utf-8"
        )
        body = json.dumps(
            {"preset": "music", "target": "obsidian", "launch": True}
        ).encode("utf-8")
        self._call("POST", "/api/switch-target", body)

        _status, payload = self._call("GET", "/api/state")

        self.assertEqual(payload["data"]["cycle_target"], "obsidian")


class PresetProcessApiTests(unittest.TestCase):
    """The applications that have a profile of their own."""

    def setUp(self) -> None:
        self._temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self._temporary.cleanup)
        root = Path(self._temporary.name)
        self.config_path = root / "xiaomi.json"
        self.keys_path = root / "xiaomi_keys.json"
        self.config_path.write_text(
            json.dumps({"active_preset": "music"}), encoding="utf-8"
        )
        self.keys_path.write_text(
            json.dumps(
                {
                    "button_bindings": {},
                    "custom_presets": {"custom_1": {"name": "Obsidian"}},
                }
            ),
            encoding="utf-8",
        )
        self.context = ApiContext(
            config_path=self.config_path,
            keys_path=self.keys_path,
            log_dir=root / "logs",
            foreground_app=lambda: _Foreground("Obsidian.exe", "Obsidian"),
        )

    def _call(self, method: str, path: str, body: bytes = b""):
        status, payload = handle_request(_Request(method, path, body), self.context)
        return status, json.loads(payload.decode("utf-8"))

    def test_a_profile_is_given_to_an_application(self) -> None:
        body = json.dumps(
            {"process": "Obsidian.exe", "profile": "custom_1"}
        ).encode("utf-8")

        status, payload = self._call("POST", "/api/preset/processes", body)

        self.assertEqual(status, 200)
        rows = {row["process"]: row for row in payload["data"]["processes"]}
        self.assertIn("Obsidian.exe", rows)
        self.assertEqual(rows["Obsidian.exe"]["profile"], "custom_1")
        self.assertEqual(rows["Obsidian.exe"]["name"], "Obsidian")
        self.assertIn("SodaMusic.exe", rows)

    def test_the_application_in_front_can_be_added(self) -> None:
        body = json.dumps({"profile": "custom_1"}).encode("utf-8")

        status, payload = self._call("POST", "/api/preset/follow-current", body)

        self.assertEqual(status, 200)
        self.assertEqual(payload["data"]["process"], "Obsidian.exe")

    def test_an_application_can_be_removed(self) -> None:
        body = json.dumps(
            {"process": "Obsidian.exe", "profile": "custom_1"}
        ).encode("utf-8")
        self._call("POST", "/api/preset/processes", body)

        body = json.dumps({"process": "Obsidian.exe"}).encode("utf-8")
        _status, payload = self._call("POST", "/api/preset/processes", body)

        # The factory knows Obsidian and Music, so they stay in the list.
        rows = payload["data"]["processes"]
        self.assertEqual(
            {row["process"]: row["profile"] for row in rows},
            {"Obsidian.exe": "obsidian", "SodaMusic.exe": "music"},
        )

    def test_the_follow_can_be_switched(self) -> None:
        body = json.dumps({"enabled": True}).encode("utf-8")

        status, payload = self._call("POST", "/api/preset/follow", body)

        self.assertEqual(status, 200)
        self.assertTrue(payload["data"]["enabled"])
        stored = json.loads(self.config_path.read_text(encoding="utf-8"))
        self.assertTrue(stored["preset_follow_foreground"])

    def test_the_state_carries_the_applications_and_the_switch(self) -> None:
        body = json.dumps(
            {"process": "Obsidian.exe", "profile": "custom_1"}
        ).encode("utf-8")
        self._call("POST", "/api/preset/processes", body)
        self._call("POST", "/api/preset/follow", json.dumps({"enabled": True}).encode())

        _status, payload = self._call("GET", "/api/state")

        self.assertTrue(payload["data"]["preset_follow_foreground"])
        self.assertEqual(
            payload["data"]["preset_processes"][0]["process"], "Obsidian.exe"
        )

    def test_all_presets_can_be_deleted_and_restored(self) -> None:
        status, payload = self._call("POST", "/api/preset/delete-all", b"{}")
        self.assertEqual(status, 200)
        self.assertEqual(payload["data"]["presets"], [])
        self.assertEqual(payload["data"]["count"], 0)

        _st, listed = self._call("GET", "/api/presets")
        self.assertEqual(listed["data"]["presets"], [])
        self.assertEqual(listed["data"]["active"], "")

        _st, procs = self._call("GET", "/api/preset/processes")
        self.assertEqual(procs["data"]["processes"], [])

        # Restore brings back bundled Obsidian, Music, IE.
        st_r, restored = self._call("POST", "/api/preset/restore-defaults", b"{}")
        self.assertEqual(st_r, 200)
        self.assertEqual(restored["data"]["presets"], ["obsidian", "music", "ie"])
        self.assertEqual(restored["data"]["active"], "obsidian")


if __name__ == "__main__":
    unittest.main()
