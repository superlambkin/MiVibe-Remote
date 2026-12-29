from __future__ import annotations

import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock


SOURCE = Path(__file__).resolve().parents[1] / "source"
sys.path.insert(0, str(SOURCE))

from standalone.foreground import (
    ForegroundApp,
    normalize_process,
    profile_for_process,
)
import standalone.web_main as web_main


class ProcessMapTests(unittest.TestCase):
    def test_process_name_is_reduced_to_its_file_name(self) -> None:
        self.assertEqual(
            normalize_process(r"C:\Program Files\Obsidian\Obsidian.exe"),
            "obsidian.exe",
        )

    def test_a_mapped_process_returns_its_profile(self) -> None:
        profile = profile_for_process(
            "Obsidian.exe", {"Obsidian.exe": "obsidian"}
        )
        self.assertEqual(profile, "obsidian")

    def test_the_path_is_ignored_when_matching(self) -> None:
        profile = profile_for_process(
            r"C:\Program Files\Obsidian\Obsidian.exe",
            {"obsidian.exe": "obsidian"},
        )
        self.assertEqual(profile, "obsidian")

    def test_an_unmapped_process_returns_none(self) -> None:
        self.assertIsNone(
            profile_for_process("chrome.exe", {"obsidian.exe": "obsidian"})
        )

    def test_an_empty_map_returns_none(self) -> None:
        self.assertIsNone(profile_for_process("Obsidian.exe", {}))


class ForegroundAppTests(unittest.TestCase):
    def test_the_name_is_the_file_name(self) -> None:
        app = ForegroundApp(
            process="Obsidian.exe",
            title="Obsidian",
            executable=r"C:\Program Files\Obsidian\Obsidian.exe",
        )
        self.assertEqual(app.name, "Obsidian.exe")


class ForegroundWatcherTests(unittest.TestCase):
    """The profile of the application in front is used on its own."""

    def setUp(self) -> None:
        self._temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self._temporary.cleanup)
        self.root = Path(self._temporary.name)
        self.config_path = self.root / "xiaomi.json"
        self.keys_path = self.root / "xiaomi_keys.json"
        self.keys_path.write_text(
            json.dumps({"button_bindings": {}}), encoding="utf-8"
        )
        self.applied: list[str] = []
        self.app = mock.Mock()
        self.app.apply_profile.side_effect = lambda preset: (
            self.applied.append(preset) or preset
        )

    def _write_config(self, **values) -> None:
        self.config_path.write_text(json.dumps(values), encoding="utf-8")

    def test_the_profile_of_the_application_is_used(self) -> None:
        self._write_config(
            active_preset="codex",
            preset_follow_foreground=True,
            preset_process_map={"Obsidian.exe": "obsidian"},
        )
        watcher = web_main.ForegroundWatcher(self.app)
        with mock.patch.object(
            web_main,
            "detect_foreground",
            return_value=ForegroundApp("Obsidian.exe", "Obsidian", ""),
        ), mock.patch.object(
            web_main, "load_config", side_effect=self._load_config
        ):
            applied = watcher.check()

        self.assertEqual(applied, "obsidian")
        self.assertEqual(self.applied, ["obsidian"])

    def test_nothing_happens_when_the_follow_is_off(self) -> None:
        self._write_config(
            active_preset="codex",
            preset_follow_foreground=False,
            preset_process_map={"Obsidian.exe": "obsidian"},
        )
        watcher = web_main.ForegroundWatcher(self.app)
        with mock.patch.object(
            web_main,
            "detect_foreground",
            return_value=ForegroundApp("Obsidian.exe", "Obsidian", ""),
        ), mock.patch.object(
            web_main, "load_config", side_effect=self._load_config
        ):
            applied = watcher.check()

        self.assertEqual(applied, "")
        self.assertEqual(self.applied, [])

    def test_nothing_happens_for_an_application_without_a_profile(self) -> None:
        self._write_config(
            active_preset="codex",
            preset_follow_foreground=True,
            preset_process_map={"Obsidian.exe": "obsidian"},
        )
        watcher = web_main.ForegroundWatcher(self.app)
        with mock.patch.object(
            web_main,
            "detect_foreground",
            return_value=ForegroundApp("chrome.exe", "Chrome", ""),
        ), mock.patch.object(
            web_main, "load_config", side_effect=self._load_config
        ):
            applied = watcher.check()

        self.assertEqual(applied, "")
        self.assertEqual(self.applied, [])

    def test_the_same_application_is_not_applied_twice(self) -> None:
        """The profile in use is the one of the configuration.

        The configuration carries the profile that is active, so the
        watcher finds nothing to do after the first switch.
        """

        self._write_config(
            active_preset="codex",
            preset_follow_foreground=True,
            preset_process_map={"Obsidian.exe": "obsidian"},
        )
        watcher = web_main.ForegroundWatcher(self.app)
        with mock.patch.object(
            web_main,
            "detect_foreground",
            return_value=ForegroundApp("Obsidian.exe", "Obsidian", ""),
        ), mock.patch.object(
            web_main, "load_config", side_effect=self._load_config
        ):
            watcher.check()
            # the application stores the profile that it activated
            self._write_config(
                active_preset="obsidian",
                preset_follow_foreground=True,
                preset_process_map={"Obsidian.exe": "obsidian"},
            )
            watcher.check()

        self.assertEqual(self.applied, ["obsidian"])

    def test_an_application_that_comes_back_is_used_again(self) -> None:
        """The user can come back to an application that was in front."""

        self._write_config(
            active_preset="codex",
            preset_follow_foreground=True,
            preset_process_map={"Obsidian.exe": "obsidian"},
        )
        watcher = web_main.ForegroundWatcher(self.app)
        apps = [
            ForegroundApp("Obsidian.exe", "Obsidian", ""),
            ForegroundApp("SodaMusic.exe", "Soda Music", ""),
            ForegroundApp("Obsidian.exe", "Obsidian", ""),
        ]
        with mock.patch.object(
            web_main,
            "detect_foreground",
            side_effect=apps,
        ), mock.patch.object(
            web_main, "load_config", side_effect=self._load_config
        ):
            watcher.check()
            # the user goes to another application
            watcher.check()
            # and comes back to the first one
            watcher.check()

        self.assertEqual(self.applied, ["obsidian", "obsidian"])

    def test_the_profile_the_user_picked_is_kept_while_the_app_stays(self) -> None:
        """The user picks a profile by hand and the app in front stays.

        The watcher only follows a **change** of the application in front,
        so the profile of the user is not taken away again and again.
        """

        self._write_config(
            active_preset="codex",
            preset_follow_foreground=True,
            preset_process_map={"Obsidian.exe": "obsidian"},
        )
        watcher = web_main.ForegroundWatcher(self.app)
        with mock.patch.object(
            web_main,
            "detect_foreground",
            return_value=ForegroundApp("Obsidian.exe", "Obsidian", ""),
        ), mock.patch.object(
            web_main, "load_config", side_effect=self._load_config
        ):
            watcher.check()
            # the user picks another profile by hand
            self._write_config(
                active_preset="music",
                preset_follow_foreground=True,
                preset_process_map={"Obsidian.exe": "obsidian"},
            )
            watcher.check()

        self.assertEqual(self.applied, ["obsidian"])

    def _load_config(self, path=None) -> dict:
        return json.loads(self.config_path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
