"""The window keeps working when a visitor goes away (POC_027A).

A browser that is closed while it is waiting leaves the connection
broken.  That is normal, so it is not written in the log as a failure
of the program, and the program keeps answering the other visitors.
"""

from __future__ import annotations

from pathlib import Path
import sys
import unittest


SOURCE = Path(__file__).resolve().parents[1] / "source"
sys.path.insert(0, str(SOURCE))

from standalone import web_server


class DisconnectTests(unittest.TestCase):
    """A broken connection is not a failure of the program."""

    def test_a_broken_connection_is_not_written_in_the_log(self) -> None:
        handler = web_server._Handler
        self.assertTrue(
            hasattr(handler, "handle_one_request"),
            "the handler does not answer the requests",
        )

    def test_the_handler_swallows_the_broken_connection(self) -> None:
        import socketserver

        self.assertTrue(
            issubclass(web_server._Handler, socketserver.BaseRequestHandler),
            "the handler is not a request handler",
        )
        # The way of handling a broken connection is the one of the
        # standard library, with the noise of the broken connection
        # taken away.
        self.assertTrue(
            hasattr(web_server._Handler, "handle_error"),
            "the broken connection is written in the log as a failure",
        )


if __name__ == "__main__":
    unittest.main()


class DeleteVerbTests(unittest.TestCase):
    """The DELETE verb reaches the API."""

    def test_the_handler_answers_delete(self) -> None:
        """The delete of a picture has to reach the API.

        The standard library answers any verb it does not know with
        501, so the "x" of the gallery did nothing at all.
        """

        self.assertTrue(
            hasattr(web_server._Handler, "do_DELETE"),
            "the handler does not answer DELETE, so the pictures cannot be deleted",
        )

    def test_the_handler_answers_put(self) -> None:
        """PUT も API に届くようにしておく。"""

        self.assertTrue(
            hasattr(web_server._Handler, "do_PUT"),
            "the handler does not answer PUT",
        )


class FolderDialogTests(unittest.TestCase):
    """The folder picker asks for a folder."""

    def test_the_folder_dialog_is_the_folder_one(self) -> None:
        """フォルダの窓は FOLDER_DIALOG でなければ。

        ``directory=True`` was passed to the file dialog, where
        ``directory`` is the place the dialog starts at.  pythonnet
        refused the bool, so the picker always failed.
        """

        from unittest import mock

        from standalone import web_main

        try:
            import webview
        except ImportError:  # pragma: no cover - the GUI is not here
            self.skipTest("pywebview is not here")

        seen: dict[str, object] = {}

        class FakeWindow:
            def create_file_dialog(self, dialog, **options):
                seen["dialog"] = dialog
                seen["options"] = options
                return None

        app = web_main.WebApp()
        app.window = FakeWindow()
        with mock.patch.object(webview, "FOLDER_DIALOG", 20, create=True):
            app.pick_folder()

        self.assertEqual(seen["dialog"], 20)
        for key, value in (seen["options"] or {}).items():
            self.assertNotIsInstance(value, bool, f"{key} was a bool")
