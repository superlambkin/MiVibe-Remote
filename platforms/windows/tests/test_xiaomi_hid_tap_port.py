from __future__ import annotations

import os
from pathlib import Path
import socket
import sys
import tempfile
import threading
import unittest
from unittest import mock


SOURCE = Path(__file__).resolve().parents[1] / "source"
sys.path.insert(0, str(SOURCE))

from bridges.xiaomi import hid_report_tap, hid_tap_runtime


class StaleTapTests(unittest.TestCase):
    """A tap of an earlier run must not keep the port."""

    def test_the_process_that_holds_the_port_is_found(self) -> None:
        class FakeAddress:
            port = 30684

        class FakeConnection:
            laddr = FakeAddress()
            pid = 4242

        with mock.patch.object(
            hid_tap_runtime.psutil_module(),
            "net_connections",
            return_value=[FakeConnection()],
        ) as connections:
            self.assertEqual(hid_tap_runtime.holder_of_the_port(), 4242)
        self.assertTrue(connections.called)

    def test_no_process_is_found_when_the_port_is_free(self) -> None:
        with mock.patch.object(
            hid_tap_runtime.psutil_module(),
            "net_connections",
            return_value=[],
        ):
            self.assertIsNone(hid_tap_runtime.holder_of_the_port())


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


class InjectionMarkerTests(unittest.TestCase):
    """The bridge remembers the host that carries the Gadget.

    The Gadget stays in the host process, so a bridge that is restarted
    finds it waiting.  The elevation is then not needed again.
    """

    def setUp(self) -> None:
        self._temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self._temporary.cleanup)
        patcher = mock.patch.dict(
            os.environ, {"APPDATA": self._temporary.name}, clear=False
        )
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_a_missing_marker_knows_nothing(self) -> None:
        self.assertIsNone(hid_tap_runtime.read_injection_marker())

    def test_the_marker_remembers_the_host(self) -> None:
        hid_tap_runtime.write_injection_marker(4321)

        self.assertEqual(hid_tap_runtime.read_injection_marker(), 4321)

    def test_a_broken_marker_knows_nothing(self) -> None:
        marker = hid_tap_runtime.injection_marker_path()
        marker.parent.mkdir(parents=True, exist_ok=True)
        marker.write_text("{not json", encoding="utf-8")

        self.assertIsNone(hid_tap_runtime.read_injection_marker())


class ReuseWaitTests(unittest.TestCase):
    """The tap waits a short time for a Gadget that is already there."""

    def _tap(self) -> hid_report_tap.XiaomiHidReportTap:
        return hid_report_tap.XiaomiHidReportTap(report_handler=lambda usage, data: None)

    def test_a_client_that_arrives_is_taken(self) -> None:
        tap = self._tap()
        server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        server.bind(("127.0.0.1", 0))
        server.listen(1)
        port = server.getsockname()[1]
        client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            threading.Timer(0.2, lambda: client.connect(("127.0.0.1", port))).start()

            accepted = tap._accept_within(server, 3.0)

            self.assertIsNotNone(accepted)
            accepted.close()
        finally:
            client.close()
            server.close()

    def test_nothing_arriving_gives_up(self) -> None:
        tap = self._tap()
        server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        server.bind(("127.0.0.1", 0))
        server.listen(1)
        try:
            accepted = tap._accept_within(server, 0.3)

            self.assertIsNone(accepted)
        finally:
            server.close()


if __name__ == "__main__":
    unittest.main()
