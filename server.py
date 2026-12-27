"""Local static file server for the pet's web assets.

Runs on 127.0.0.1 with an ephemeral port in a daemon thread.
Call shutdown() on application exit to release the socket cleanly.
"""
from __future__ import annotations

import http.server
import socketserver
import sys
import threading
from pathlib import Path


class _SilentHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

    def log_message(self, format, *args):  # noqa: A002 - stdlib signature
        pass


class _Server(socketserver.ThreadingTCPServer):
    """Thread-per-connection; clients that vanish mid-response are normal
    (browser aborts, window closing) and must not print tracebacks."""

    daemon_threads = True
    allow_reuse_address = True

    def handle_error(self, request, client_address):
        exc = sys.exc_info()[1]
        if isinstance(exc, (BrokenPipeError, ConnectionResetError)):
            return
        super().handle_error(request, client_address)


class PetServer:
    """Serves `root` over http://127.0.0.1:<random port>."""

    def __init__(self, root: Path):
        root = Path(root)
        if not root.is_dir():
            raise FileNotFoundError(f"server root does not exist: {root}")

        handler = lambda *a, **k: _SilentHandler(*a, directory=str(root), **k)
        self._httpd = _Server(("127.0.0.1", 0), handler)
        self.port: int = self._httpd.server_address[1]
        self._thread = threading.Thread(
            target=self._httpd.serve_forever, name="pet-http", daemon=True
        )
        self._thread.start()

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.port}/web/index.html"

    def shutdown(self) -> None:
        """Stop serving and release the port. Safe to call twice."""
        try:
            self._httpd.shutdown()
            self._httpd.server_close()
        except Exception:
            pass