from __future__ import annotations

import ctypes
import json
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from unittest import mock


SOURCE = Path(__file__).resolve().parents[1] / "source"
if str(SOURCE) not in sys.path:
    sys.path.insert(0, str(SOURCE))

from bridges import raw_input_bridge as t1_core  # noqa: E402
from bridges.xiaomi import atvv_live_bridge as xiaomi_core  # noqa: E402
from bridges.xiaomi import xiaomi_config  # noqa: E402
from bridges.xiaomi import xiaomi_settings  # noqa: E402


class StubVar:
    """Minimal stand-in for a Tk variable."""

    def __init__(self, value="") -> None:
        self.value = value

    def get(self):
        return self.value

    def set(self, value) -> None:
        self.value = value


class XiaomiClickActionTests(unittest.TestCase):
    def test_send_click_moves_the_cursor_and_clicks_the_left_button(self) -> None:
        with (
            mock.patch.object(t1_core.user32, "SetCursorPos", return_value=True) as set_pos,
            mock.patch.object(t1_core.user32, "SendInput", return_value=1) as send,
        ):
            t1_core.send_click(1696, 975, "left")

        set_pos.assert_called_once_with(1696, 975)
        self.assertEqual(send.call_count, 2)
        self.assertEqual(send.call_args_list[0].args[0], 1)
        self.assertEqual(send.call_args_list[0].args[2], ctypes.sizeof(t1_core.INPUT))
        self.assertEqual(send.call_args_list[0].args[1][0].union.mi.dwFlags, t1_core.MOUSEEVENTF_LEFTDOWN)
        self.assertEqual(send.call_args_list[1].args[1][0].union.mi.dwFlags, t1_core.MOUSEEVENTF_LEFTUP)

    def test_send_click_supports_the_right_button(self) -> None:
        with (
            mock.patch.object(t1_core.user32, "SetCursorPos", return_value=True) as set_pos,
            mock.patch.object(t1_core.user32, "SendInput", return_value=1) as send,
        ):
            t1_core.send_click(10, 20, "right")

        set_pos.assert_called_once_with(10, 20)
        self.assertEqual(send.call_count, 2)
        self.assertEqual(send.call_args_list[0].args[1][0].union.mi.dwFlags, t1_core.MOUSEEVENTF_RIGHTDOWN)
        self.assertEqual(send.call_args_list[1].args[1][0].union.mi.dwFlags, t1_core.MOUSEEVENTF_RIGHTUP)

    def test_send_click_defaults_to_the_left_button(self) -> None:
        with (
            mock.patch.object(t1_core.user32, "SetCursorPos", return_value=True),
            mock.patch.object(t1_core.user32, "SendInput", return_value=1) as send,
        ):
            t1_core.send_click(5, 6)

        self.assertEqual(send.call_args_list[0].args[1][0].union.mi.dwFlags, t1_core.MOUSEEVENTF_LEFTDOWN)

    def test_send_click_reports_a_failed_injection(self) -> None:
        with (
            mock.patch.object(t1_core.user32, "SetCursorPos", return_value=True),
            mock.patch.object(t1_core.user32, "SendInput", return_value=0),
            self.assertRaisesRegex(OSError, "SendInput mouse down failed"),
        ):
            t1_core.send_click(1, 2)

    def test_send_click_reports_a_failed_cursor_move(self) -> None:
        with (
            mock.patch.object(t1_core.user32, "SetCursorPos", return_value=False),
            mock.patch.object(t1_core.user32, "SendInput") as send,
            self.assertRaisesRegex(OSError, "SetCursorPos failed"),
        ):
            t1_core.send_click(1, 2)

        send.assert_not_called()

    def test_send_click_rejects_an_unknown_button(self) -> None:
        with self.assertRaisesRegex(ValueError, "Unknown mouse button"):
            t1_core.send_click(1, 2, "middle")

    def test_raw_mapping_dispatches_a_native_mouse_click(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            bridge = t1_core.T1Bridge.__new__(t1_core.T1Bridge)
            bridge.action_handlers = {}
            bridge.current_mode = "default"
            bridge.last_action_at = {}
            bridge.action_log = Path(temp_dir) / "actions.jsonl"
            bridge.verbose = False
            bridge.dry_run = False

            with mock.patch.object(t1_core, "send_click") as send_click:
                bridge.run_action(
                    {"event_id": "kbd:VK_26:SC_048:E0:down"},
                    {"type": "click", "x": 1890, "y": 470, "button": "left"},
                )

        send_click.assert_called_once_with(1890, 470, "left")

    def test_xiaomi_mapping_sends_a_native_mouse_click(self) -> None:
        hook = xiaomi_core.XiaomiSpecialKeyHook.__new__(
            xiaomi_core.XiaomiSpecialKeyHook
        )
        hook.button_bindings = {
            "right": [
                {"type": "click", "x": 1696, "y": 975, "button": "left"}
            ]
        }
        hook.key_send_lock = threading.Lock()
        core = mock.Mock()
        hook._load_bridge_core = mock.Mock(return_value=core)

        with mock.patch("builtins.print") as output:
            handled = hook._perform_button_action("right")

        self.assertTrue(handled)
        core.send_click.assert_called_once_with(1696, 975, "left")
        core.send_hotkey.assert_not_called()
        self.assertIn("click:1696,975:left", output.call_args_list[-1].args[0])

    def test_xiaomi_mapping_still_reports_unknown_action_types(self) -> None:
        hook = xiaomi_core.XiaomiSpecialKeyHook.__new__(
            xiaomi_core.XiaomiSpecialKeyHook
        )
        hook.button_bindings = {"right": [{"type": "teleport"}]}
        hook.key_send_lock = threading.Lock()
        hook._load_bridge_core = mock.Mock(return_value=mock.Mock())

        with mock.patch("builtins.print") as output:
            handled = hook._perform_button_action("right")

        self.assertFalse(handled)
        self.assertIn(
            "unsupported_action=teleport",
            output.call_args_list[-1].args[0],
        )

    def test_settings_render_a_click_action(self) -> None:
        rendered = xiaomi_settings.format_action(
            [{"type": "click", "x": 1696, "y": 975, "button": "left"}]
        )

        self.assertEqual(rendered, "点击 (1696, 975) / 左")

    def test_settings_render_a_right_click_action(self) -> None:
        rendered = xiaomi_settings.format_action(
            [{"type": "click", "x": 12, "y": 34, "button": "right"}]
        )

        self.assertEqual(rendered, "点击 (12, 34) / 右")

    def test_settings_capture_stores_the_current_cursor_position(self) -> None:
        window = xiaomi_settings.XiaomiSettingsWindow.__new__(
            xiaomi_settings.XiaomiSettingsWindow
        )
        window.selected_id = "right"
        window.working_bindings = {}
        window.voice_enabled = StubVar(True)
        window.save_status_var = StubVar()
        window.select_button = mock.Mock()

        with mock.patch.object(
            xiaomi_settings, "get_cursor_position", return_value=(1696, 975)
        ):
            window.set_selected_to_click()

        self.assertEqual(
            window.working_bindings["right"],
            [
                {
                    "type": "click",
                    "x": 1696,
                    "y": 975,
                    "button": "left",
                    "label": "点击 (1696, 975)",
                }
            ],
        )
        self.assertIn("点击 (1696, 975)", window.save_status_var.get())

    def test_default_bindings_point_at_the_chat_quick_replies(self) -> None:
        bindings = xiaomi_config.DEFAULT_BUTTON_BINDINGS

        self.assertEqual(
            bindings["right"],
            [
                {
                    "type": "click",
                    "x": 1696,
                    "y": 975,
                    "button": "left",
                    "label": "点击 (1696, 975)",
                }
            ],
        )
        self.assertEqual(bindings["left"][0]["x"], 1717)
        self.assertEqual(bindings["left"][0]["y"], 975)
        self.assertEqual(bindings["up"][0]["x"], 1890)
        self.assertEqual(bindings["up"][0]["y"], 470)
        self.assertEqual(bindings["down"][0]["x"], 1890)
        self.assertEqual(bindings["down"][0]["y"], 542)
        self.assertEqual(bindings["ok"][0]["type"], "hotkey")
        self.assertEqual(bindings["power"][0]["type"], "hotkey")
        self.assertEqual(bindings["menu"][0]["type"], "hotkey")

    def test_every_preset_keeps_its_own_navigation(self) -> None:
        # Obsidian は 窓の位置が決まっているので、クリックのままだ。
        obsidian = xiaomi_config.obsidian_button_bindings()
        self.assertEqual(obsidian["right"][0]["type"], "click")
        self.assertEqual(obsidian["right"][0]["x"], 2490)
        self.assertEqual(obsidian["down"][0]["type"], "click")
        self.assertEqual(obsidian["menu"][0]["type"], "glass_live_toggle")

        # Music は 再生・曲送り向けのキー。
        music = xiaomi_config.music_button_bindings()
        self.assertEqual(music["ok"][0]["keys"], ["space"])
        self.assertEqual(music["right"][0]["keys"], ["leftctrl", "right"])

        # ブラウザは ページ単位で動くので、キーにする。
        ie = xiaomi_config.ie_button_bindings()
        self.assertEqual(ie["right"][0]["keys"], ["alt", "right"])
        self.assertEqual(ie["down"][0]["keys"], ["pagedown"])

    def test_click_mapping_survives_reload(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            keys_path = Path(temp_dir) / "xiaomi_keys.json"
            keys = xiaomi_config.default_keys_config()
            keys["button_bindings"]["right"] = [
                {
                    "type": "click",
                    "x": 1696,
                    "y": 975,
                    "button": "left",
                    "label": "点击 (1696, 975)",
                }
            ]
            xiaomi_config.save_preset_button_bindings(
                keys, "obsidian", keys["button_bindings"]
            )
            xiaomi_config.save_keys_config(keys, keys_path)

            loaded = xiaomi_config.load_keys_config(keys_path)

            self.assertEqual(
                loaded["button_bindings"]["right"][0],
                {
                    "type": "click",
                    "x": 1696,
                    "y": 975,
                    "button": "left",
                    "label": "点击 (1696, 975)",
                },
            )
            self.assertEqual(
                loaded["preset_bindings"]["obsidian"]["right"][0]["x"],
                1696,
            )

    def test_sources_expose_the_click_action(self) -> None:
        bridge = (SOURCE / "bridges" / "raw_input_bridge.py").read_text(
            encoding="utf-8"
        )
        settings = (
            SOURCE / "bridges" / "xiaomi" / "xiaomi_settings.py"
        ).read_text(encoding="utf-8")

        self.assertIn("def send_click", bridge)
        self.assertIn("MOUSEEVENTF_LEFTDOWN = 0x0002", bridge)
        self.assertIn('text="当前鼠标位置设为点击"', settings)
        self.assertIn("def set_selected_to_click", settings)


if __name__ == "__main__":
    unittest.main()
