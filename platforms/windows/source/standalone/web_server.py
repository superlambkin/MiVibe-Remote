"""Serve the React settings window from the Python process (POC_027A).

The server binds to the loopback interface only and serves both the API
and the built front end, so the window can be opened from the tray, from
a browser or from the packaged application.
"""

from __future__ import annotations

from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import socket
import sys
import threading
from typing import Callable
from standalone.web_api import ApiContext, _event_stream, handle_request


DEFAULT_PORT = 47321


def _static_root() -> Path:
    """Return the folder that holds the built front end.

    A packaged application keeps the front end inside the bundle, while a
    source run reads it from the ui folder next to the sources.
    """

    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", "")) / "ui"
    return Path(__file__).resolve().parents[2] / "ui" / "dist"


STATIC_ROOT = _static_root()


def find_free_port(preferred: int = DEFAULT_PORT) -> int:
    """Return the preferred port, or the next free one."""

    for candidate in range(preferred, preferred + 20):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
            # The probe must not set SO_REUSEADDR, because Windows then
            # accepts a port that another process already holds.
            try:
                probe.bind(("127.0.0.1", candidate))
            except OSError:
                continue
            return candidate
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.bind(("127.0.0.1", 0))
        return int(probe.getsockname()[1])


class _Handler(SimpleHTTPRequestHandler):
    """Static files plus the JSON API."""

    context: ApiContext
    static_root: Path

    def log_message(self, format: str, *args) -> None:  # noqa: A002 - stdlib name
        pass

    def handle_one_request(self) -> None:
        """Answer one request, and keep going when the visitor goes away.

        A browser that is closed while it waits leaves the connection
        broken.  That is normal, so it is not written in the log as a
        failure of the program.
        """

        try:
            super().handle_one_request()
        except (ConnectionAbortedError, ConnectionResetError, BrokenPipeError):
            self.close_connection = True

    def handle_error(self, request, client_address) -> None:  # noqa: A002 - stdlib name
        """Write a failure in the log, unless the visitor just went away."""

        exc = sys.exc_info()[1]
        if isinstance(exc, (ConnectionAbortedError, ConnectionResetError, BrokenPipeError)):
            # The visitor closed the window while it waited.  That is
            # normal, so it is not a failure of the program.
            return
        super().handle_error(request, client_address)

    def _send(self, status: int, body: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        try:
            self.wfile.write(body)
        except OSError:
            pass

    def do_GET(self) -> None:  # noqa: N802 - stdlib name
        if self.path.split("?", 1)[0] == "/api/events":
            self._serve_events()
            return
        if self.path.split("?", 1)[0].startswith("/api/"):
            status, body = handle_request(self, self.context)
            # A picture of the AI glasses comes as it is.
            content_type = "application/json; charset=utf-8"
            if body[:2] == b"\xff\xd8":
                content_type = "image/jpeg"
            elif body[:4] == b"\x89PNG":
                content_type = "image/png"
            self._send(status, body, content_type)
            return
        self._serve_static()

    def _serve_events(self) -> None:
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "keep-alive")
        self.end_headers()
        try:
            for chunk in _event_stream(self.context):
                self.wfile.write(chunk.encode("utf-8"))
                self.wfile.flush()
        except (OSError, BrokenPipeError):
            pass

    def do_POST(self) -> None:  # noqa: N802 - stdlib name
        status, body = handle_request(self, self.context)
        self._send(status, body, "application/json; charset=utf-8")

    def do_DELETE(self) -> None:  # noqa: N802 - stdlib name
        # 削除の口（/api/glass/captures/〈名前〉）は do_DELETE がないと
        # 501 になり、絵の削除ボタンが使えなかった。
        status, body = handle_request(self, self.context)
        self._send(status, body, "application/json; charset=utf-8")

    def do_PUT(self) -> None:  # noqa: N802 - stdlib name
        status, body = handle_request(self, self.context)
        self._send(status, body, "application/json; charset=utf-8")

    def _serve_static(self) -> None:
        root = self.static_root
        if not root.is_dir():
            self._send(
                503,
                b"<h1>UI not built</h1><p>Run npm run build in platforms/windows/ui</p>",
                "text/html; charset=utf-8",
            )
            return
        relative = self.path.split("?", 1)[0].lstrip("/") or "index.html"
        target = (root / relative).resolve()
        try:
            target.relative_to(root.resolve())
        except ValueError:
            target = root / "index.html"
        if target.is_dir():
            target = target / "index.html"
        if not target.is_file():
            target = root / "index.html"
        content_type = {
            ".html": "text/html; charset=utf-8",
            ".js": "text/javascript; charset=utf-8",
            ".css": "text/css; charset=utf-8",
            ".json": "application/json; charset=utf-8",
            ".svg": "image/svg+xml",
            ".png": "image/png",
            ".woff2": "font/woff2",
        }.get(target.suffix, "application/octet-stream")
        self._send(200, target.read_bytes(), content_type)


class UiServer:
    """Run the API and the front end on a background thread."""

    def __init__(
        self,
        context: ApiContext,
        port: int = DEFAULT_PORT,
        static_root: Path | None = None,
    ) -> None:
        self.context = context
        self.port = port
        self.static_root = static_root or STATIC_ROOT
        self._server: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.port}/"

    def start(self) -> "UiServer":
        # The context and the static root differ per server instance, so the
        # handler class is bound through a subclass instead of the class
        # attributes of the shared base.
        handler_class = type(
            "_BoundUiHandler",
            (_Handler,),
            {"context": self.context, "static_root": self.static_root},
        )
        try:
            self._server = ThreadingHTTPServer(("127.0.0.1", self.port), handler_class)
        except OSError:
            # The port was taken between the probe and the bind, so the
            # system picks one instead of stopping the application.
            self._server = ThreadingHTTPServer(("127.0.0.1", 0), handler_class)
            self.port = int(self._server.server_address[1])
        self._thread = threading.Thread(
            target=self._server.serve_forever, name="mivibe-ui", daemon=True
        )
        self._thread.start()
        return self

    def stop(self) -> None:
        if self._server is not None:
            self._server.shutdown()
            self._server.server_close()
            self._server = None
