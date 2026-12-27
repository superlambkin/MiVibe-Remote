from __future__ import annotations

from pathlib import Path
import sys
import unittest


SOURCE = Path(__file__).resolve().parents[1] / "source"
sys.path.insert(0, str(SOURCE))

from bridges.xiaomi.xiaomi_config import build_open_app_action


class OpenAppActionTests(unittest.TestCase):
    """The binding editor needs a way to launch an application file."""

    def test_action_launches_the_executable(self) -> None:
        action = build_open_app_action(
            r"C:\Program Files\Obsidian\Obsidian.exe"
        )

        self.assertEqual(action["type"], "command")
        self.assertEqual(
            action["args"], [r"C:\Program Files\Obsidian\Obsidian.exe"]
        )
        self.assertEqual(action["cwd"], r"C:\Program Files\Obsidian")

    def test_label_is_the_file_name(self) -> None:
        action = build_open_app_action(r"C:\Program Files\Obsidian\Obsidian.exe")
        self.assertEqual(action["label"], "Obsidian.exe")

    def test_relative_path_is_kept_as_is(self) -> None:
        action = build_open_app_action("notepad.exe")
        self.assertEqual(action["args"], ["notepad.exe"])
        self.assertEqual(action["cwd"], "")

    def test_empty_path_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            build_open_app_action("   ")

    def test_path_with_quotes_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            build_open_app_action('C:\\Program Files\\"Obsidian.exe')

    def test_non_exe_file_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            build_open_app_action(r"C:\Users\me\notes.txt")


if __name__ == "__main__":
    unittest.main()
