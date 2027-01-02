"""The profiles are kept as the ones that are made (POC_027A).

The user changes the keys of a profile, and the change is kept when the
profile is chosen again.  The profiles that are in use now can also be
kept as the ones that every new profile starts from, so the work of the
user is not lost when a new profile is made.
"""

from __future__ import annotations

from pathlib import Path
import sys
import unittest


SOURCE = Path(__file__).resolve().parents[1] / "source"
sys.path.insert(0, str(SOURCE))

from bridges.xiaomi.xiaomi_config import (
    PRESET_ORDER,
    default_profile_bindings,
    save_profiles_as_the_defaults,
    saved_preset_button_bindings,
)


class ProfileDefaultsTests(unittest.TestCase):
    """The profiles that are in use now are kept as the defaults."""

    def test_the_profiles_in_use_are_kept_as_the_defaults(self) -> None:
        keys = {
            "preset_bindings": {
                "youtube": {"power": [{"type": "hotkey", "keys": ["a"]}]},
                "obsidian": {"power": [{"type": "hotkey", "keys": ["b"]}]},
            }
        }

        save_profiles_as_the_defaults(keys)

        defaults = default_profile_bindings(keys)
        self.assertEqual(
            defaults["youtube"]["power"], [{"type": "hotkey", "keys": ["a"]}]
        )
        self.assertEqual(
            defaults["obsidian"]["power"], [{"type": "hotkey", "keys": ["b"]}]
        )

    def test_a_profile_without_changes_keeps_the_one_of_the_factory(self) -> None:
        keys = {
            "preset_bindings": {
                "youtube": {"power": [{"type": "hotkey", "keys": ["a"]}]},
            }
        }

        save_profiles_as_the_defaults(keys)

        # The profile of the factory is still there when the user did
        # not change it.
        self.assertIn("ie", default_profile_bindings(keys))

    def test_the_defaults_are_used_when_a_profile_is_chosen(self) -> None:
        keys = {
            "preset_bindings": {
                "youtube": {"power": [{"type": "hotkey", "keys": ["a"]}]},
            },
            "default_preset_bindings": {
                "youtube": {"power": [{"type": "hotkey", "keys": ["z"]}]},
            },
        }

        bindings = saved_preset_button_bindings(keys, "youtube")

        # The saved profile of the profile wins, because it is the one
        # the user uses now.
        self.assertEqual(bindings["power"], [{"type": "hotkey", "keys": ["a"]}])

    def test_the_defaults_are_used_when_a_profile_has_no_keys(self) -> None:
        keys = {
            "preset_bindings": {},
            "default_preset_bindings": {
                "youtube": {"power": [{"type": "hotkey", "keys": ["z"]}]},
            },
        }

        bindings = saved_preset_button_bindings(keys, "youtube")

        self.assertEqual(bindings["power"], [{"type": "hotkey", "keys": ["z"]}])

    def test_every_profile_of_the_factory_has_a_default(self) -> None:
        keys = {}

        defaults = default_profile_bindings(keys)

        for preset in PRESET_ORDER:
            self.assertIn(preset, defaults)


if __name__ == "__main__":
    unittest.main()
