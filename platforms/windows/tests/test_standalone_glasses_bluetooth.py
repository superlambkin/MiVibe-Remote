"""The screen must know the glasses are there.

The battery and the connection are two different things.  The glasses
can answer over Bluetooth and still have no battery to tell, and the
screen must not say "not connected" because of that.
"""

from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest


SOURCE = Path(__file__).resolve().parents[1] / "source"
sys.path.insert(0, str(SOURCE))

from standalone import glass_bridge


class _GlassesBluetoothTest(unittest.TestCase):
    """The state of the Bluetooth of the glasses comes to the screen."""

    def setUp(self) -> None:
        self._folder = tempfile.TemporaryDirectory()
        self.root = Path(self._folder.name)
        self._old_ask = glass_bridge._ask_json
        self._old_offline = glass_bridge._offline_until
        self._old_may_start = glass_bridge._may_start_the_bridge
        glass_bridge._ask_json = lambda *args, **kwargs: None
        glass_bridge._offline_until = 0.0
        # テストでブリッジを起動しない。
        glass_bridge._may_start_the_bridge = lambda: False

    def tearDown(self) -> None:
        glass_bridge._ask_json = self._old_ask
        glass_bridge._offline_until = self._old_offline
        glass_bridge._may_start_the_bridge = self._old_may_start
        self._folder.cleanup()

    def test_the_glasses_are_told_to_be_there(self) -> None:
        """The bridge says the glasses answer, so the screen is told."""

        glass_bridge._ask_json = lambda *args, **kwargs: {
            "data": {"battery": 64, "error": "", "bluetooth": True}
        }

        answer = glass_bridge.battery()

        self.assertIs(answer["bluetooth"], True)

    def test_the_glasses_are_told_to_be_gone(self) -> None:
        """The bridge says the glasses do not answer."""

        glass_bridge._ask_json = lambda *args, **kwargs: {
            "data": {"battery": None, "error": "they are away", "bluetooth": False}
        }

        answer = glass_bridge.battery()

        self.assertIs(answer["bluetooth"], False)

    def test_a_glass_that_does_not_answer_is_not_connected(self) -> None:
        """When the bridge does not answer, the glasses are not there."""

        answer = glass_bridge.battery()

        self.assertIs(answer["bluetooth"], False)


if __name__ == "__main__":
    unittest.main()
