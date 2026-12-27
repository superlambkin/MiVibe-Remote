from __future__ import annotations

from pathlib import Path
import sys
import unittest


SOURCE = Path(__file__).resolve().parents[1] / "source"
sys.path.insert(0, str(SOURCE))

from standalone.foreground import (
    ForegroundApp,
    normalize_process,
    profile_for_process,
)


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


if __name__ == "__main__":
    unittest.main()
