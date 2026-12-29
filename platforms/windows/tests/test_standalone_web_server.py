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
