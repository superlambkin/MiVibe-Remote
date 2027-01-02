"""The tests must not write into the log of the real application.

The tests call the same functions the application calls, so they write
the same log lines.  When that log is the real one, the log of the
person who uses the program is filled with the words of the tests, and
a real problem cannot be told from a made up one.
"""

from __future__ import annotations

from pathlib import Path
import sys
import unittest


SOURCE = Path(__file__).resolve().parents[1] / "source"
if str(SOURCE) not in sys.path:
    sys.path.insert(0, str(SOURCE))

import standalone.web_main as web_main
from bridges.xiaomi.xiaomi_config import APPDATA


class LogIsolationTests(unittest.TestCase):
    """The log of the tests goes to a temporary folder."""

    def test_the_log_of_the_tests_is_not_the_log_of_the_user(self) -> None:
        real = Path(APPDATA) / "logs"
        self.assertNotEqual(Path(web_main.LOG_DIR), real)

    def test_the_log_of_the_tests_is_in_the_temporary_folder(self) -> None:
        import tempfile

        self.assertTrue(
            str(Path(web_main.LOG_DIR)).startswith(tempfile.gettempdir()),
            f"the log of the tests goes to {web_main.LOG_DIR}",
        )
