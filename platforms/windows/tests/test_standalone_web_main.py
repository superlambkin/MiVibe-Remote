from __future__ import annotations

import json
import os
from pathlib import Path
from types import SimpleNamespace
import sys
import tempfile
import unittest
from unittest import mock


SOURCE = Path(__file__).resolve().parents[1] / "source"
sys.path.insert(0, str(SOURCE))

import standalone.web_main as web_main


class ClosingTests(unittest.TestCase):
    """The X button asks whether the window goes to the tray or the app ends."""

    def test_the_close_asks_whether_to_minimize_or_to_quit(self) -> None:
        source = Path(web_main.__file__).read_text(encoding="utf-8")
        self.assertIn("events.closing", source)
        self.assertIn("_ask_minimize_or_quit", source)
        self.assertIn("minimize_to_tray", source)

    def test_the_window_can_be_hidden(self) -> None:
        app = web_main.WebApp()
        app.window = mock.Mock()
        app.minimize_to_tray()
        app.window.hide.assert_called_once()

    def test_the_close_keeps_the_app_when_the_tray_is_chosen(self) -> None:
        app = web_main.WebApp()
        app.window = mock.Mock()
        with mock.patch.object(
            web_main, "_ask_minimize_or_quit", return_value=True
        ), mock.patch.object(app, "shutdown") as shutdown:
            answer = app.on_closing()
        self.assertFalse(answer)
        shutdown.assert_not_called()

    def test_the_close_ends_the_app_when_the_end_is_chosen(self) -> None:
        app = web_main.WebApp()
        app.window = mock.Mock()
        with mock.patch.object(
            web_main, "_ask_minimize_or_quit", return_value=False
        ), mock.patch.object(app, "shutdown") as shutdown:
            answer = app.on_closing()
        self.assertTrue(answer)
        shutdown.assert_called_once()


class StartupProfileTests(unittest.TestCase):
    """The profile of the start is the one the user picked, or the last one."""

    def _profile_of(self, config: dict) -> str:
        app = web_main.WebApp()
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "xiaomi.json"
            path.write_text(json.dumps(config), encoding="utf-8")
            environ = dict(os.environ)
            environ.pop("MIVIBE_STARTUP_PROFILE", None)
            with mock.patch.object(web_main, "CONFIG_PATH", path), mock.patch.dict(
                os.environ, environ, clear=True
            ):
                return app._startup_profile()

    def test_the_last_profile_is_used_when_the_user_picked_none(self) -> None:
        self.assertEqual(
            self._profile_of({"active_preset": "obsidian"}), "obsidian"
        )

    def test_the_chosen_profile_is_used(self) -> None:
        self.assertEqual(
            self._profile_of(
                {"active_preset": "obsidian", "startup_profile": "codex"}
            ),
            "codex",
        )


class RestartTests(unittest.TestCase):
    """A second copy ends the first one and takes its place."""

    def test_the_running_copy_ends_when_it_is_asked(self) -> None:
        app = web_main.WebApp()
        listener = web_main.ControlListener(app)
        with mock.patch.object(app, "shutdown") as shutdown:
            listener._handle("QUIT")
        shutdown.assert_called_once()

    def test_the_running_one_is_asked_to_end(self) -> None:
        sent: list[tuple] = []

        class FakeSocket:
            def sendto(self, payload, address):
                sent.append((payload, address))

            def close(self):
                return None

        with mock.patch.object(web_main.socket, "socket", lambda *a, **k: FakeSocket()):
            with mock.patch.object(
                web_main, "_control_port_is_taken", return_value=False
            ):
                ended = web_main._ask_the_running_one_to_end()

        self.assertTrue(ended)
        self.assertEqual(sent[0][0], b"QUIT")
        self.assertEqual(sent[0][1], ("127.0.0.1", web_main.CONTROL_PORT))

    def test_the_running_one_that_does_not_end_is_reported(self) -> None:
        class FakeSocket:
            def sendto(self, payload, address):
                return None

            def close(self):
                return None

        with mock.patch.object(web_main.socket, "socket", lambda *a, **k: FakeSocket()):
            with mock.patch.object(
                web_main, "_control_port_is_taken", return_value=True
            ):
                ended = web_main._ask_the_running_one_to_end(timeout=0.5)

        self.assertFalse(ended)


class TrayTitleTests(unittest.TestCase):
    """The tip of the icon of the tray shows the devices and their batteries."""

    def _title(self, remote: int | None, glasses: int | None) -> str:
        app = web_main.WebApp()
        app.control.battery = remote
        app.glasses_battery = glasses
        with mock.patch.object(
            web_main, "load_config", return_value={"active_preset": "codex"}
        ):
            return app._tray_title()

    def test_the_batteries_are_in_the_tip(self) -> None:
        title = self._title(85, 40)
        self.assertIn("85%", title)
        self.assertIn("40%", title)

    def test_the_devices_have_a_line_of_their_own(self) -> None:
        title = self._title(85, 40)
        lines = title.split("\n")
        self.assertEqual(len(lines), 3)
        self.assertIn("RC", lines[1])
        self.assertIn("GL", lines[2])

    def test_a_device_that_is_not_connected_says_so(self) -> None:
        title = self._title(None, None)
        self.assertIn("not connected", title)

    def test_the_profile_is_still_in_the_tip(self) -> None:
        self.assertIn("MyMiVibeRemote", self._title(85, 40))


class ForegroundWatcherTests(unittest.TestCase):
    """The profile of the app in front only changes when the app changes."""

    def test_the_profile_is_switched_when_the_app_in_front_changes(self) -> None:
        app = web_main.WebApp()
        watcher = web_main.ForegroundWatcher(app)
        foreground = SimpleNamespace(process="Obsidian.exe")
        config = {
            "preset_follow_foreground": True,
            "preset_process_map": {"Obsidian.exe": "obsidian"},
            "active_preset": "codex",
        }
        with mock.patch.object(web_main, "detect_foreground", return_value=foreground):
            with mock.patch.object(web_main, "load_config", return_value=config):
                with mock.patch.object(
                    app, "apply_profile", return_value="obsidian"
                ) as apply:
                    watcher.check()
        apply.assert_called_once_with("obsidian")

    def test_the_profile_of_the_user_is_kept_when_the_app_does_not_change(self) -> None:
        # The user chose a profile by hand.  The app in front did not
        # change, so the profile stays as the user left it.
        app = web_main.WebApp()
        watcher = web_main.ForegroundWatcher(app)
        foreground = SimpleNamespace(process="Obsidian.exe")
        config = {
            "preset_follow_foreground": True,
            "preset_process_map": {"Obsidian.exe": "obsidian"},
            "active_preset": "codex",
        }
        with mock.patch.object(web_main, "detect_foreground", return_value=foreground):
            with mock.patch.object(web_main, "load_config", return_value=config):
                with mock.patch.object(app, "apply_profile", return_value="obsidian"):
                    watcher.check()
                with mock.patch.object(
                    app, "apply_profile", return_value="obsidian"
                ) as apply:
                    watcher.check()
        apply.assert_not_called()


class ShutdownTests(unittest.TestCase):
    """The app ends when the user says so."""

    def test_the_shutdown_does_not_wait_for_the_window(self) -> None:
        # The window is closed from its own event, so asking it to close
        # itself there waits for ever.  The process ends instead.
        app = web_main.WebApp()
        app.window = mock.Mock()
        app.workers = mock.Mock()
        app.control = mock.Mock()
        app.server = mock.Mock()

        with mock.patch.object(web_main.os, "_exit") as exit_mock:
            app.shutdown()

        exit_mock.assert_called_once_with(0)
        app.window.destroy.assert_not_called()

    def test_the_shutdown_stops_the_workers_even_when_one_fails(self) -> None:
        app = web_main.WebApp()
        app.window = mock.Mock()
        app.workers = mock.Mock()
        app.workers.stop.side_effect = OSError("the bridge is stuck")
        app.control = mock.Mock()
        app.server = mock.Mock()

        with mock.patch.object(web_main.os, "_exit") as exit_mock:
            app.shutdown()

        exit_mock.assert_called_once_with(0)
        app.control.stop.assert_called_once()


class SavePictureTests(unittest.TestCase):
    """A picture of the glasses is written where the user wants it."""

    def test_the_picture_is_copied_to_the_place_the_user_chooses(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "shot.jpg"
            source.write_bytes(b"the picture")
            target = root / "pictures" / "photo.jpg"
            target.parent.mkdir()
            app = web_main.WebApp()
            app.window = mock.Mock()
            app.window.create_file_dialog.return_value = (str(target),)
            with mock.patch.object(
                web_main.glass_bridge, "capture_path", return_value=source
            ):
                path = app.save_picture("shot.jpg")
            self.assertEqual(path, str(target))
            self.assertEqual(target.read_bytes(), b"the picture")

    def test_the_picture_is_not_written_when_the_place_is_cancelled(self) -> None:
        app = web_main.WebApp()
        app.window = mock.Mock()
        app.window.create_file_dialog.return_value = None
        with mock.patch.object(
            web_main.glass_bridge, "capture_path", return_value=Path("shot.jpg")
        ):
            path = app.save_picture("shot.jpg")
        self.assertEqual(path, "")

    def test_a_picture_that_is_not_there_is_reported(self) -> None:
        app = web_main.WebApp()
        app.window = mock.Mock()
        app.window.create_file_dialog.return_value = ("D:\\pictures\\photo.jpg",)
        with mock.patch.object(
            web_main.glass_bridge, "capture_path", return_value=None
        ):
            path = app.save_picture("shot.jpg")
        self.assertEqual(path, "")


if __name__ == "__main__":
    unittest.main()
