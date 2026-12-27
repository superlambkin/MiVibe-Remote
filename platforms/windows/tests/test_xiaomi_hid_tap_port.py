from __future__ import annotations

import os
from pathlib import Path
import sys
import unittest


SOURCE = Path(__file__).resolve().parents[1] / "source"
sys.path.insert(0, str(SOURCE))

from bridges.xiaomi import hid_report_tap, hid_tap_runtime


class CanonicalHidTapPortTests(unittest.TestCase):
    """The app and the probe tools must agree on the HID tap port.

    The Gadget keeps the port that was baked into its config at injection
    time, so a mismatching port leaves the bridge waiting forever while the
    Gadget keeps retrying a dead port.
    """

    def test_probe_tool_uses_the_runtime_default_port(self) -> None:
        self.assertEqual(hid_tap_runtime.HID_TAP_PORT, 30684)

    def test_app_uses_the_same_port_as_the_runtime(self) -> None:
        import standalone.xiaomi_main  # noqa: F401  (sets the default env value)

        self.assertEqual(
            os.environ["REMOTE_BRIDGE_XIAOMI_HID_TAP_PORT"],
            str(hid_tap_runtime.HID_TAP_PORT),
        )


class HidTapHostStateTests(unittest.TestCase):
    """The tap must say what it waits for instead of waiting silently."""

    def test_missing_host_message_names_the_rc003_service(self) -> None:
        message = hid_report_tap.describe_host_state(None)
        self.assertIn("RC003", message)

    def test_present_host_message_includes_the_pid(self) -> None:
        message = hid_report_tap.describe_host_state(3504)
        self.assertIn("3504", message)


if __name__ == "__main__":
    unittest.main()
