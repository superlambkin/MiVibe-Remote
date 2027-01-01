#!/usr/bin/env python3
"""Guarded push-to-talk session around one remote microphone press.

The Xiaomi firmware repeats the microphone request while the button is held
and re-sends it right after a release, so the recording session needs explicit
guards: it starts once, keeps the first key-down as the hold reference, drops
too-short presses, ignores a bounce inside the debounce window, and hands the
recorded audio to a worker thread so the ASR request never blocks the input
path.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
import json
import os
import struct
import threading
import time
from typing import Callable
import urllib.request

from .voice_asr import (
    DEFAULT_ASR_LANGUAGE,
    DEFAULT_ASR_TIMEOUT,
    DEFAULT_ASR_URL,
    DEFAULT_SAMPLE_RATE,
    transcribe_wav,
    wav_bytes_from_pcm,
)

DEFAULT_GLASSES_REMOTE_VOICE_URL = (
    f"http://127.0.0.1:{int(os.environ.get('AIGLASSES_BRIDGE_PORT', '8765'))}/live/remote-voice"
)
DEFAULT_REMOTE_VOICE_TTL_SECONDS = 60.0


def post_glasses_remote_voice(
    active: bool,
    *,
    url: str = DEFAULT_GLASSES_REMOTE_VOICE_URL,
    ttl_seconds: float = DEFAULT_REMOTE_VOICE_TTL_SECONDS,
    source: str = "mi_remote",
    timeout: float = 1.0,
) -> bool:
    """Notify the AI glasses bridge whether Mi remote voice input is active.

    Best-effort over loopback with proxies disabled so it never blocks or
    crashes the remote bridge when the glasses bridge is offline.
    """

    payload = json.dumps(
        {
            "active": bool(active),
            "ttl_seconds": float(ttl_seconds),
            "source": str(source or "mi_remote"),
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(req, timeout=timeout) as resp:
            return 200 <= int(getattr(resp, "status", 200)) < 300
    except Exception:  # noqa: BLE001 - glasses bridge may be stopped
        return False


class RemoteVoiceNotifier:
    """Non-blocking, FIFO-ordered notifier for AI glasses mic suppression."""

    def __init__(
        self,
        sender: Callable[[bool], object] | None = None,
        *,
        url: str = DEFAULT_GLASSES_REMOTE_VOICE_URL,
        ttl_seconds: float = DEFAULT_REMOTE_VOICE_TTL_SECONDS,
        source: str = "mi_remote",
    ) -> None:
        self._sender = sender or (
            lambda active: post_glasses_remote_voice(
                active,
                url=url,
                ttl_seconds=ttl_seconds,
                source=source,
            )
        )
        self._lock = threading.Lock()
        self._cond = threading.Condition(self._lock)
        self._queue: deque[bool] = deque()
        self._worker: threading.Thread | None = None
        self._sending = False

    def notify(self, active: bool) -> None:
        """Enqueue a state transition without blocking the caller."""

        flag = bool(active)
        with self._cond:
            if self._queue and self._queue[-1] == flag:
                return
            self._queue.append(flag)
            if self._worker is None or not self._worker.is_alive():
                self._worker = threading.Thread(
                    target=self._run,
                    name="mivibe-remote-voice-notify",
                    daemon=True,
                )
                self._worker.start()
            self._cond.notify()

    def flush(self, timeout: float = 0.5) -> None:
        """Wait briefly for queued notifications to finish sending."""

        deadline = time.monotonic() + max(0.0, float(timeout))
        with self._cond:
            while self._queue or self._sending:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    return
                self._cond.wait(timeout=remaining)

    def _run(self) -> None:
        while True:
            with self._cond:
                if not self._queue:
                    self._worker = None
                    self._cond.notify_all()
                    return
                flag = self._queue.popleft()
                self._sending = True
            try:
                self._sender(flag)
            except Exception:  # noqa: BLE001 - best-effort side-channel
                pass
            finally:
                with self._cond:
                    self._sending = False
                    if not self._queue:
                        self._cond.notify_all()


@dataclass(frozen=True)
class VoiceSessionSettings:
    """Runtime settings of the voice-to-text path."""

    text_mode: bool = False
    input_target: str = "asr"
    asr_url: str = DEFAULT_ASR_URL
    asr_language: str = DEFAULT_ASR_LANGUAGE
    asr_timeout: float = DEFAULT_ASR_TIMEOUT
    min_hold_ms: int = 1000
    release_debounce_ms: int = 250
    sample_rate: int = DEFAULT_SAMPLE_RATE
    # Where the sound comes from: the remote, or a device of Windows.
    audio_source: str = "remote"
    audio_device: str = ""

    @classmethod
    def from_config(cls, config: dict) -> "VoiceSessionSettings":
        """Build the settings from the shared per-user configuration."""

        from .xiaomi_config import voice_settings

        section = voice_settings(config)
        return cls(
            text_mode=bool(section["text_mode"]),
            input_target=str(section.get("input_target") or "asr"),
            asr_url=str(section["asr_url"]),
            asr_language=str(section["asr_language"]),
            asr_timeout=float(section["asr_timeout"]),
            min_hold_ms=int(section["min_hold_ms"]),
            release_debounce_ms=int(section["release_debounce_ms"]),
            audio_source=str(section.get("audio_source") or "remote"),
            audio_device=str(section.get("audio_device") or ""),
        )


class VoiceSession:
    """Record one microphone hold and turn it into typed text."""

    def __init__(
        self,
        settings: VoiceSessionSettings | None = None,
        transcribe: Callable[[bytes], str] | None = None,
        inject_text: Callable[[str], None] | None = None,
        clock: Callable[[], float] | None = None,
        foreground: Callable[[], tuple[int, str, str]] | None = None,
        restore_window: Callable[[int], bool] | None = None,
        on_voice_active: Callable[[bool], None] | None = None,
    ) -> None:
        self.settings = settings or VoiceSessionSettings()
        self._transcribe = transcribe or self._default_transcribe
        self._inject_text = inject_text or self._default_inject_text
        self._clock = clock or time.monotonic
        self._foreground = foreground or self._default_foreground_window
        self._restore_window = restore_window
        self._on_voice_active = on_voice_active
        self._lock = threading.Lock()
        self._active = False
        self._started_at = 0.0
        self._last_release_at = float("-inf")
        self._pcm = bytearray()
        self._session_count = 0
        self._injection_count = 0
        self._device_source = None
        # The window that was in front when the press started (auto mode).
        self._remembered_window = (0, "", "")

    def start_device_source(self, device: str) -> bool:
        """Take the sound from a recording device of Windows.

        The remote brings its own microphone over the air, so this is
        only used when the user asked for a device of Windows.
        """

        name = str(device or "").strip()
        if not name:
            return False
        try:
            from bridges.audio.audio_router import (
                MicrophoneSource,
                find_input_device,
            )
        except Exception:
            return False
        try:
            # The cable is the sound of the remote, so it is asked for on
            # purpose: the user chose it as the source of the voice input.
            index = find_input_device(name, allow_cable=True)
        except Exception:
            return False
        if index is None or int(index) < 0:
            return False
        try:
            source = MicrophoneSource(int(index), name)
            # 開いただけでは音は来ない。start() を呼ばないと、
            # PortAudio のコールバックが一度も働かず無音のまま。
            source.start()
        except Exception:
            return False
        self._device_source = source
        return True

    def stop_device_source(self) -> None:
        """Let go of the recording device."""

        source = self._device_source
        self._device_source = None
        if source is None:
            return
        for name in ("close", "stop"):
            closer = getattr(source, name, None)
            if callable(closer):
                try:
                    closer()
                except Exception:
                    pass
                return

    @property
    def device_source(self):
        """The recording device of Windows that is open, when there is one."""

        return self._device_source

    @property
    def active(self) -> bool:
        with self._lock:
            return self._active

    @property
    def session_count(self) -> int:
        """Number of recording sessions that were started."""

        with self._lock:
            return self._session_count

    @property
    def injection_count(self) -> int:
        """Number of transcripts that were typed into the focused window."""

        with self._lock:
            return self._injection_count

    @property
    def remembered_window(self) -> tuple[int, str, str]:
        """The window that was in front when the press started (auto mode)."""

        return self._remembered_window

    def set_sample_rate(self, sample_rate: int) -> None:
        """Follow the sample rate the remote actually negotiated."""

        rate = max(1, int(sample_rate))
        if rate != self.settings.sample_rate:
            self.settings = VoiceSessionSettings(
                text_mode=self.settings.text_mode,
                input_target=self.settings.input_target,
                asr_url=self.settings.asr_url,
                asr_language=self.settings.asr_language,
                asr_timeout=self.settings.asr_timeout,
                min_hold_ms=self.settings.min_hold_ms,
                release_debounce_ms=self.settings.release_debounce_ms,
                sample_rate=rate,
            )

    def press(self, now: float | None = None) -> bool:
        """Start the recording session once (guards G1 and G3)."""

        moment = self._moment(now)
        with self._lock:
            if self._active:
                # G1: a repeated key-down must not restart the session, drop
                # the recorded buffer or move the hold reference.
                return False
            if (
                moment - self._last_release_at
                < self.settings.release_debounce_ms / 1000.0
            ):
                # G3: ignore a bounce that arrives right after a release.
                return False
            self._start(moment)
        self._notify_voice_active(True)
        return True

    def ensure_started(self, now: float | None = None) -> bool:
        """Start the session when the firmware skipped the key-down."""

        moment = self._moment(now)
        with self._lock:
            if self._active:
                return False
            self._start(moment)
        self._notify_voice_active(True)
        return True

    def release(self, now: float | None = None) -> bool:
        """Finish the session and hand the audio to the ASR worker.

        The ASR request runs on its own thread, so the caller (the input or
        hook thread) never waits for the server (guards G2, G6 and G7).
        """

        moment = self._moment(now)
        with self._lock:
            if not self._active:
                # G7: a repeated release must not inject a second time.
                return False
            self._active = False
            self._last_release_at = moment
            hold_ms = (moment - self._started_at) * 1000.0
            pcm = bytes(self._pcm)
            self._pcm = bytearray()
        self._notify_voice_active(False)
        if hold_ms < self.settings.min_hold_ms:
            # G2: a tap is not a dictation request, so drop the recording.
            print(
                f"XIAOMI VOICE discarded hold_ms={hold_ms:.0f} "
                f"min_hold_ms={self.settings.min_hold_ms}",
                flush=True,
            )
            return True
        if self.settings.input_target == "windows":
            # The voice typing of Windows writes the text on its own, so a
            # second transcription would type everything twice.
            print(
                "XIAOMI VOICE windows_target "
                "(the voice typing of Windows handles the text)",
                flush=True,
            )
            return True
        if not self.settings.text_mode:
            # The path to the text is switched off in the settings.  The
            # reason is written down, because a press without any answer
            # looks like a broken remote.
            print(
                "XIAOMI VOICE text_mode_disabled "
                "(the voice to text path is off in the settings)",
                flush=True,
            )
            return True
        samples = list(struct.unpack(f"<{len(pcm) // 2}h", pcm)) if pcm else []
        threading.Thread(
            target=self._run_asr,
            args=(samples,),
            name="xiaomi-voice-asr",
            daemon=True,
        ).start()
        return True

    def append_pcm(self, samples: list[int]) -> None:
        """Store decoded audio of the running session."""

        if not samples:
            return
        packed = struct.pack(
            f"<{len(samples)}h",
            *[max(-32768, min(32767, int(sample))) for sample in samples],
        )
        with self._lock:
            if not self._active:
                return
            self._pcm.extend(packed)

    def abort(self) -> None:
        """Drop the running session without sending anything."""

        was_active = False
        with self._lock:
            was_active = self._active
            self._active = False
            self._pcm = bytearray()
        if was_active:
            self._notify_voice_active(False)

    def _notify_voice_active(self, active: bool) -> None:
        callback = self._on_voice_active
        if callback is None:
            return
        try:
            callback(bool(active))
        except Exception:  # noqa: BLE001 - never disrupt the remote mic path
            pass

    def _start(self, moment: float) -> None:
        self._active = True
        self._started_at = moment
        self._pcm = bytearray()
        self._session_count += 1
        # The window of the press is kept at the first moment, so the
        # text goes back to it even when another window comes to the
        # front while the microphone is held.
        self._remembered_window = self._capture_foreground_window()

    def _capture_foreground_window(self) -> tuple[int, str, str]:
        """The window that is in front at the first moment of the press."""

        if self.settings.input_target != "auto":
            return (0, "", "")
        try:
            handle, window_class, title = self._foreground()
            return (int(handle or 0), str(window_class or ""), str(title or ""))
        except Exception:  # noqa: BLE001 - the desktop may not be there
            return (0, "", "")

    def _moment(self, now: float | None) -> float:
        if now is not None:
            return float(now)
        return float(self._clock())

    def _default_transcribe(self, wav_bytes: bytes) -> str:
        return transcribe_wav(
            wav_bytes,
            url=self.settings.asr_url,
            language=self.settings.asr_language,
            timeout=self.settings.asr_timeout,
        )

    def _default_foreground_window(self) -> tuple[int, str, str]:
        from bridges import raw_input_bridge

        return raw_input_bridge.foreground_window()

    def _default_inject_text(self, text: str) -> None:
        from bridges import raw_input_bridge

        if self.settings.input_target == "auto":
            self._restore_the_remembered_window(raw_input_bridge)
        raw_input_bridge.send_text(text)

    def _restore_the_remembered_window(self, bridge) -> None:
        """Put the window of the press in front of the typed text.

        The window can be gone while the microphone was held, so the
        text falls back to the window that has the focus now.
        """

        handle = self._remembered_window[0]
        if not handle:
            return
        restore = self._restore_window
        if restore is not None:
            brought = bool(restore(int(handle)))
        else:
            brought = bool(bridge.bring_the_window_to_the_front(int(handle)))
        if not brought:
            print(
                "XIAOMI VOICE target_window_gone "
                "(the window of the press is away, so the text goes to "
                "the window that has the focus)",
                flush=True,
            )

    def _run_asr(self, samples: list[int]) -> None:
        try:
            if not samples:
                print("XIAOMI VOICE no_audio", flush=True)
                return
            wav_bytes = wav_bytes_from_pcm(samples, self.settings.sample_rate)
            text = self._transcribe(wav_bytes)
            if not text or not text.strip():
                # G5: an empty transcript is never typed into the window.
                print("XIAOMI VOICE empty_transcript", flush=True)
                return
            self._inject_text(text.strip())
            with self._lock:
                self._injection_count += 1
            print(f"XIAOMI VOICE typed chars={len(text.strip())}", flush=True)
        except Exception as exc:
            # G4: an ASR failure is logged only. The bridge keeps running and
            # the next press still works.
            print(f"XIAOMI VOICE ERROR {type(exc).__name__}: {exc}", flush=True)
