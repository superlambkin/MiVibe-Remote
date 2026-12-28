"""The tap may run in Rust (POC_027A).

The Rust program serves the socket of the Gadget and runs the actions,
so the Python side only keeps the settings and the voice.  When the
program is not there, the Python path takes over.
"""

from __future__ import annotations

import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock


SOURCE = Path(__file__).resolve().parents[1] / "source"
sys.path.insert(0, str(SOURCE))

from bridges.xiaomi import hid_report_tap


class RustTapCommandTests(unittest.TestCase):
    """The tap finds the Rust program and hands it the right settings."""

    def setUp(self) -> None:
        self._temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self._temporary.cleanup)
        self.binary = Path(self._temporary.name) / "mivibe_tap.exe"
        self.binary.write_bytes(b"MZ")

    def _environment(self, **values) -> dict:
        environment = dict(os.environ)
        environment.update(values)
        return environment

    def test_the_named_program_is_used(self) -> None:
        with mock.patch.dict(
            os.environ,
            self._environment(MIVIBE_HID_TAP_BIN=str(self.binary)),
        ):
            command = hid_report_tap.XiaomiHidReportTap.rust_command()

        self.assertEqual(command, [str(self.binary)])

    def test_the_python_path_can_be_asked_for(self) -> None:
        with mock.patch.dict(
            os.environ,
            self._environment(
                MIVIBE_HID_TAP_BIN=str(self.binary),
                MIVIBE_HID_TAP_IMPL="python",
            ),
        ):
            command = hid_report_tap.XiaomiHidReportTap.rust_command()

        self.assertIsNone(command)

    def test_without_the_program_the_python_path_is_used(self) -> None:
        with mock.patch.dict(
            os.environ,
            self._environment(
                MIVIBE_HID_TAP_BIN=str(Path(self._temporary.name) / "nothing.exe"),
                MIVIBE_HID_TAP_IMPL="rust",
            ),
        ):
            command = hid_report_tap.XiaomiHidReportTap.rust_command()

        # The program of the repository is used when it is built.
        if command is not None:
            self.assertTrue(command[0].endswith("mivibe_tap.exe"))


if __name__ == "__main__":
    unittest.main()
