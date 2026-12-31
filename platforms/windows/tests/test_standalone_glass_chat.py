"""The screen of the glasses is a conversation.

The user writes a message, the agent answers, and the picture of the
glasses can be put into the talk.  The answer can be spoken as well.
"""

from __future__ import annotations

import json
from pathlib import Path
import sys
import unittest
from unittest import mock


SOURCE = Path(__file__).resolve().parents[1] / "source"
sys.path.insert(0, str(SOURCE))

from standalone import glass_bridge
from standalone import web_api


class _Request:
    """A request that the API can answer."""

    def __init__(self, method: str, path: str, body: bytes = b"") -> None:
        self.command = method
        self.path = path
        self.rfile = _Body(body)
        self.headers = {"Content-Length": str(len(body))}


class _Body:
    def __init__(self, data: bytes) -> None:
        self._data = data

    def read(self, size: int = -1) -> bytes:
        return self._data


class GlassChatTests(unittest.TestCase):
    """The talk with the agent goes through the API of the program."""

    def test_the_message_and_the_picture_are_asked(self) -> None:
        """The bridge is asked with the message and the picture."""

        asked: list[tuple[str, dict]] = []

        def fake_try_glass(path, payload=None, timeout=90.0):
            asked.append((path, dict(payload or {})))
            return {"answer": "_cat の写真です", "image": "fullres_1.jpg", "spoken": True}

        with mock.patch.object(
            glass_bridge, "try_glass", fake_try_glass
        ):
            answer = web_api._glass_chat(
                {"message": "これは何？", "image": "fullres_1.jpg", "speak": True}
            )

        self.assertEqual(asked[0][0], "/chat")
        self.assertEqual(asked[0][1]["message"], "これは何？")
        self.assertEqual(asked[0][1]["image"], "fullres_1.jpg")
        self.assertIs(asked[0][1]["speak"], True)
        self.assertEqual(answer["answer"], "_cat の写真です")

    def test_a_talk_without_a_message_is_refused(self) -> None:
        """There is no talk without a message."""

        with self.assertRaises(web_api.ApiError):
            web_api._glass_chat({"message": "   "})


if __name__ == "__main__":
    unittest.main()
