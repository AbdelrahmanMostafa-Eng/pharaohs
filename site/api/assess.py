"""The website's live assessor: POST a task, get the engine's assessment.

The engine in ``_engine/`` is a byte-for-byte copy of ``pharaohs/policy/`` (``tools/site_data.py`` writes it and
``tests/test_site_parity.py`` checks it). This file adds only the HTTP edge:

* POST only, ``application/json``, with a Content-Length of at most 32 KiB and at most 2,000 characters of task text.
  32 KiB holds any 2,000-character task however a client escapes it (a sign outside the BMP escapes to 12 bytes).
* A cross-site request guard, not access control: a browser request from another site is refused (Origin and
  Sec-Fetch-Site are checked when present), while a request with neither header, such as ``curl``, is answered.
  The engine is public and the repository ships it, so there is nothing to protect beyond a browser being made
  to call this endpoint for another page.
* No rate limit here; the platform's limits apply.
* Nothing is logged, stored or sent anywhere. The function makes no outbound calls.
"""

from __future__ import annotations

import json
import sys
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from typing import Any, Protocol
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _engine import assess

MAX_CHARS = 2000
MAX_BODY = 32 * 1024
JSON_TYPE = "application/json; charset=utf-8"


class _Readable(Protocol):
    def read(self, size: int = -1, /) -> bytes: ...


def _error(status: int, message: str) -> tuple[int, dict[str, str], bytes]:
    return status, _headers(), json.dumps({"error": message}).encode("utf-8")


def _headers(**extra: str) -> dict[str, str]:
    return {
        "Content-Type": JSON_TYPE,
        "Cache-Control": "no-store",
        "X-Content-Type-Options": "nosniff",
        "Cross-Origin-Resource-Policy": "same-origin",
        **extra,
    }


def _same_origin(lowered: dict[str, str]) -> bool:
    site = lowered.get("sec-fetch-site")
    if site is not None and site not in ("same-origin", "none"):
        return False
    origin = lowered.get("origin")
    if origin is None:
        return True
    host = lowered.get("x-forwarded-host") or lowered.get("host") or ""
    return urlsplit(origin).netloc.lower() == host.lower() and host != ""


def respond(method: str, headers: dict[str, str], body: _Readable) -> tuple[int, dict[str, str], bytes]:
    """The whole request, as a pure function of its inputs: status, headers and body."""
    if method != "POST":
        status, base, payload = _error(405, "POST a JSON object with a text field.")
        return status, {**base, "Allow": "POST"}, payload
    lowered = {k.lower(): v for k, v in headers.items()}
    if not _same_origin(lowered):
        return _error(403, "Requests from another site are refused.")
    if lowered.get("content-type", "").split(";")[0].strip().lower() != "application/json":
        return _error(415, "Send application/json.")
    if "content-length" not in lowered:
        return _error(411, "Send a Content-Length.")
    try:
        length = int(lowered["content-length"])
    except ValueError:
        return _error(400, "Content-Length is not a number.")
    if length < 0:
        return _error(400, "Content-Length is negative.")
    if length > MAX_BODY:
        return _error(413, "The body is larger than 32 KiB.")
    try:
        data: Any = json.loads(body.read(length).decode("utf-8"))
    except (UnicodeDecodeError, ValueError, RecursionError):
        return _error(400, "The body is not JSON.")
    text = data.get("text") if isinstance(data, dict) else None
    if not isinstance(text, str) or not text.strip():
        return _error(400, "Give a task as a non-empty text field.")
    if len(text) > MAX_CHARS:
        return _error(413, "The task is longer than 2,000 characters.")
    try:
        result = assess(text).to_dict()
    except Exception:  # the engine is deterministic; a fault is reported without the input
        return _error(500, "The engine could not assess this task.")
    return 200, _headers(), json.dumps(result, ensure_ascii=True).encode("utf-8")


class handler(BaseHTTPRequestHandler):
    def _send(self) -> None:
        status, headers, payload = respond(self.command, dict(self.headers.items()), self.rfile)
        self.send_response(status)
        for key, value in headers.items():
            self.send_header(key, value)
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        if self.command != "HEAD":  # a HEAD answer carries the headers only
            self.wfile.write(payload)

    do_GET = do_POST = do_PUT = do_DELETE = do_PATCH = do_OPTIONS = do_HEAD = _send

    def log_message(self, format: str, *args: Any) -> None:
        """Log nothing: task text never reaches a log."""
