"""The bridge of the glasses is started when it is not there (POC_027A).

The battery of the glasses and the pictures come from the bridge of the
glasses, so it has to run.  It is started when it does not answer, so
the user does not have to start it by hand.
"""

from __future__ import annotations

from pathlib import Path
import sys
import unittest
from unittest import mock


SOURCE = Path(__file__).resolve().parents[1] / "source"
sys.path.insert(0, str(SOURCE))

from standalone import glass_bridge


class BridgeStartTests(unittest.TestCase):
    """The bridge of the glasses is started when it does not answer."""

    def test_the_bridge_is_not_started_when_it_answers(self) -> None:
        with mock.patch.object(
            glass_bridge, "_ask_json", return_value={"battery": 80}
        ), mock.patch.object(glass_bridge, "_start_the_bridge") as start:
            answer = glass_bridge.battery()

        self.assertEqual(answer.get("battery"), 80)
        start.assert_not_called()

    def test_the_bridge_is_started_when_it_does_not_answer(self) -> None:
        answers = [None, {"battery": 55}]

        with mock.patch.object(
            glass_bridge, "_ask_json", side_effect=answers
        ), mock.patch.object(glass_bridge, "_start_the_bridge") as start:
            answer = glass_bridge.battery()

        start.assert_called_once()
        self.assertEqual(answer.get("battery"), 55)

    def test_the_bridge_is_not_started_again_at_once(self) -> None:
        # The bridge is started once in a while, so the program does not
        # wait for it in every answer.  The program of the bridge is
        # started only the first time.
        started: list[Path] = []

        def fake_start() -> None:
            started.append(glass_bridge.bridge_program())

        with mock.patch.object(
            glass_bridge, "_ask_json", return_value=None
        ), mock.patch.object(glass_bridge, "_start_the_bridge", fake_start), mock.patch.object(
            glass_bridge, "_started_at", -3600.0
        ):
            glass_bridge.battery()
            glass_bridge.battery()

        # The bridge is started once, and the second answer waits.
        self.assertEqual(len(started), 1)

    def test_the_program_of_the_bridge_is_found(self) -> None:
        # The bridge of the glasses is a program of the other project, so
        # it is looked for there.
        found = glass_bridge.bridge_program()

        self.assertTrue(str(found).endswith("bridge_server.py"), found)

    def test_the_program_of_the_bridge_is_the_one_of_that_project(self) -> None:
        # The bridge needs the libraries of the project of the glasses, so
        # its own program is used.
        found = glass_bridge.bridge_python()

        self.assertEqual(found.parent.parent.parent, glass_bridge.bridge_program().parent)


if __name__ == "__main__":
    unittest.main()
