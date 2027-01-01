from __future__ import annotations

import sys
import threading
import time
import unittest
from unittest import mock
import wave
from io import BytesIO
from pathlib import Path


SOURCE_ROOT = Path(__file__).resolve().parents[1] / "source"
if str(SOURCE_ROOT) not in sys.path:
    sys.path.insert(0, str(SOURCE_ROOT))

from bridges.xiaomi.voice_asr import VoiceAsrError  # noqa: E402
from bridges.xiaomi.voice_session import (  # noqa: E402
    VoiceSession,
    VoiceSessionSettings,
)


class VoiceSessionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.transcript = "hello"
        self.transcribed: list[bytes] = []
        self.injected: list[str] = []
        self.transcribe_threads: list[int] = []
        self.transcribe_error: Exception | None = None
        self.transcribe_delay = 0.0

    def _transcribe(self, wav_bytes: bytes) -> str:
        self.transcribed.append(wav_bytes)
        self.transcribe_threads.append(threading.get_ident())
        if self.transcribe_delay:
            time.sleep(self.transcribe_delay)
        if self.transcribe_error is not None:
            raise self.transcribe_error
        return self.transcript

    def _inject(self, text: str) -> None:
        self.injected.append(text)

    def _session(self, **overrides) -> VoiceSession:
        options = {
            "text_mode": True,
            "asr_url": "http://127.0.0.1:9000/asr",
            "asr_language": "ja",
            "asr_timeout": 5.0,
            "min_hold_ms": 400,
            "release_debounce_ms": 250,
        }
        options.update(overrides)
        settings = VoiceSessionSettings(**options)
        return VoiceSession(
            settings,
            transcribe=self._transcribe,
            inject_text=self._inject,
        )

    def _wait_for_injections(self, count: int, timeout: float = 3.0) -> None:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if len(self.injected) >= count:
                return
            time.sleep(0.01)

    def _wait_for_transcriptions(self, count: int, timeout: float = 3.0) -> None:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if len(self.transcribed) >= count:
                return
            time.sleep(0.01)

    @staticmethod
    def _sample_count(wav_bytes: bytes) -> int:
        with wave.open(BytesIO(wav_bytes), "rb") as handle:
            return handle.getnframes()

    def test_guard_g1_repeated_key_down_keeps_one_session_and_its_buffer(self) -> None:
        session = self._session()

        self.assertTrue(session.press(now=0.0))
        session.append_pcm([1, 2, 3])
        # The firmware repeats the key-down while the button is held.
        self.assertFalse(session.press(now=0.2))
        session.append_pcm([4, 5])
        self.assertTrue(session.release(now=1.0))
        self._wait_for_injections(1)

        self.assertEqual(session.session_count, 1)
        self.assertEqual(len(self.transcribed), 1)
        # The repeated key-down neither dropped nor restarted the buffer.
        self.assertEqual(self._sample_count(self.transcribed[0]), 5)
        self.assertEqual(self.injected, ["hello"])

    def test_guard_g1_keeps_the_hold_of_the_first_key_down(self) -> None:
        session = self._session(min_hold_ms=400)

        session.press(now=0.0)
        session.append_pcm([1, 2, 3])
        session.press(now=0.3)
        # The hold is measured from the first key-down, so this release is
        # long enough even though the last key-down was recent.
        session.release(now=0.45)

        self.assertEqual(len(self.transcribed), 1)

    def test_guard_g2_drops_a_hold_shorter_than_the_minimum(self) -> None:
        session = self._session()

        session.press(now=0.0)
        session.append_pcm([1, 2, 3])
        session.release(now=0.2)

        self.assertEqual(self.transcribed, [])
        self.assertEqual(self.injected, [])

    def test_guard_g3_ignores_a_press_inside_the_release_debounce(self) -> None:
        session = self._session()

        session.press(now=0.0)
        session.append_pcm([1, 2, 3])
        session.release(now=1.0)
        self._wait_for_injections(1)
        self.assertEqual(len(self.injected), 1)

        # The button bounced right after the release.
        self.assertFalse(session.press(now=1.1))
        session.append_pcm([7, 8])
        session.release(now=1.2)

        self.assertEqual(len(self.transcribed), 1)
        self.assertEqual(len(self.injected), 1)
        self.assertEqual(session.session_count, 1)

    def test_guard_g4_contains_an_asr_failure(self) -> None:
        session = self._session()
        self.transcribe_error = VoiceAsrError("server unreachable")

        session.press(now=0.0)
        session.append_pcm([1, 2, 3])
        # The failure must not escape the release.
        session.release(now=1.0)
        self._wait_for_transcriptions(1)
        time.sleep(0.05)

        self.assertEqual(self.injected, [])
        # The session survives, so the next press still works.
        self.transcribe_error = None
        session.press(now=2.0)
        session.append_pcm([4, 5])
        session.release(now=3.0)
        self._wait_for_injections(1)

        self.assertEqual(self.injected, ["hello"])

    def test_guard_g5_does_not_type_an_empty_transcript(self) -> None:
        session = self._session()
        self.transcript = "   \n\t "

        session.press(now=0.0)
        session.append_pcm([1, 2, 3])
        session.release(now=1.0)
        self._wait_for_transcriptions(1)
        time.sleep(0.05)

        self.assertEqual(len(self.transcribed), 1)
        self.assertEqual(self.injected, [])

    def test_guard_g6_releases_without_waiting_for_the_asr_server(self) -> None:
        session = self._session()
        self.transcribe_delay = 0.6

        session.press(now=0.0)
        session.append_pcm([1, 2, 3])

        started = time.monotonic()
        session.release(now=1.0)
        elapsed = time.monotonic() - started

        # The release returns immediately and the ASR runs on another thread.
        self.assertLess(elapsed, 0.2)
        self.assertNotEqual(self.transcribe_threads[0], threading.get_ident())
        self._wait_for_injections(1)
        self.assertEqual(self.injected, ["hello"])

    def test_guard_g7_release_is_idempotent(self) -> None:
        session = self._session()

        session.press(now=0.0)
        session.append_pcm([1, 2, 3])
        self.assertTrue(session.release(now=1.0))
        self.assertFalse(session.release(now=1.1))
        self._wait_for_injections(1)
        time.sleep(0.05)

        self.assertEqual(len(self.transcribed), 1)
        self.assertEqual(self.injected, ["hello"])

    def test_text_mode_off_keeps_the_cable_path_only(self) -> None:
        session = self._session(text_mode=False)

        session.press(now=0.0)
        session.append_pcm([1, 2, 3])
        session.release(now=1.0)
        time.sleep(0.05)

        self.assertEqual(self.transcribed, [])
        self.assertEqual(self.injected, [])

    def test_text_mode_off_says_why_nothing_happens(self) -> None:
        """A press without any answer must leave a trace in the log."""

        import io
        from contextlib import redirect_stdout

        session = self._session(text_mode=False)
        stream = io.StringIO()
        with redirect_stdout(stream):
            session.press(now=0.0)
            session.append_pcm([1, 2, 3])
            session.release(now=1.0)
            time.sleep(0.05)

        self.assertIn("text_mode_disabled", stream.getvalue())

    def test_the_windows_target_does_not_transcribe(self) -> None:
        """The voice typing of Windows writes the text on its own."""

        session = self._session(input_target="windows")

        session.press(now=0.0)
        session.append_pcm([1, 2, 3])
        session.release(now=1.0)
        time.sleep(0.05)

        self.assertEqual(self.transcribed, [])
        self.assertEqual(self.injected, [])

    def test_the_windows_target_says_that_it_handles_the_text(self) -> None:
        import io
        from contextlib import redirect_stdout

        session = self._session(input_target="windows")
        stream = io.StringIO()
        with redirect_stdout(stream):
            session.press(now=0.0)
            session.append_pcm([1, 2, 3])
            session.release(now=1.0)
            time.sleep(0.05)

        self.assertIn("windows_target", stream.getvalue())

    def test_repeated_request_does_not_open_a_second_session(self) -> None:
        session = self._session()

        self.assertTrue(session.press(now=0.0))
        self.assertFalse(session.press(now=0.05))
        self.assertFalse(session.ensure_started(now=0.1))
        self.assertEqual(session.session_count, 1)

    def test_transcript_is_typed_with_the_shared_text_injection(self) -> None:
        from unittest import mock

        from bridges import raw_input_bridge

        session = VoiceSession(
            VoiceSessionSettings(text_mode=True),
            transcribe=self._transcribe,
        )

        def record(text: str) -> None:
            self.injected.append(text)

        with mock.patch.object(
            raw_input_bridge, "send_text", side_effect=record
        ) as send_text:
            session.press(now=0.0)
            session.append_pcm([1, 2, 3])
            session.release(now=1.0)
            self._wait_for_injections(1)

        send_text.assert_called_once_with("hello")
        self.assertEqual(self.injected, ["hello"])

    def test_empty_transcript_is_not_typed_with_the_shared_text_injection(self) -> None:
        from unittest import mock

        from bridges import raw_input_bridge

        self.transcript = "  "
        session = VoiceSession(
            VoiceSessionSettings(text_mode=True),
            transcribe=self._transcribe,
        )

        with mock.patch.object(raw_input_bridge, "send_text") as send_text:
            session.press(now=0.0)
            session.append_pcm([1, 2, 3])
            session.release(now=1.0)
            self._wait_for_transcriptions(1)
            time.sleep(0.05)

        send_text.assert_not_called()

    def test_settings_come_from_the_shared_configuration(self) -> None:
        from bridges.xiaomi import xiaomi_config

        config = xiaomi_config.default_config()
        config["voice"]["text_mode"] = True
        config["voice"]["asr_url"] = "http://127.0.0.1:9100/asr"

        settings = VoiceSessionSettings.from_config(config)

        self.assertTrue(settings.text_mode)
        self.assertEqual(settings.asr_url, "http://127.0.0.1:9100/asr")
        self.assertEqual(settings.asr_language, "ja")
        self.assertEqual(settings.asr_timeout, 30.0)
        self.assertEqual(settings.min_hold_ms, 1000)
        self.assertEqual(settings.release_debounce_ms, 250)



class VoiceDeviceSourceTests(unittest.TestCase):
    """The sound of the voice input can come from a device of Windows."""

    def test_the_settings_carry_the_source_of_the_sound(self) -> None:
        settings = VoiceSessionSettings.from_config(
            {"voice": {"audio_source": "device", "audio_device": "CABLE Output"}}
        )
        self.assertEqual(settings.audio_source, "device")
        self.assertEqual(settings.audio_device, "CABLE Output")

    def test_the_source_of_the_sound_is_the_remote_by_default(self) -> None:
        settings = VoiceSessionSettings.from_config({})
        self.assertEqual(settings.audio_source, "remote")
        self.assertEqual(settings.audio_device, "")

    def test_a_device_that_is_not_there_is_refused(self) -> None:
        session = VoiceSession(VoiceSessionSettings())
        self.assertFalse(session.start_device_source("nothing-like-this"))

    def test_a_device_without_a_name_is_refused(self) -> None:
        session = VoiceSession(VoiceSessionSettings())
        self.assertFalse(session.start_device_source(""))

    def test_a_device_that_is_there_is_opened(self) -> None:
        session = VoiceSession(VoiceSessionSettings())
        with mock.patch(
            "bridges.audio.audio_router.find_input_device", return_value=32
        ), mock.patch("bridges.audio.audio_router.MicrophoneSource") as source:
            self.assertTrue(session.start_device_source("CABLE Output"))
            source.assert_called_once()
        session.stop_device_source()

    def test_the_device_is_closed_when_the_wait_is_over(self) -> None:
        session = VoiceSession(VoiceSessionSettings())
        closed = []
        started = []

        class FakeSource:
            def __init__(self, index: int, label: str) -> None:
                self.index = index
                self.label = label

            def start(self) -> None:
                # 開いたあと start() を呼ばれる（呼ばないと無音）。
                started.append(True)

            def close(self) -> None:
                closed.append(True)

        with mock.patch(
            "bridges.audio.audio_router.find_input_device", return_value=32
        ), mock.patch(
            "bridges.audio.audio_router.MicrophoneSource", FakeSource
        ):
            self.assertTrue(session.start_device_source("CABLE Output"))
            session.stop_device_source()
        self.assertEqual(closed, [True])
        self.assertEqual(started, [True], "the source was not started")


    def test_the_cable_is_asked_for_on_purpose(self) -> None:
        # ケーブルはリモコンの音なので、既定では入れない。声の入力に
        # 選んだときは、意図して要求する。
        asked: list[bool] = []

        def fake_find(name: str, allow_cable: bool = False) -> int:
            asked.append(allow_cable)
            return 32

        session = VoiceSession(VoiceSessionSettings())
        with mock.patch(
            "bridges.audio.audio_router.find_input_device", fake_find
        ), mock.patch("bridges.audio.audio_router.MicrophoneSource"):
            self.assertTrue(session.start_device_source("CABLE Output"))
        self.assertEqual(asked, [True])
        session.stop_device_source()


if __name__ == "__main__":
    unittest.main()


class DeviceSourceStartTests(unittest.TestCase):
    """The recording device of the glasses is started."""

    def test_the_device_source_is_started(self) -> None:
        """開いたあと start() を呼ぶ（呼ばないと無音のまま）。"""

        from bridges.audio import audio_router

        started: list[bool] = []

        class FakeSource:
            def __init__(self, index, name):
                self.index = index
                self.name = name

            def start(self):
                started.append(True)

        session = VoiceSession(VoiceSessionSettings())
        with mock.patch.object(
            audio_router, "MicrophoneSource", FakeSource
        ), mock.patch.object(
            audio_router, "find_input_device", lambda *a, **k: 3
        ):
            ok = session.start_device_source("マイク")

        self.assertTrue(ok)
        self.assertEqual(started, [True])
        session.stop_device_source()


class RemoteVoiceSuppressionCallbackTests(unittest.TestCase):
    """Mi remote mic press/release emits ordered suppression signals."""

    def test_voice_session_emits_true_once_and_false_on_release_or_abort(self) -> None:
        events: list[bool] = []
        session = VoiceSession(
            VoiceSessionSettings(min_hold_ms=400, release_debounce_ms=250, text_mode=False),
            on_voice_active=events.append,
        )

        self.assertTrue(session.press(now=0.0))
        self.assertFalse(session.press(now=0.1))  # G1 duplicate ignored
        self.assertTrue(session.release(now=0.5))
        self.assertFalse(session.release(now=0.6))  # G7 duplicate ignored
        self.assertEqual(events, [True, False])

        # Abort while active sends False; abort while idle does nothing.
        self.assertTrue(session.ensure_started(now=1.0))
        session.abort()
        session.abort()
        self.assertEqual(events, [True, False, True, False])

    def test_remote_voice_notifier_preserves_fifo_order_and_dedupes(self) -> None:
        from bridges.xiaomi.voice_session import RemoteVoiceNotifier

        sent: list[bool] = []
        gate = threading.Event()

        def sender(flag: bool) -> None:
            if flag:
                gate.wait(timeout=1.0)
            sent.append(flag)

        notifier = RemoteVoiceNotifier(sender=sender)
        notifier.notify(True)
        notifier.notify(True)  # deduped
        notifier.notify(False)
        gate.set()
        notifier.flush(timeout=2.0)
        self.assertEqual(sent, [True, False])
