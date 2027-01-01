"""The talk with the glasses is kept, so it can be read again.

The screen of the glasses is a conversation.  The words used to live
only in the screen, so closing the screen lost them.  They are now
written down, so the screen can show the talk of yesterday.
"""

from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock


SOURCE = Path(__file__).resolve().parents[1] / "source"
sys.path.insert(0, str(SOURCE))

from standalone import glass_bridge
from standalone import web_api


class _ContextTests(unittest.TestCase):
    def setUp(self) -> None:
        self._folder = tempfile.TemporaryDirectory()
        self.addCleanup(self._folder.cleanup)
        root = Path(self._folder.name)
        self.context = web_api.ApiContext(
            config_path=root / "config.json",
            keys_path=root / "keys.json",
            log_dir=root / "logs",
        )
        self.history = web_api._chat_history_path(self.context)

    def _fake_chat(self, message: str, image: str, speak: bool) -> dict:
        return {"answer": "はい、こんにちは。", "spoken": speak}


class ChatHistoryTests(_ContextTests):
    """The talk is written down."""

    def test_the_talk_is_written_down(self) -> None:
        """話した言葉と答えが残る。"""

        with mock.patch.object(glass_bridge, "try_glass", lambda *a, **k: self._fake_chat("", "", False)):
            web_api._glass_chat({"message": "今何時？"}, self.context)

        kept = web_api._read_the_talk(self.context)
        self.assertEqual([item["role"] for item in kept], ["user", "assistant"])
        self.assertEqual(kept[0]["text"], "今何時？")
        self.assertEqual(kept[1]["text"], "はい、こんにちは。")

    def test_the_talk_is_kept_in_a_file(self) -> None:
        """ファイルに書かれていて、あとで読める。"""

        with mock.patch.object(glass_bridge, "try_glass", lambda *a, **k: self._fake_chat("", "", False)):
            web_api._glass_chat({"message": "テスト"}, self.context)

        self.assertTrue(self.history.is_file())
        lines = self.history.read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(lines), 2)
        self.assertEqual(json.loads(lines[0])["text"], "テスト")

    def test_the_talk_of_the_voice_is_kept_too(self) -> None:
        """グラスの声で話したことも残る。"""

        answer = {"ok": True, "text": "みゅうみゅう", "answer": "はい", "packet_count": 3}
        with mock.patch.object(glass_bridge, "try_glass", lambda *a, **k: answer):
            web_api._glass_voice({"seconds": 5, "chat": True}, self.context)

        kept = web_api._read_the_talk(self.context)
        self.assertEqual(kept[0]["text"], "みゅうみゅう")
        self.assertEqual(kept[1]["text"], "はい")

    def test_only_the_last_words_are_given(self) -> None:
        """長くなったら、新しいほうだけを返す。"""

        for index in range(30):
            web_api._remember_the_talk(
                self.context,
                [{"role": "user", "text": f"talk {index}", "at": ""}],
            )

        kept = web_api._read_the_talk(self.context, limit=5)

        self.assertEqual(len(kept), 5)
        self.assertEqual(kept[-1]["text"], "talk 29")

    def test_the_talk_can_be_cleared(self) -> None:
        """履歴は消せる。"""

        web_api._remember_the_talk(self.context, [{"role": "user", "text": "a", "at": ""}])
        web_api._clear_the_talk(self.context)

        self.assertEqual(web_api._read_the_talk(self.context), [])

    def test_a_broken_history_does_not_stop_the_talk(self) -> None:
        """履歴が書けなくても、会話は止まらない。"""

        with mock.patch.object(glass_bridge, "try_glass", lambda *a, **k: self._fake_chat("", "", False)):
            with mock.patch.object(Path, "write_text", side_effect=OSError("disk full")):
                answer = web_api._glass_chat({"message": "テスト"}, self.context)

        self.assertEqual(answer["answer"], "はい、こんにちは。")

    def test_a_broken_file_is_not_a_crash(self) -> None:
        """壊れた履歴ファイルは、空として読む。"""

        self.history.parent.mkdir(parents=True, exist_ok=True)
        self.history.write_text("not json\n", encoding="utf-8")

        self.assertEqual(web_api._read_the_talk(self.context), [])


if __name__ == "__main__":
    unittest.main()


class RefusedConfigTests(unittest.TestCase):
    """The bridge can refuse a value."""

    def test_a_refused_value_is_not_a_success(self) -> None:
        """橋に断られた値は、成功にしない。

        Success made the screen draw an empty config and say "saved",
        while nothing was saved at all.
        """

        from unittest import mock

        from standalone import glass_bridge

        with mock.patch.object(
            glass_bridge,
            "write_config",
            lambda changes: {"error": "sleep_minutes is above 240", "status": 400},
        ):
            with self.assertRaises(web_api.ApiError) as caught:
                web_api._glass_save_config({"config": {"glasses": {"sleep_minutes": 9999}}})

        self.assertEqual(caught.exception.status, 400)
        self.assertIn("above 240", str(caught.exception))
