#!/usr/bin/env python3
"""A read-only HTTP application supplied with the Linux administration lab."""

from __future__ import annotations

import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


def main() -> None:
    data = Path(os.environ.get("LAB_DATA", "/var/lib/hexlet-status/message.txt"))
    bind = os.environ.get("LAB_BIND", "127.0.0.1")
    port = int(os.environ.get("LAB_PORT", "8080"))
    if not 1 <= port <= 65535:
        raise ValueError("LAB_PORT must be between 1 and 65535")
    data.read_bytes()

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            if self.path == "/health":
                body = b"ok\n"
            elif self.path == "/":
                try:
                    body = data.read_bytes()
                except OSError as error:
                    print(f"Cannot read {data}: {error}", file=sys.stderr, flush=True)
                    self.send_error(503, "Application data unavailable")
                    return
            else:
                self.send_error(404, "Not found")
                return
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    with ThreadingHTTPServer((bind, port), Handler) as server:
        print(f"Listening on {bind}:{port}, data={data}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as error:
        print(f"Startup failed: {error}", file=sys.stderr, flush=True)
        sys.exit(1)
