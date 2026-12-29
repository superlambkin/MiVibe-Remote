"""Only one copy of the application may run (POC_027A).

The control port is the gate.  It has to be claimed before the workers
start, otherwise a second copy leaves orphaned workers behind that keep the
bridge of the next start away.
"""

from __future__ import annotations

from pathlib import Path
import socket
import sys
import tempfile
import unittest
from unittest import mock


SOURCE = Path(__file__).resolve().parents[1] / "source"
sys.path.insert(0, str(SOURCE))

import standalone.web_main as web_main


class _StopHere(Exception):
    """Raised by the patched window so the start stops at a known point."""


class ControlPortTests(unittest.TestCase):
    """The control port is the gate of a single instance."""

    def test_a_taken_port_is_reported(self) -> None:
        holder = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        holder.bind(("127.0.0.1", 0))
        port = int(holder.getsockname()[1])
        try:
            listener = web_main.ControlListener(mock.Mock())
            with mock.patch.object(web_main, "CONTROL_PORT", port):
                with self.assertRaises(web_main.ControlPortInUse):
                    listener.start()
        finally:
            holder.close()

    def test_a_free_port_is_claimed(self) -> None:
        probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        probe.bind(("127.0.0.1", 0))
        port = int(probe.getsockname()[1])
        probe.close()

        listener = web_main.ControlListener(mock.Mock())
        with mock.patch.object(web_main, "CONTROL_PORT", port):
            listener.start()
            try:
                self.assertIsNotNone(listener.socket)
            finally:
                listener.stop()


class StartupOrderTests(unittest.TestCase):
    """The port is claimed before the workers start, and they always stop."""

    def _run(self, order: list[str]) -> web_main.WebApp:
        app = web_main.WebApp()
        app.control.start = lambda: order.append("control")
        app.control.stop = lambda: order.append("control-stop")
        app.workers.start = lambda: order.append("workers")
        app.workers.stop = lambda: order.append("workers-stop")
        app._apply_startup_profile = lambda: ""
        app._migrate_configuration = lambda: order.append("migrate")
        app._publish_url = lambda url: None

        server = mock.Mock()
        server.return_value.start.return_value.url = "http://127.0.0.1:47321/"
        with mock.patch.object(web_main, "UiServer", server), mock.patch.object(
            web_main, "find_free_port", return_value=47321
        ), mock.patch.object(
            web_main.webview, "create_window", side_effect=_StopHere
        ):
            with self.assertRaises(_StopHere):
                app.run()
        return app

    def test_the_port_is_claimed_before_the_workers_start(self) -> None:
        order: list[str] = []

        self._run(order)

        self.assertEqual(order[:3], ["migrate", "control", "workers"])

    def test_the_workers_stop_when_the_window_ends(self) -> None:
        order: list[str] = []

        self._run(order)

        self.assertIn("workers-stop", order)
        self.assertLess(order.index("workers"), order.index("workers-stop"))

    def test_the_configuration_is_migrated_before_the_port_is_claimed(self) -> None:
        order: list[str] = []

        self._run(order)

        self.assertLess(order.index("migrate"), order.index("control"))


class MainTests(unittest.TestCase):
    """A second copy takes the place of the one that is running."""

    def setUp(self) -> None:
        # The tests must not write into the log of the real application.
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        patcher = mock.patch.object(web_main, "LOG_DIR", Path(temporary.name))
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_a_running_copy_is_asked_to_end(self) -> None:
        # The copy that is running ends, and the new one takes its place.
        runs: list[str] = []
        asked: list[bool] = []

        def run(self):
            runs.append("run")
            if len(runs) == 1:
                raise web_main.ControlPortInUse("busy")

        with mock.patch.object(web_main.WebApp, "run", run), mock.patch.object(
            web_main, "_ask_the_running_one_to_end", return_value=True
        ), mock.patch.object(web_main, "_show_message") as message:
            code = web_main.main()

        self.assertEqual(code, 0)
        self.assertEqual(len(runs), 2)
        message.assert_not_called()
        asked.append(True)

    def test_a_running_copy_that_does_not_end_is_reported(self) -> None:
        with mock.patch.object(
            web_main.WebApp, "run", side_effect=web_main.ControlPortInUse("busy")
        ), mock.patch.object(
            web_main, "_ask_the_running_one_to_end", return_value=False
        ), mock.patch.object(web_main, "_show_message") as message:
            code = web_main.main()

        self.assertEqual(code, 0)
        message.assert_called_once()

    def test_a_failure_is_reported_once(self) -> None:
        with mock.patch.object(
            web_main.WebApp, "run", side_effect=OSError("boom")
        ), mock.patch.object(web_main, "_show_message") as message:
            code = web_main.main()

        self.assertEqual(code, 1)
        message.assert_called_once()


class RoleDispatchTests(unittest.TestCase):
    """A packaged worker is the same executable with a role.

    Without the dispatch the worker starts a second copy of the whole
    application, which is what made the packaged build unusable.
    """

    def test_a_worker_role_runs_the_worker(self) -> None:
        with mock.patch.object(
            sys, "argv", ["MiVibeRemote.exe", "--role", "xiaomi-worker", "--config", "x"]
        ), mock.patch(
            "remote_bridge_hub.run_internal_role_safely", return_value=0
        ) as runner:
            code = web_main.main()

        self.assertEqual(code, 0)
        runner.assert_called_once_with("xiaomi-worker", ["--config", "x"])

    def test_a_missing_role_is_reported(self) -> None:
        with mock.patch.object(sys, "argv", ["MiVibeRemote.exe", "--role"]):
            code = web_main.main()

        self.assertEqual(code, 2)

    def test_the_window_starts_without_a_role(self) -> None:
        with mock.patch.object(sys, "argv", ["MiVibeRemote.exe"]), mock.patch.object(
            web_main.WebApp, "run"
        ), mock.patch.object(web_main, "_show_message"):
            code = web_main.main()

        self.assertEqual(code, 0)


class TrayTitleTests(unittest.TestCase):
    """The tip of the icon shows the profile that is in use."""

    def test_the_tip_shows_the_profile_of_the_factory(self) -> None:
        app = web_main.WebApp()

        with mock.patch.object(
            web_main, "load_config", return_value={"active_preset": "obsidian"}
        ):
            # The tip shows the profile and the devices with their
            # batteries.
            title = app._tray_title()

        self.assertTrue(title.startswith("MyMiVibeRemote - Obsidian"))

    def test_the_tip_shows_the_name_of_a_profile_of_the_user(self) -> None:
        app = web_main.WebApp()
        keys = {"custom_presets": {"custom_1": {"name": "Music"}}}

        with mock.patch.object(
            web_main, "load_config", return_value={"active_preset": "custom_1"}
        ), mock.patch.object(web_main, "load_keys_config", return_value=keys):
            self.assertTrue(app._tray_title().startswith("MyMiVibeRemote - Music"))

    def test_the_tip_stays_simple_without_a_profile(self) -> None:
        app = web_main.WebApp()

        with mock.patch.object(web_main, "load_config", return_value={}):
            self.assertTrue(app._tray_title().startswith("MyMiVibeRemote"))


if __name__ == "__main__":
    unittest.main()
