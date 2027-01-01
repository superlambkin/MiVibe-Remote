from __future__ import annotations

from pathlib import Path
import sys
import unittest
from unittest import mock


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

    def test_an_action_with_a_place_clicks_there_first(self) -> None:
        # The keys arrive at the window that has the focus, so the place
        # is clicked first and the window there is the one that gets them.
        sender, calls = self._sender([])

        run_action(
            [
                {
                    "type": "hotkey",
                    "keys": ["space"],
                    "target_x": 1546,
                    "target_y": 1279,
                }
            ],
            sender=sender,
        )

        self.assertEqual(calls[0][0], "click")
        self.assertEqual(calls[0][1], (1546, 1279, "left"))
        self.assertEqual(calls[1][0], "hotkey")

    def test_an_action_with_a_place_brings_its_window_to_the_front(self) -> None:
        # The keys go to the window that has the focus, so the window of
        # the place is brought to the front first.
        sender, calls = self._sender([])

        with mock.patch(
            "bridges.raw_input_bridge.activate_window", return_value=True
        ) as activate:
            run_action(
                [
                    {
                        "type": "hotkey",
                        "keys": ["space"],
                        "target_x": 1546,
                        "target_y": 1279,
                        "target_class": "Chrome_WidgetWin_1",
                        "target_title": "Soda",
                    }
                ],
                sender=sender,
            )

        activate.assert_called_once_with("Chrome_WidgetWin_1", "Soda", "")
        self.assertEqual([call[0] for call in calls], ["hotkey"])

    def test_an_action_with_an_unknown_window_clicks_the_place(self) -> None:
        sender, calls = self._sender([])

        with mock.patch(
            "bridges.raw_input_bridge.activate_window", return_value=False
        ):
            run_action(
                [
                    {
                        "type": "hotkey",
                        "keys": ["space"],
                        "target_x": 1546,
                        "target_y": 1279,
                    }
                ],
                sender=sender,
            )

        self.assertEqual([call[0] for call in calls], ["click", "hotkey"])

    def test_an_action_without_a_place_is_done_as_it_is(self) -> None:
        sender, calls = self._sender([])

        run_action([{"type": "hotkey", "keys": ["space"]}], sender=sender)

        self.assertEqual([call[0] for call in calls], ["hotkey"])

    def test_a_click_with_an_unknown_window_is_clicked_once(self) -> None:
        # The click is the place itself, so it must not be done twice.
        sender, calls = self._sender([])

        with mock.patch(
            "bridges.raw_input_bridge.activate_window", return_value=False
        ):
            run_action(
                [
                    {
                        "type": "click",
                        "x": 2835,
                        "y": 700,
                        "button": "right",
                        "target_x": 2835,
                        "target_y": 700,
                    }
                ],
                sender=sender,
            )

        self.assertEqual([call[0] for call in calls], ["click"])
        self.assertEqual(calls[0][1], (2835, 700, "right"))

    def test_a_click_with_a_known_window_brings_it_to_the_front(self) -> None:
        # The click goes to the window that is in front, so the window of
        # the place is brought to the front first.
        sender, calls = self._sender([])

        with mock.patch(
            "bridges.raw_input_bridge.activate_window", return_value=True
        ) as activate:
            run_action(
                [
                    {
                        "type": "click",
                        "x": 2835,
                        "y": 700,
                        "button": "right",
                        "target_x": 2835,
                        "target_y": 700,
                        "target_class": "Chrome_WidgetWin_1",
                        "target_title": "Obsidian",
                    }
                ],
                sender=sender,
            )

        activate.assert_called_once_with("Chrome_WidgetWin_1", "Obsidian", "")
        self.assertEqual([call[0] for call in calls], ["click"])
        self.assertEqual(calls[0][1], (2835, 700, "right"))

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

    def test_glass_live_toggle_dispatches_and_summarizes(self) -> None:
        called: list[str] = []
        sender, _calls = self._sender([])
        sender["glass_live_toggle"] = called.append

        summary = run_action([{"type": "glass_live_toggle", "mode": "start"}], sender=sender)
        self.assertEqual(called, ["start"])
        self.assertIn("開始", summary)
        self.assertIn("ON/OFF", action_summary([{"type": "glass_live_toggle"}]))

    def test_perform_glass_live_action_modes(self) -> None:
        from bridges.xiaomi import action_runner

        hits: list[tuple[str, str, dict | None]] = []

        def fake_http(url: str, *, method: str = "GET", payload: dict | None = None, timeout: float = 3.0) -> dict:
            hits.append((method, url, payload))
            if url.endswith("/live/status"):
                return {"status": fake_http.state, "wakeup_enabled": fake_http.wakeup}
            return {"ok": True}

        fake_http.state = "idle"
        fake_http.wakeup = False

        with mock.patch.object(action_runner, "_glasses_http_json", side_effect=fake_http):
            self.assertEqual(action_runner.perform_glass_live_action("toggle")["action"], "start")
            fake_http.state = "live"
            self.assertEqual(action_runner.perform_glass_live_action("toggle")["action"], "stop")
            self.assertEqual(action_runner.perform_glass_live_action("start")["action"], "start")
            self.assertEqual(action_runner.perform_glass_live_action("stop")["action"], "stop")
            res_wk = action_runner.perform_glass_live_action("wakeup_toggle")
            self.assertEqual(res_wk["action"], "wakeup_toggle")
            self.assertTrue(res_wk["enabled"])

        self.assertIn(("POST", "http://127.0.0.1:8765/live/start", {"trigger": "remote_key"}), hits)
        self.assertIn(("POST", "http://127.0.0.1:8765/live/stop", {}), hits)
        self.assertIn(("POST", "http://127.0.0.1:8765/live/wakeup", {"enabled": True}), hits)


if __name__ == "__main__":
    unittest.main()
