"""The processes of a program are found quickly (POC_027A).

The action that starts an application looks for the program that runs,
so the answer has to come fast.  The list of the processes of Windows
is read with one call, the way the Rust tap does it, so a key press is
answered without waiting.
"""

from __future__ import annotations

from pathlib import Path
import sys
import time
import unittest
from unittest import mock


SOURCE = Path(__file__).resolve().parents[1] / "source"
sys.path.insert(0, str(SOURCE))

from bridges import raw_input_bridge


class PidsOfTheProgramTests(unittest.TestCase):
    """The processes of a program are found."""

    def test_a_program_that_runs_is_found(self) -> None:
        # The explorer of Windows is always running.
        found = raw_input_bridge.pids_of_the_program("explorer.exe")

        self.assertTrue(found, "explorer.exe was not found")

    def test_a_program_that_does_not_run_is_not_found(self) -> None:
        found = raw_input_bridge.pids_of_the_program(
            "there-is-no-such-program-12345.exe"
        )

        self.assertEqual(found, [])

    def test_the_name_without_a_path_is_understood(self) -> None:
        found = raw_input_bridge.pids_of_the_program("EXPLORER.EXE")

        self.assertTrue(found, "explorer.exe was not found")

    def test_an_empty_name_finds_nothing(self) -> None:
        self.assertEqual(raw_input_bridge.pids_of_the_program(""), [])

    def test_the_answer_comes_fast(self) -> None:
        # The action of a key waits for this answer, so it has to come
        # in a few milliseconds and not in a second.
        started = time.perf_counter()
        for _ in range(5):
            raw_input_bridge.pids_of_the_program("explorer.exe")
        elapsed = (time.perf_counter() - started) * 1000

        self.assertLess(elapsed, 500, "the processes were read too slowly")

    def test_the_processes_are_read_with_one_call(self) -> None:
        # The list of Windows is read once, so the cost does not grow
        # with the number of the processes.
        original = raw_input_bridge._snapshot_of_the_processes
        calls = {"count": 0}

        def counting_snapshot():
            calls["count"] += 1
            return original()

        with mock.patch.object(
            raw_input_bridge, "_snapshot_of_the_processes", counting_snapshot
        ):
            for _ in range(5):
                raw_input_bridge.pids_of_the_program("explorer.exe")

        self.assertEqual(calls["count"], 5)


class WindowOfProcessTests(unittest.TestCase):
    """The window of a process is found."""

    def test_a_process_without_a_window_has_none(self) -> None:
        # A process that is over has no window.
        self.assertEqual(raw_input_bridge.window_of_process(999999), 0)


if __name__ == "__main__":
    unittest.main()
