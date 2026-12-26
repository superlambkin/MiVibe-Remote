#!/usr/bin/env python3
"""Send recorded remote audio to a MyWhisperServer ASR endpoint.

The ASR server (POC_020 MyWhisperServer) accepts a multipart POST whose file
part is named ``audio_file`` and answers with plain text, so the standard
library is enough and no third-party dependency is required.
"""

from __future__ import annotations

import struct
import urllib.error
import urllib.request
import uuid
import wave
from io import BytesIO


DEFAULT_ASR_URL = "http://127.0.0.1:9000/asr"
DEFAULT_ASR_LANGUAGE = "ja"
DEFAULT_ASR_TIMEOUT = 30.0
DEFAULT_SAMPLE_RATE = 16000
AUDIO_FILE_FIELD = "audio_file"
AUDIO_FILE_NAME = "voice.wav"
AUDIO_CONTENT_TYPE = "audio/wav"


class VoiceAsrError(Exception):
    """Raised when the ASR request cannot be completed or understood."""


def wav_bytes_from_pcm(
    samples: list[int], sample_rate: int = DEFAULT_SAMPLE_RATE
) -> bytes:
    """Wrap 16-bit mono PCM samples in a RIFF/WAVE container."""

    frames = b"".join(
        struct.pack("<h", max(-32768, min(32767, int(sample)))) for sample in samples
    )
    buffer = BytesIO()
    with wave.open(buffer, "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(max(1, int(sample_rate)))
        handle.writeframes(frames)
    return buffer.getvalue()


def build_multipart_body(wav_bytes: bytes, language: str) -> tuple[bytes, str]:
    """Return the multipart request body and its Content-Type header."""

    boundary = f"----MiVibeVoice{uuid.uuid4().hex}"
    delimiter = f"--{boundary}\r\n".encode("ascii")
    parts: list[bytes] = [
        delimiter,
        (
            f'Content-Disposition: form-data; name="{AUDIO_FILE_FIELD}"; '
            f'filename="{AUDIO_FILE_NAME}"\r\n'
        ).encode("utf-8"),
        f"Content-Type: {AUDIO_CONTENT_TYPE}\r\n\r\n".encode("ascii"),
        bytes(wav_bytes),
        b"\r\n",
    ]
    for name, value in (
        ("language", language),
        ("task", "transcribe"),
        ("output", "txt"),
    ):
        parts.append(delimiter)
        parts.append(f'Content-Disposition: form-data; name="{name}"\r\n\r\n'.encode("utf-8"))
        parts.append(str(value).encode("utf-8"))
        parts.append(b"\r\n")
    parts.append(f"--{boundary}--\r\n".encode("ascii"))
    return b"".join(parts), f"multipart/form-data; boundary={boundary}"


def transcribe_wav(
    wav_bytes: bytes,
    url: str = DEFAULT_ASR_URL,
    language: str = DEFAULT_ASR_LANGUAGE,
    timeout: float = DEFAULT_ASR_TIMEOUT,
) -> str:
    """Transcribe a WAV payload and return the server's plain-text reply."""

    endpoint = str(url).strip() or DEFAULT_ASR_URL
    body, content_type = build_multipart_body(wav_bytes, language)
    request = urllib.request.Request(
        endpoint,
        data=body,
        method="POST",
        headers={"Content-Type": content_type, "Accept": "text/plain"},
    )
    try:
        with urllib.request.urlopen(
            request, timeout=max(0.1, float(timeout))
        ) as response:
            media_type = (
                (response.headers.get("Content-Type") or "").split(";")[0].strip().lower()
            )
            payload = response.read()
    except urllib.error.HTTPError as exc:
        raise VoiceAsrError(f"ASR server returned HTTP {exc.code}") from exc
    except (urllib.error.URLError, OSError, ValueError) as exc:
        raise VoiceAsrError(f"ASR server request failed: {exc}") from exc
    if media_type != "text/plain":
        raise VoiceAsrError(
            f"unexpected ASR response type: {media_type or 'missing'}"
        )
    try:
        return payload.decode("utf-8").strip()
    except UnicodeDecodeError as exc:
        raise VoiceAsrError("ASR response is not valid UTF-8") from exc
