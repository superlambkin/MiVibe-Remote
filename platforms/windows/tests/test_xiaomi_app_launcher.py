"""The application of a key is started in the whole screen (POC_027A).

A key that starts an application shows it in the whole screen, so the
user can work right away.  The same is done for every application, not
only for the one of the power key.
"""

from __future__ import annotations

from pathlib import Path
import sys
import unittest
from unittest import mock


SOURCE = Path(__file__).resolve().parents[1] / "source"
sys.path.insert(0, str(SOURCE))

from bridges.xiaomi.app_launcher import (
    bring_to_the_front,
    maximize_the_window_when_it_appears,
    program_name,
    show_in_the_whole_screen,
    starts_an_application,
    start_application,
    window_of_the_program,
)


class ProgramNameTests(unittest.TestCase):
    """The name of the program is found from the path."""

    def test_the_name_of_the_file_is_used(self) -> None:
        self.assertEqual(
            program_name([r"C:\Program Files\Obsidian\Obsidian.exe"]),
            "obsidian.exe",
        )

    def test_the_name_is_in_small_letters(self) -> None:
        self.assertEqual(program_name(["SODAMUSIC.EXE"]), "sodamusic.exe")

    def test_a_program_without_a_name_is_empty(self) -> None:
        self.assertEqual(program_name([]), "")


class StartsAnApplicationTests(unittest.TestCase):
    """An application is a program without arguments."""

    def test_a_program_without_arguments_is_an_application(self) -> None:
        self.assertTrue(starts_an_application([r"C:\Obsidian\Obsidian.exe"]))

    def test_a_program_with_arguments_is_a_command(self) -> None:
        self.assertFalse(
            starts_an_application(["powershell.exe", "-Command", "Start"])
        )


class WindowOfTheProgramTests(unittest.TestCase):
    """The window of a program is found among its processes."""

    def test_the_window_of_the_process_with_one_is_used(self) -> None:
        with mock.patch(
            "bridges.raw_input_bridge.pids_of_the_program", return_value=[10, 20]
        ) as processes, mock.patch(
            "bridges.raw_input_bridge.window_of_process",
            side_effect=[0, 55],
        ) as windows:
            found = window_of_the_program("obsidian.exe")

        processes.assert_called_once_with("obsidian.exe")
        self.assertEqual(windows.call_count, 2)
        self.assertEqual(found, 55)

    def test_a_program_without_a_window_has_none(self) -> None:
        with mock.patch(
            "bridges.raw_input_bridge.pids_of_the_program", return_value=[10]
        ), mock.patch("bridges.raw_input_bridge.window_of_process", return_value=0):
            found = window_of_the_program("obsidian.exe")

        self.assertEqual(found, 0)


class ShowInTheWholeScreenTests(unittest.TestCase):
    """The window is made as big as the screen."""

    def test_the_window_is_made_bigger(self) -> None:
        with mock.patch("bridges.raw_input_bridge.maximize_window", return_value=True) as bigger:
            found = show_in_the_whole_screen(1234)

        self.assertTrue(found)
        bigger.assert_called_once_with(1234)


class BringToTheFrontTests(unittest.TestCase):
    """The window is put in front of the others."""

    def test_the_window_is_put_in_front(self) -> None:
        with mock.patch("bridges.raw_input_bridge.bring_to_front", return_value=True) as front:
            found = bring_to_the_front(1234)

        self.assertTrue(found)
        front.assert_called_once_with(1234)


class StartApplicationTests(unittest.TestCase):
    """The application of a key is started, or brought to the front."""

    def test_a_program_that_runs_is_brought_to_the_front(self) -> None:
        started: list[tuple[list[str], str | None]] = []

        with mock.patch(
            "bridges.xiaomi.app_launcher.window_of_the_program", return_value=99
        ), mock.patch(
            "bridges.xiaomi.app_launcher.bring_to_the_front", return_value=True
        ) as front, mock.patch(
            "bridges.xiaomi.app_launcher.show_in_the_whole_screen", return_value=True
        ) as big, mock.patch(
            "bridges.xiaomi.app_launcher._start",
            side_effect=lambda args, cwd, starter: started.append((args, cwd)),
        ):
            start_application([r"C:\Obsidian\Obsidian.exe"])

        front.assert_called_once_with(99)
        big.assert_called_once_with(99)
        self.assertEqual(started, [])

    def test_a_program_that_does_not_run_is_started(self) -> None:
        started: list[tuple[list[str], str | None]] = []

        with mock.patch(
            "bridges.xiaomi.app_launcher.window_of_the_program", return_value=0
        ), mock.patch(
            "bridges.xiaomi.app_launcher._start",
            side_effect=lambda args, cwd, starter: started.append((args, cwd)),
        ):
            start_application([r"C:\Obsidian\Obsidian.exe"], cwd=r"C:\Obsidian")

        self.assertEqual(
            started, [([r"C:\Obsidian\Obsidian.exe"], r"C:\Obsidian")]
        )

    def test_a_command_with_arguments_is_always_started(self) -> None:
        started: list[tuple[list[str], str | None]] = []

        with mock.patch(
            "bridges.xiaomi.app_launcher.window_of_the_program", return_value=99
        ) as window, mock.patch(
            "bridges.xiaomi.app_launcher._start",
            side_effect=lambda args, cwd, starter: started.append((args, cwd)),
        ):
            start_application(["powershell.exe", "-Command", "Start"])

        window.assert_not_called()
        self.assertEqual(len(started), 1)

    def test_an_action_without_arguments_does_nothing(self) -> None:
        self.assertFalse(start_application([]))

    def test_a_program_that_starts_is_made_big_when_its_window_appears(self) -> None:
        # The program that is started shows its window a little later, so
        # the window is looked for and made big when it is there.
        with mock.patch(
            "bridges.xiaomi.app_launcher.window_of_the_program", return_value=0
        ), mock.patch(
            "bridges.xiaomi.app_launcher._start"
        ) as start, mock.patch(
            "bridges.xiaomi.app_launcher.maximize_the_window_when_it_appears"
        ) as maximize:
            start_application([r"C:\Obsidian\Obsidian.exe"])

        start.assert_called_once()
        maximize.assert_called_once_with("obsidian.exe")

    def test_a_program_that_runs_is_not_started_again(self) -> None:
        # The window of the program that runs is made big right away, so
        # there is no need to wait for a window that is already there.
        with mock.patch(
            "bridges.xiaomi.app_launcher.window_of_the_program", return_value=99
        ), mock.patch("bridges.xiaomi.app_launcher._start") as start, mock.patch(
            "bridges.xiaomi.app_launcher.maximize_the_window_when_it_appears"
        ) as maximize:
            start_application([r"C:\Obsidian\Obsidian.exe"])

        start.assert_not_called()
        maximize.assert_not_called()

    def test_the_starter_is_called_with_the_arguments_and_the_folder(self) -> None:
        # The bridge starts the program without a console window, so the
        # starter has to be given both the arguments and the folder.
        calls: list[tuple[list[str], str | None]] = []

        def recording_starter(args, cwd=None):
            calls.append((list(args), cwd))

        with mock.patch(
            "bridges.xiaomi.app_launcher.window_of_the_program", return_value=0
        ), mock.patch(
            "bridges.xiaomi.app_launcher.maximize_the_window_when_it_appears"
        ):
            start_application(
                [r"C:\Obsidian\Obsidian.exe"], cwd=r"C:\Obsidian", starter=recording_starter
            )

        self.assertEqual(
            calls, [([r"C:\Obsidian\Obsidian.exe"], r"C:\Obsidian")]
        )


class MaximizeWhenItAppearsTests(unittest.TestCase):
    """The window of a program that starts is made big as well."""

    def test_the_window_is_made_bigger_when_it_appears(self) -> None:
        with mock.patch(
            "bridges.xiaomi.app_launcher.window_of_the_program",
            side_effect=[0, 0, 77],
        ) as window, mock.patch(
            "bridges.xiaomi.app_launcher.show_in_the_whole_screen", return_value=True
        ) as big, mock.patch("bridges.xiaomi.app_launcher.time.sleep"):
            found = maximize_the_window_when_it_appears("obsidian.exe")

        self.assertTrue(found)
        big.assert_called_once_with(77)
        self.assertEqual(window.call_count, 3)

    def test_a_program_without_a_window_is_given_up_on(self) -> None:
        with mock.patch(
            "bridges.xiaomi.app_launcher.window_of_the_program", return_value=0
        ), mock.patch(
            "bridges.xiaomi.app_launcher.show_in_the_whole_screen"
        ) as big, mock.patch("bridges.xiaomi.app_launcher.time.sleep"), mock.patch(
            "bridges.xiaomi.app_launcher.time.monotonic",
            side_effect=[0.0, 1.0, 2.0, 3.0],
        ):
            found = maximize_the_window_when_it_appears("obsidian.exe", timeout=0.1)

        self.assertFalse(found)
        big.assert_not_called()


if __name__ == "__main__":
    unittest.main()
