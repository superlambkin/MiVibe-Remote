from __future__ import annotations

import io
import sys
import threading
import time
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock


SOURCE_ROOT = Path(__file__).resolve().parents[1] / "source"
if str(SOURCE_ROOT) not in sys.path:
    sys.path.insert(0, str(SOURCE_ROOT))

from bridges import raw_input_bridge  # noqa: E402
from bridges.xiaomi import xiaomi_config  # noqa: E402
from bridges.xiaomi.voice_session import (  # noqa: E402
    VoiceSession,
    VoiceSessionSettings,
)


class AutoTargetConfigTests(unittest.TestCase):
    """The auto target survives the round trip through the configuration."""

    def test_auto_is_one_of_the_targets(self) -> None:
        self.assertEqual(xiaomi_config.VOICE_INPUT_TARGET_AUTO, "auto")
        self.assertIn(xiaomi_config.VOICE_INPUT_TARGET_AUTO, xiaomi_config.VOICE_INPUT_TARGETS)

    def test_the_auto_target_is_kept(self) -> None:
        self.assertEqual(xiaomi_config.voice_input_target("auto"), "auto")
        self.assertEqual(xiaomi_config.voice_input_target(" AUTO "), "auto")

    def test_auto_is_read_from_the_config(self) -> None:
        settings = xiaomi_config.voice_settings(
            {"voice": {"input_target": "auto"}}
        )
        self.assertEqual(settings["input_target"], "auto")

    def test_the_settings_ui_writes_auto(self) -> None:
        config = {"voice": {"text_mode": True}}

        xiaomi_config.apply_voice_text_settings(config, {"input_target": "auto"})

        self.assertEqual(config["voice"]["input_target"], "auto")

    def test_the_session_settings_carry_auto(self) -> None:
        settings = VoiceSessionSettings.from_config(
            {"voice": {"input_target": "auto", "text_mode": True}}
        )
        self.assertEqual(settings.input_target, "auto")

    def test_an_unknown_target_still_falls_back_to_the_asr(self) -> None:
        self.assertEqual(xiaomi_config.voice_input_target("typo"), "asr")

    def test_the_asr_and_windows_targets_are_unchanged(self) -> None:
        self.assertEqual(xiaomi_config.voice_input_target("asr"), "asr")
        self.assertEqual(xiaomi_config.voice_input_target("win+h"), "windows")


class AutoTargetSessionTests(unittest.TestCase):
    """A press in the auto mode remembers the window that is in front."""

    def setUp(self) -> None:
        self.transcript = "hello"
        self.transcribed: list[bytes] = []
        self.windows_in_front: list[tuple[int, str, str]] = []
        self.foreground_calls = 0
        self.order: list[tuple[str, object]] = []

    def _transcribe(self, wav_bytes: bytes) -> str:
        self.transcribed.append(wav_bytes)
        return self.transcript

    def _foreground(self) -> tuple[int, str, str]:
        self.foreground_calls += 1
        if self.windows_in_front:
            return self.windows_in_front[-1]
        return (0, "", "")

    def _bring_back(self, handle: int) -> bool:
        self.order.append(("front", int(handle)))
        return True

    def _window_is_gone(self, handle: int) -> bool:
        self.order.append(("front", int(handle)))
        return False

    def _session(self, **overrides) -> VoiceSession:
        options = {
            "text_mode": True,
            "input_target": "auto",
            "min_hold_ms": 400,
        }
        options.update(overrides)
        restore_window = options.pop("restore_window", self._bring_back)
        settings = VoiceSessionSettings(**options)
        return VoiceSession(
            settings,
            transcribe=self._transcribe,
            foreground=self._foreground,
            restore_window=restore_window,
        )

    def _wait_for_injections(self, session: VoiceSession, timeout: float = 3.0) -> None:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if session.injection_count >= 1:
                return
            time.sleep(0.01)

    def test_the_press_remembers_the_window_in_front(self) -> None:
        self.windows_in_front.append((4242, "Notepad", "Documents - Notepad"))
        session = self._session()

        self.assertTrue(session.press(now=0.0))

        self.assertEqual(
            session.remembered_window,
            (4242, "Notepad", "Documents - Notepad"),
        )

    def test_the_other_targets_do_not_ask_for_the_window(self) -> None:
        for target in ("asr", "windows"):
            session = self._session(input_target=target)

            self.assertTrue(session.press(now=0.0))

            self.assertEqual(self.foreground_calls, 0, target)
            self.assertEqual(session.remembered_window, (0, "", ""), target)

    def test_the_remembered_window_comes_to_the_front_before_the_typing(self) -> None:
        session = self._session()

        def record(text: str) -> None:
            self.order.append(("typed", text))

        self.windows_in_front.append((4242, "Notepad", "Documents - Notepad"))
        with mock.patch.object(
            raw_input_bridge, "send_text", side_effect=record
        ):
            session.press(now=0.0)
            session.append_pcm([1, 2, 3])
            session.release(now=1.0)
            self._wait_for_injections(session)

        self.assertEqual(
            self.order,
            [("front", 4242), ("typed", "hello")],
        )

    def test_a_remembered_window_that_is_gone_still_takes_the_text(self) -> None:
        """A closed window must not swallow the transcript."""

        stream = io.StringIO()
        self.windows_in_front.append((4242, "Notepad", "Documents - Notepad"))

        def record(text: str) -> None:
            self.order.append(("typed", text))

        session = self._session(restore_window=self._window_is_gone)
        with mock.patch.object(
            raw_input_bridge, "send_text", side_effect=record
        ), redirect_stdout(stream):
            session.press(now=0.0)
            session.append_pcm([1, 2, 3])
            session.release(now=1.0)
            self._wait_for_injections(session)
            time.sleep(0.05)

        # The text is typed into the window that has the focus now.
        self.assertEqual(self.order, [("front", 4242), ("typed", "hello")])
        self.assertIn("target_window_gone", stream.getvalue())

    def test_a_press_without_a_window_types_into_the_focus(self) -> None:
        def record(text: str) -> None:
            self.order.append(("typed", text))

        session = self._session()
        with mock.patch.object(
            raw_input_bridge, "send_text", side_effect=record
        ):
            session.press(now=0.0)
            session.append_pcm([1, 2, 3])
            session.release(now=1.0)
            self._wait_for_injections(session)

        self.assertEqual(self.order, [("typed", "hello")])

    def test_the_auto_target_transcribes_like_the_asr_target(self) -> None:
        session = self._session()

        with mock.patch.object(raw_input_bridge, "send_text"):
            session.press(now=0.0)
            session.append_pcm([1, 2, 3])
            session.release(now=1.0)
            self._wait_for_injections(session)

        self.assertEqual(len(self.transcribed), 1)

    def test_the_repeated_press_keeps_the_first_window(self) -> None:
        session = self._session()
        self.windows_in_front.append((1111, "First", "First"))

        self.assertTrue(session.press(now=0.0))
        self.windows_in_front.append((2222, "Second", "Second"))
        # G1: the repeated key-down of the firmware starts nothing again.
        self.assertFalse(session.press(now=0.2))

        self.assertEqual(session.remembered_window[0], 1111)


if __name__ == "__main__":
    unittest.main()
