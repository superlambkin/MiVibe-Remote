"""The application starts without a console window (POC_027A).

A console window that stays open next to the window of the application
is noise.  The launcher uses the windowless interpreter and detaches the
application, so the console of the script closes right away.
"""

from __future__ import annotations

from pathlib import Path
import sys
import unittest
from unittest import mock


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "source"
sys.path.insert(0, str(SOURCE))

import standalone.web_main as web_main


class LauncherTests(unittest.TestCase):
    """The script starts the application without a console."""

    def _bat(self) -> str:
        return (ROOT / "mivibe.bat").read_text(encoding="utf-8")

    def test_the_launcher_knows_the_windowless_interpreter(self) -> None:
        self.assertIn('set "PYW=%~dp0.venv\\Scripts\\pythonw.exe"', self._bat())

    def test_the_application_starts_with_the_windowless_interpreter(self) -> None:
        text = self._bat()

        self.assertIn('start "" "%PYW%" -m standalone.web_main', text)
        self.assertNotIn('"%PY%" -m standalone.web_main', text)

    def test_the_launcher_detaches_the_application(self) -> None:
        # Without start the script waits and its console stays open.
        for line in self._bat().splitlines():
            if "standalone.web_main" in line:
                self.assertTrue(line.strip().startswith("start "), line)

    def test_the_diagnosis_commands_keep_the_console(self) -> None:
        text = self._bat()

        self.assertIn('"%PY%" "%~dp0mivibe_preflight.py"', text)
        self.assertIn('"%PY%" -m standalone.mivibe_doctor', text)


class ConsoleLogTests(unittest.TestCase):
    """The output of the application is kept in a log file."""

    def test_the_output_goes_to_the_log_file_without_a_console(self) -> None:
        with mock.patch.object(web_main.sys, "executable", r"C:\app\pythonw.exe"), \
             mock.patch.object(web_main.sys, "stdout", None), \
             mock.patch.object(web_main.sys, "stderr", None), \
             mock.patch.object(web_main, "LOG_DIR") as log_dir:
            log_dir.mkdir(parents=True, exist_ok=True)
            web_main._attach_console_log()

            self.assertIsNotNone(web_main.sys.stdout)
            self.assertIsNotNone(web_main.sys.stderr)

    def test_a_console_run_keeps_its_output(self) -> None:
        class _Stream:
            pass

        stream = _Stream()
        with mock.patch.object(web_main.sys, "executable", r"C:\app\python.exe"), \
             mock.patch.object(web_main.sys, "stdout", stream), \
             mock.patch.object(web_main.sys, "stderr", stream):
            web_main._attach_console_log()

            self.assertIs(web_main.sys.stdout, stream)


if __name__ == "__main__":
    unittest.main()
