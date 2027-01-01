"""Tests for MiVibeRemote glass Live status, wakeup, usage, and unified chat append."""

from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

SOURCE = Path(__file__).resolve().parents[1] / "source"
if str(SOURCE) not in sys.path:
    sys.path.insert(0, str(SOURCE))

from standalone import glass_bridge, web_api


class _FakeContext:
    def __init__(self, tmp: Path) -> None:
        self.config_path = tmp / "xiaomi.json"


class TestGlassLiveBridgeAndHistory(unittest.TestCase):
    def test_live_fallbacks_when_bridge_offline(self) -> None:
        with patch.object(glass_bridge, "_ask_json", return_value=None):
            st = glass_bridge.live_status()
            self.assertFalse(st["ok"])
            self.assertEqual(st["status"], "offline")
            self.assertTrue(st["ws_url"].startswith("ws://127.0.0.1:"))

            us = glass_bridge.live_usage()
            self.assertFalse(us["ok"])
            self.assertEqual(us["daily_budget_usd"], 0.50)

            wk = glass_bridge.wakeup_toggle(True)
            self.assertFalse(wk["ok"])

            tr = glass_bridge.live_test()
            self.assertFalse(tr["ok"])
            self.assertEqual(tr["code"], "offline")

    def test_unified_chat_append_preserves_legacy_entries(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            ctx = _FakeContext(Path(td))
            legacy = {"role": "user", "text": "旧メッセージ", "image": "", "at": "2027-01-01 10:00:00"}
            web_api._remember_the_talk(ctx, [legacy])

            res = web_api._glass_chat_append(
                {
                    "role": "assistant",
                    "text": "USB-C ケーブルです",
                    "image": "ble_20270101_191540.jpg",
                    "mode": "vision",
                    "trigger": "wakeword",
                    "model": "gemini-live-1",
                    "cost_usd": 0.00026,
                },
                ctx,
            )
            self.assertTrue(res["saved"])
            msgs = web_api._read_the_talk(ctx)
            self.assertEqual(len(msgs), 2)
            self.assertEqual(msgs[0]["text"], "旧メッセージ")
            self.assertNotIn("mode", msgs[0])
            self.assertEqual(msgs[1]["mode"], "vision")
            self.assertEqual(msgs[1]["trigger"], "wakeword")
            self.assertEqual(msgs[1]["cost_usd"], 0.00026)

            # Corrupt line tolerance check
            history = ctx.config_path.parent / "glass_chat_history.jsonl"
            with history.open("a", encoding="utf-8") as fh:
                fh.write("{corrupt json\n")
            self.assertEqual(len(web_api._read_the_talk(ctx)), 2)

    def test_schema_copy_contains_live_section_and_secret_key(self) -> None:
        from standalone import glass_schema

        data = glass_schema.local_schema()
        self.assertIn("live", data["groups"])
        self.assertIn("live", data["fields"])
        api_key_field = next(f for f in data["fields"]["live"] if f["key"] == "api_key")
        self.assertTrue(api_key_field["secret"])


if __name__ == "__main__":
    unittest.main()
