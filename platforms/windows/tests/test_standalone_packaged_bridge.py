"""The bridge of the glasses comes with the program.

The battery of the glasses and the pictures come from the bridge of the
glasses.  In the packaged program there is no other project on the
machine, so the bridge is inside the program itself and it is started
as one of the roles of the program.
"""

from __future__ import annotations

from pathlib import Path
import sys
import unittest
from unittest import mock


SOURCE = Path(__file__).resolve().parents[1] / "source"
sys.path.insert(0, str(SOURCE))

from standalone import glass_bridge


class PackagedBridgeTests(unittest.TestCase):
    """The bridge of the glasses is inside the packaged program."""

    def test_the_bridge_is_a_role_of_the_program_itself(self) -> None:
        # In the packaged program there is no other project, so the same
        # program is used with a role.
        with mock.patch.object(
            glass_bridge, "_is_packaged", return_value=True
        ), mock.patch.object(
            glass_bridge.sys, "executable", "C:\\Program Files\\MiVibe Remote\\MiVibeRemote.exe"
        ):
            command = glass_bridge.bridge_command()

        self.assertEqual(
            command,
            [
                "C:\\Program Files\\MiVibe Remote\\MiVibeRemote.exe",
                "--role",
                "aiglasses-bridge",
                "--port",
                str(glass_bridge.GLASS_API_PORT),
            ],
        )

    def test_the_bridge_of_the_project_is_used_when_it_is_there(self) -> None:
        # On the machine of the maker the project of the glasses is
        # there, so it is used with its own program.
        with mock.patch.object(
            glass_bridge, "_is_packaged", return_value=False
        ):
            command = glass_bridge.bridge_command()

        self.assertTrue(command[0].endswith("python.exe"), command)
        self.assertTrue(command[1].endswith("bridge_server.py"), command)

    def test_the_bridge_is_started_with_its_command(self) -> None:
        started: list[list[str]] = []

        def fake_popen(command, **kwargs):
            started.append(list(command))
            return mock.Mock()

        with mock.patch.object(
            glass_bridge, "_is_packaged", return_value=True
        ), mock.patch.object(
            glass_bridge.subprocess, "Popen", fake_popen
        ), mock.patch.object(
            glass_bridge, "_wait_for_the_bridge"
        ):
            glass_bridge._start_the_bridge()

        self.assertEqual(len(started), 1)
        self.assertIn("--role", started[0])


if __name__ == "__main__":
    unittest.main()
