from __future__ import annotations

from pathlib import Path
import sys
import unittest


SOURCE = Path(__file__).resolve().parents[1] / "source"
sys.path.insert(0, str(SOURCE))

from bridges.xiaomi.action_runner import action_summary, app_path_of, run_action


class AppPathTests(unittest.TestCase):
    def test_command_action_exposes_its_path(self) -> None:
        actions = [
            {
                "type": "command",
                "args": [r"C:\Program Files\Obsidian\Obsidian.exe"],
                "cwd": r"C:\Program Files\Obsidian",
                "label": "Obsidian.exe",
            }
        ]
        self.assertEqual(
            app_path_of(actions), r"C:\Program Files\Obsidian\Obsidian.exe"
        )

    def test_other_actions_have_no_path(self) -> None:
        self.assertIsNone(app_path_of([{"type": "hotkey", "keys": ["ctrl"]}]))

    def test_missing_actions_have_no_path(self) -> None:
        self.assertIsNone(app_path_of([]))


class ActionSummaryTests(unittest.TestCase):
    def test_summary_shows_the_path_for_an_application(self) -> None:
        actions = [
            {
                "type": "command",
                "args": [r"C:\Program Files\Obsidian\Obsidian.exe"],
                "label": "Obsidian.exe",
            }
        ]
        self.assertIn("Obsidian.exe", action_summary(actions))

    def test_summary_falls_back_to_the_label(self) -> None:
        self.assertEqual(action_summary([{"type": "text", "text": "hi"}]), "输入文本：hi")


class RunActionTests(unittest.TestCase):
    def _sender(self, calls: list[tuple[str, object]]):
        def send_hotkey(keys, hold_ms=70):
            calls.append(("hotkey", (keys, hold_ms)))

        def send_text(text):
            calls.append(("text", text))

        def send_click(x, y, button="left"):
            calls.append(("click", (x, y, button)))

        def send_mouse_wheel(delta):
            calls.append(("wheel", delta))

        def send_vk(vk, key_up=False):
            calls.append(("key", (vk, key_up)))

        def run_process(args, cwd=None):
            calls.append(("command", (list(args), cwd)))

        return {
            "hotkey": send_hotkey,
            "text": send_text,
            "click": send_click,
            "mouse_wheel": send_mouse_wheel,
            "key": send_vk,
            "command": run_process,
        }, calls

    def test_command_action_starts_the_program(self) -> None:
        sender, calls = self._sender([])
        actions = [
            {
                "type": "command",
                "args": [r"C:\Program Files\Obsidian\Obsidian.exe"],
                "cwd": r"C:\Program Files\Obsidian",
            }
        ]

        run_action(actions, sender=sender)

        self.assertEqual(
            calls,
            [
                (
                    "command",
                    (
                        [r"C:\Program Files\Obsidian\Obsidian.exe"],
                        r"C:\Program Files\Obsidian",
                    ),
                )
            ],
        )

    def test_click_action_injects_a_click(self) -> None:
        sender, calls = self._sender([])
        run_action([{"type": "click", "x": 10, "y": 20, "button": "left"}], sender=sender)
        self.assertEqual(calls, [("click", (10, 20, "left"))])

    def test_hotkey_action_injects_the_shortcut(self) -> None:
        sender, calls = self._sender([])
        run_action([{"type": "hotkey", "keys": ["ctrl", "enter"]}], sender=sender)
        self.assertEqual(calls[0][0], "hotkey")

    def test_text_action_types_the_text(self) -> None:
        sender, calls = self._sender([])
        run_action([{"type": "text", "text": "hello"}], sender=sender)
        self.assertEqual(calls, [("text", "hello")])

    def test_unknown_action_is_reported(self) -> None:
        sender, _calls = self._sender([])
        with self.assertRaises(ValueError):
            run_action([{"type": "preset_cycle"}], sender=sender)

    def test_empty_action_is_reported(self) -> None:
        sender, _calls = self._sender([])
        with self.assertRaises(ValueError):
            run_action([], sender=sender)


if __name__ == "__main__":
    unittest.main()
