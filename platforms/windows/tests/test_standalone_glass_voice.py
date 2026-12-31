"""The voice of the glasses becomes words on the screen.

The glasses send their microphone as Opus packets over BLE.  The
program asks the bridge of the glasses for that voice, and the bridge
turns it into words.
"""

from __future__ import annotations

from pathlib import Path
import sys
import unittest
from unittest import mock


SOURCE = Path(__file__).resolve().parents[1] / "source"
sys.path.insert(0, str(SOURCE))

from standalone import glass_bridge
from standalone import web_api


class GlassVoiceTests(unittest.TestCase):
    """The voice of the glasses goes through the API of the program."""

    def test_the_voice_is_asked_from_the_bridge(self) -> None:
        """The bridge is asked for the voice of the glasses."""

        asked: list[tuple[str, dict]] = []

        def fake_try_glass(path, payload=None, timeout=90.0):
            asked.append((path, dict(payload or {})))
            return {
                "ok": True,
                "text": "こんにちは",
                "answer": "こんにちは",
                "packet_count": 42,
                "duration_s": 3.2,
            }

        with mock.patch.object(glass_bridge, "try_glass", fake_try_glass):
            answer = web_api._glass_voice({"seconds": 5.0, "chat": True, "speak": True})

        self.assertEqual(asked[0][0], "/voice")
        self.assertEqual(asked[0][1]["seconds"], 5.0)
        self.assertIs(asked[0][1]["chat"], True)
        self.assertIs(asked[0][1]["speak"], True)
        self.assertEqual(answer["text"], "こんにちは")

    def test_the_seconds_are_bounded(self) -> None:
        """The length of the listening is not left to the screen."""

        asked: list[dict] = []

        def fake_try_glass(path, payload=None, timeout=90.0):
            asked.append(dict(payload or {}))
            return {"ok": True, "text": "", "packet_count": 0}

        with mock.patch.object(glass_bridge, "try_glass", fake_try_glass):
            web_api._glass_voice({"seconds": 900})

        self.assertLessEqual(asked[0]["seconds"], 60.0)
        self.assertGreaterEqual(asked[0]["seconds"], 1.0)

    def test_a_glasses_that_says_nothing_says_so(self) -> None:
        """When there is no voice, the screen is told so."""

        def fake_try_glass(path, payload=None, timeout=90.0):
            return {"ok": False, "error": "the glasses did not answer", "text": ""}

        with mock.patch.object(glass_bridge, "try_glass", fake_try_glass):
            answer = web_api._glass_voice({})

        self.assertIs(answer["ok"], False)
        self.assertIn("did not answer", answer["error"])


if __name__ == "__main__":
    unittest.main()
