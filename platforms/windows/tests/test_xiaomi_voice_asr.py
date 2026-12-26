from __future__ import annotations

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import socket
import sys
import threading
import unittest
import wave
from io import BytesIO
from pathlib import Path


SOURCE_ROOT = Path(__file__).resolve().parents[1] / "source"
if str(SOURCE_ROOT) not in sys.path:
    sys.path.insert(0, str(SOURCE_ROOT))

from bridges.xiaomi.voice_asr import (  # noqa: E402
    VoiceAsrError,
    build_multipart_body,
    transcribe_wav,
    wav_bytes_from_pcm,
)


class _RecordingHandler(BaseHTTPRequestHandler):
    def do_POST(self) -> None:  # noqa: N802 - http.server API
        length = int(self.headers.get("Content-Length", "0"))
        body = self.rfile.read(length)
        self.server.captured.append({"body": body, "headers": dict(self.headers)})
        status, content_type, payload = self.server.response
        self.send_response(status)
        if content_type:
            self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, *args) -> None:
        return


def start_server(
    status: int = 200,
    content_type: str = "text/plain; charset=utf-8",
    payload: bytes = b"hello",
):
    server = ThreadingHTTPServer(("127.0.0.1", 0), _RecordingHandler)
    server.captured = []
    server.response = (status, content_type, payload)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    host, port = server.server_address[:2]
    return server, f"http://{host}:{port}/asr"


def stop_server(server) -> None:
    server.shutdown()
    server.server_close()


def form_value(body: bytes, name: str) -> str:
    marker = f'name="{name}"'.encode("utf-8")
    index = body.index(marker)
    tail = body[index:]
    value = tail.split(b"\r\n\r\n", 1)[1]
    return value.split(b"\r\n", 1)[0].decode("utf-8")


class VoiceAsrTests(unittest.TestCase):
    def test_wav_bytes_from_pcm_writes_a_mono_riff_wave_header(self) -> None:
        wav_bytes = wav_bytes_from_pcm([0, 1000, -1000, 32767, -32768], 16000)

        self.assertEqual(wav_bytes[:4], b"RIFF")
        self.assertEqual(wav_bytes[8:12], b"WAVE")
        with wave.open(BytesIO(wav_bytes), "rb") as handle:
            self.assertEqual(handle.getnchannels(), 1)
            self.assertEqual(handle.getsampwidth(), 2)
            self.assertEqual(handle.getframerate(), 16000)
            self.assertEqual(handle.getnframes(), 5)
            self.assertEqual(
                handle.readframes(5), b"".join(
                    value.to_bytes(2, "little", signed=True)
                    for value in (0, 1000, -1000, 32767, -32768)
                )
            )

    def test_multipart_body_carries_the_asr_contract(self) -> None:
        wav_bytes = wav_bytes_from_pcm([1, 2, 3])

        body, content_type = build_multipart_body(wav_bytes, "ja")

        self.assertTrue(content_type.startswith("multipart/form-data; boundary="))
        self.assertIn(b'name="audio_file"', body)
        self.assertIn(b'filename="voice.wav"', body)
        self.assertIn(b"Content-Type: audio/wav", body)
        self.assertIn(wav_bytes, body)
        self.assertEqual(form_value(body, "language"), "ja")
        self.assertEqual(form_value(body, "task"), "transcribe")
        self.assertEqual(form_value(body, "output"), "txt")

    def test_transcribe_wav_posts_the_file_and_reads_plain_text(self) -> None:
        server, url = start_server(payload="こんにちは".encode("utf-8"))
        try:
            wav_bytes = wav_bytes_from_pcm([10, 20, 30])

            text = transcribe_wav(wav_bytes, url=url, language="ja", timeout=5.0)
        finally:
            stop_server(server)

        self.assertEqual(text, "こんにちは")
        self.assertEqual(len(server.captured), 1)
        captured = server.captured[0]
        self.assertEqual(captured["headers"]["Content-Type"].split(";")[0],
                         "multipart/form-data")
        self.assertIn(b'name="audio_file"', captured["body"])
        self.assertIn(b'filename="voice.wav"', captured["body"])
        self.assertIn(b"Content-Type: audio/wav", captured["body"])
        self.assertIn(wav_bytes, captured["body"])
        self.assertEqual(form_value(captured["body"], "language"), "ja")
        self.assertEqual(form_value(captured["body"], "task"), "transcribe")
        self.assertEqual(form_value(captured["body"], "output"), "txt")

    def test_transcribe_wav_rejects_a_json_answer(self) -> None:
        server, url = start_server(
            content_type="application/json", payload=b'{"text": "hello"}'
        )
        try:
            with self.assertRaises(VoiceAsrError):
                transcribe_wav(wav_bytes_from_pcm([1]), url=url, timeout=5.0)
        finally:
            stop_server(server)

    def test_transcribe_wav_reports_an_http_error(self) -> None:
        server, url = start_server(status=500, payload=b"boom")
        try:
            with self.assertRaises(VoiceAsrError):
                transcribe_wav(wav_bytes_from_pcm([1]), url=url, timeout=5.0)
        finally:
            stop_server(server)

    def test_transcribe_wav_reports_an_unreachable_server(self) -> None:
        probe = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
        probe.close()

        with self.assertRaises(VoiceAsrError):
            transcribe_wav(
                wav_bytes_from_pcm([1]),
                url=f"http://127.0.0.1:{port}/asr",
                timeout=2.0,
            )


if __name__ == "__main__":
    unittest.main()
