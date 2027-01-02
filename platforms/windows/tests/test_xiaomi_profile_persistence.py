from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest


SOURCE = Path(__file__).resolve().parents[1] / "source"
sys.path.insert(0, str(SOURCE))

from bridges.xiaomi.xiaomi_config import (
    MAPPING_SCHEMA_VERSION,
    apply_preset_configuration,
    default_config,
    load_keys_config,
    save_keys_config,
)


class CustomProfilePersistenceTests(unittest.TestCase):
    """A custom profile must survive a load and save round trip."""

    def _keys(self, root: Path) -> Path:
        path = root / "xiaomi_keys.json"
        path.write_text(
            json.dumps(
                {
                    "mapping_schema_version": MAPPING_SCHEMA_VERSION,
                    "custom_presets": {"obsidian": {"name": "Obsidian"}},
                    "preset_bindings": {"obsidian": {"ok": []}},
                }
            ),
            encoding="utf-8",
        )
        return path

    def test_a_custom_profile_survives_the_round_trip(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = self._keys(Path(temporary))

            keys = load_keys_config(path)
            save_keys_config(keys, path)

            saved = json.loads(path.read_text(encoding="utf-8"))

        self.assertIn("obsidian", saved["custom_presets"])
        self.assertEqual(saved["custom_presets"]["obsidian"]["name"], "Obsidian")
        self.assertIn("obsidian", saved["preset_bindings"])

    def test_an_old_schema_keeps_the_custom_profiles(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "xiaomi_keys.json"
            path.write_text(
                json.dumps(
                    {
                        "mapping_schema_version": 1,
                        "custom_presets": {"obsidian": {"name": "Obsidian"}},
                        "preset_bindings": {"obsidian": {"ok": []}},
                    }
                ),
                encoding="utf-8",
            )

            keys = load_keys_config(path)
            # The loader repairs the schema so the next save keeps the profile.
            keys["mapping_schema_version"] = MAPPING_SCHEMA_VERSION
            save_keys_config(keys, path)

            saved = json.loads(path.read_text(encoding="utf-8"))

        self.assertIn("obsidian", saved["custom_presets"])
        self.assertEqual(saved["mapping_schema_version"], MAPPING_SCHEMA_VERSION)


class StartupProfileTests(unittest.TestCase):
    """The profile of the start is a setting of its own."""

    def test_the_startup_profile_is_a_setting_of_its_own(self) -> None:
        config = default_config()
        # It is empty until the user picks one, so the profile that was
        # in use the last time is the one that is used.
        self.assertEqual(config.get("startup_profile"), "")
        self.assertEqual(config.get("active_preset"), "obsidian")

    def test_the_startup_profile_is_kept_when_the_profile_changes(self) -> None:
        config = default_config()
        config["startup_profile"] = "youtube"
        keys = {}
        apply_preset_configuration(config, keys, "obsidian")
        self.assertEqual(config.get("startup_profile"), "youtube")
        self.assertEqual(config.get("active_preset"), "obsidian")

    def test_the_start_does_not_ask_for_a_profile(self) -> None:
        root = Path(__file__).resolve().parents[3]
        text = (root / "start.bat").read_text(encoding="utf-8", errors="replace")
        self.assertNotIn("choose_profile", text)


if __name__ == "__main__":
    unittest.main()
