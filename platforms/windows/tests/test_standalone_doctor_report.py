"""The report of the checks comes at once (POC_027A).

One of the checks waits for the voice server, and a server that is not
there takes a while to say so.  The report is kept, and a new one is
made in the background, so the screen of the checks opens at once and
the answer of the API is fast.
"""

from __future__ import annotations

from pathlib import Path
import sys
import threading
import time
import unittest
from unittest import mock


SOURCE = Path(__file__).resolve().parents[1] / "source"
sys.path.insert(0, str(SOURCE))

from standalone import web_api


class DoctorReportTests(unittest.TestCase):
    """The report of the checks is kept, so the answer is fast."""

    def test_the_report_is_made_once_and_kept(self) -> None:
        calls = {"count": 0}

        def slow_checks():
            calls["count"] += 1
            time.sleep(0.3)
            return []

        with mock.patch.object(web_api, "run_doctor_checks", slow_checks):
            report = web_api.DoctorReport()
            # The first answer waits for the report, because there is
            # none yet.
            first = report.payload()
            self.assertEqual(calls["count"], 1)
            # The next answers come at once, with the report that is
            # already there.
            started = time.perf_counter()
            second = report.payload()
            self.assertLess(time.perf_counter() - started, 0.2)
            self.assertEqual(first, second)
            # The report that is kept is used, so the checks are not made
            # again for every answer.
            report.wait_for_the_background(2.0)
            self.assertEqual(calls["count"], 1)

    def test_the_answer_of_the_report_comes_at_once(self) -> None:
        # The check of the voice server takes a while, so the answer of
        # the report is measured.
        def slow_checks():
            time.sleep(1.5)
            return []

        with mock.patch.object(web_api, "run_doctor_checks", slow_checks):
            report = web_api.DoctorReport()
            report.payload()  # the first answer waits
            started = time.perf_counter()
            report.payload()
            elapsed = time.perf_counter() - started

        self.assertLess(elapsed, 0.2, "the answer of the report was slow")

    def test_the_report_is_made_again_after_a_while(self) -> None:
        calls = {"count": 0}

        def counting_checks():
            calls["count"] += 1
            return []

        with mock.patch.object(web_api, "run_doctor_checks", counting_checks):
            report = web_api.DoctorReport(fresh_after=0.0)
            report.payload()
            report.wait_for_the_background(2.0)
            report.payload()
            report.wait_for_the_background(2.0)

        self.assertGreaterEqual(calls["count"], 2)

    def test_a_check_that_raises_does_not_break_the_report(self) -> None:
        def broken_checks():
            raise RuntimeError("the checks are broken")

        with mock.patch.object(web_api, "run_doctor_checks", broken_checks):
            report = web_api.DoctorReport()
            payload = report.payload()

        self.assertIn("items", payload)


if __name__ == "__main__":
    unittest.main()
