"""The test of the agent asks the bridge, even after it was away.

The bridge of the glasses is asked for a moment of quiet after it did
not answer, so the answers stay quick.  But a button the user presses
has to ask anyway — the user pressed it because they want an answer
now, not because they want to be told about the past.
"""

from __future__ import annotations

from pathlib import Path
import sys
import unittest


SOURCE = Path(__file__).resolve().parents[1] / "source"
sys.path.insert(0, str(SOURCE))

from standalone import glass_bridge


class AgentTestAsksTests(unittest.TestCase):
    """The test of the agent asks the bridge even when it was offline."""

    def setUp(self) -> None:
        # The bridge was away a moment ago, so the answers stay quick.
        glass_bridge._offline_until = glass_bridge._offline_until + 10_000.0
        self.addCleanup(setattr, glass_bridge, "_offline_until", 0.0)

    def test_the_agent_test_asks_anyway(self) -> None:
        asked = {}

        def fake(path, payload=None, method="GET", timeout=2.0, ignore_the_cache=False):
            asked["path"] = path
            asked["method"] = method
            asked["ignore_the_cache"] = ignore_the_cache
            return {"ok": True, "data": {"answer": "はい", "found": True}}

        original = glass_bridge._ask_json
        glass_bridge._ask_json = fake
        self.addCleanup(setattr, glass_bridge, "_ask_json", original)

        answer = glass_bridge.test_agent()

        self.assertEqual(asked["path"], "/agent/test")
        self.assertEqual(asked["method"], "POST")
        self.assertTrue(
            asked["ignore_the_cache"],
            "the test of the agent must ask, even when the bridge was away",
        )
        self.assertEqual(answer.get("answer"), "はい")

    def test_the_answer_of_the_bridge_is_unwrapped(self) -> None:
        def fake(path, payload=None, method="GET", timeout=2.0, ignore_the_cache=False):
            return {"ok": True, "data": {"answer": "ここ", "found": True}}

        original = glass_bridge._ask_json
        glass_bridge._ask_json = fake
        self.addCleanup(setattr, glass_bridge, "_ask_json", original)

        answer = glass_bridge.test_agent()

        self.assertEqual(answer.get("answer"), "ここ")

    def test_no_answer_gives_an_empty_dictionary(self) -> None:
        def fake(path, payload=None, method="GET", timeout=2.0, ignore_the_cache=False):
            return None

        original = glass_bridge._ask_json
        glass_bridge._ask_json = fake
        self.addCleanup(setattr, glass_bridge, "_ask_json", original)

        self.assertEqual(glass_bridge.test_agent(), {})


if __name__ == "__main__":
    unittest.main()
