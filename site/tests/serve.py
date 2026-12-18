"""Serve site/dist with the headers from vercel.json and /api/assess from the real function, for local tests.

    python site/tests/serve.py [port]

It mirrors the production edge closely enough for Playwright, axe, Lighthouse and the header check: the same
headers, trailing-slash directories, a 404 page, and the Python function in-process.
"""

from __future__ import annotations

import importlib.util
import json
import re
import sys
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

SITE = Path(__file__).resolve().parents[1]
DIST = SITE / "dist"
CONFIG = json.loads((SITE / "vercel.json").read_text(encoding="utf-8"))
spec = importlib.util.spec_from_file_location("assess_function", SITE / "api" / "assess.py")
assert spec and spec.loader
FUNCTION = importlib.util.module_from_spec(spec)
spec.loader.exec_module(FUNCTION)


def headers_for(path: str) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    for rule in CONFIG["headers"]:
        pattern = "^" + re.sub(r"\(\.\*\)", ".*", rule["source"]) + "$"
        if re.match(pattern, path):
            out.extend((h["key"], h["value"]) for h in rule["headers"])
    return out


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args: object, **kwargs: object) -> None:
        super().__init__(*args, directory=str(DIST), **kwargs)  # type: ignore[arg-type]

    def end_headers(self) -> None:
        for key, value in headers_for(self.path.split("?")[0]):
            self.send_header(key, value)
        super().end_headers()

    def _api(self) -> None:
        status, headers, body = FUNCTION.respond(self.command, dict(self.headers.items()), self.rfile)
        self.send_response(status)
        for key, value in headers.items():
            self.send_header(key, value)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _api_route(self) -> bool:
        # Like Vercel with trailingSlash: true, the bare path answers 308 to the slashed one.
        path = self.path.split("?")[0]
        if path == "/api/assess":
            # Drain the body so the connection stays usable for the follow-up request.
            self.rfile.read(int(self.headers.get("Content-Length") or 0))
            self.send_response(308)
            self.send_header("Location", "/api/assess/")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return True
        if path == "/api/assess/":
            self._api()
            return True
        return False

    def do_POST(self) -> None:
        if not self._api_route():
            self.send_error(405)

    def do_GET(self) -> None:
        if self._api_route():
            return
        target = DIST / self.path.split("?")[0].lstrip("/")
        if not target.exists() or (target.is_dir() and not (target / "index.html").exists()):
            body = (DIST / "404.html").read_bytes() if (DIST / "404.html").exists() else b"not found"
            self.send_response(404)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        super().do_GET()

    def log_message(self, format: str, *args: object) -> None:
        pass


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 4321
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()
