"""The website's live assessor must be the engine, not a copy that drifts.

* The vendored engine in ``site/api/_engine/`` is byte-equal to ``pharaohs/policy/`` (and so is the ledger verifier
  the browser runs).
* The function's output equals the CLI's ``assess`` output on every task of the weighing dev split.
* The function refuses what it should: other methods, other origins, oversized or malformed input.
"""

from __future__ import annotations

import hashlib
import importlib.util
import io
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

from pharaohs.policy import assess

ROOT = Path(__file__).resolve().parents[1]
API = ROOT / "site" / "api"


def _load_function():
    spec = importlib.util.spec_from_file_location("site_assess_function", API / "assess.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


FUNCTION = _load_function()
HOST = "pharaohs.example"


def _post(text: object, *, origin: str | None = f"https://{HOST}", raw: bytes | None = None, ctype="application/json"):
    body = raw if raw is not None else json.dumps({"text": text}).encode("utf-8")
    headers = {"Host": HOST, "Content-Type": ctype, "Content-Length": str(len(body))}
    if origin is not None:
        headers["Origin"] = origin
    return FUNCTION.respond("POST", headers, io.BytesIO(body))


class VendoredBytesTests(unittest.TestCase):
    def test_engine_files_are_byte_equal_to_the_policy_package(self) -> None:
        source = ROOT / "pharaohs" / "policy"
        manifest = json.loads((API / "_engine" / "MANIFEST.json").read_text(encoding="utf-8"))["files"]
        expected = sorted(p.name for p in source.iterdir() if p.is_file() and p.suffix in (".py", ".json"))
        self.assertEqual(sorted(manifest), expected)
        for name, digest in manifest.items():
            with self.subTest(file=name):
                self.assertEqual((API / "_engine" / name).read_bytes(), (source / name).read_bytes())
                self.assertEqual(hashlib.sha256((source / name).read_bytes()).hexdigest(), digest)

    def test_browser_verifier_is_byte_equal_to_the_ledger_verifier(self) -> None:
        self.assertEqual(
            (ROOT / "site" / "src" / "vendor" / "verify.js").read_bytes(),
            (ROOT / "hieroglyphics" / "ledger" / "verify.js").read_bytes(),
        )

    def test_generated_site_data_is_fresh(self) -> None:
        result = subprocess.run(
            [sys.executable, str(ROOT / "tools" / "site_data.py"), "--check"],
            cwd=ROOT,
            capture_output=True,
            encoding="utf-8",
            env={**os.environ, "PYTHONPATH": str(ROOT)},
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


class ParityTests(unittest.TestCase):
    def test_function_equals_engine_on_every_weighing_dev_task(self) -> None:
        lines = (ROOT / "hieroglyphics" / "weighing" / "dev.jsonl").read_text(encoding="utf-8").splitlines()
        tasks = [json.loads(line)["task"] for line in lines if line.strip()]
        self.assertGreaterEqual(len(tasks), 300)
        mismatched = []
        for task in tasks:
            if len(task) > FUNCTION.MAX_CHARS:
                continue
            status, _headers, body = _post(task)
            if status != 200 or json.loads(body) != assess(task).to_dict():
                mismatched.append(task[:60])
        self.assertEqual(mismatched, [])

    def test_function_equals_the_cli_byte_for_byte_on_a_sample(self) -> None:
        lines = (ROOT / "hieroglyphics" / "weighing" / "dev.jsonl").read_text(encoding="utf-8").splitlines()
        tasks = [json.loads(line)["task"] for line in lines if line.strip()][::50]
        for task in tasks:
            with self.subTest(task=task[:40]):
                cli = subprocess.run(
                    [sys.executable, "-m", "pharaohs", "assess", "--json", "--text", task],
                    cwd=ROOT,
                    capture_output=True,
                    encoding="utf-8",
                    env={**os.environ, "PYTHONPATH": str(ROOT), "PYTHONIOENCODING": "utf-8"},
                    check=True,
                )
                status, _headers, body = _post(task)
                self.assertEqual(status, 200)
                self.assertEqual(json.loads(body), json.loads(cli.stdout))


class RefusalTests(unittest.TestCase):
    def test_get_is_refused(self) -> None:
        status, headers, _ = FUNCTION.respond("GET", {"Host": HOST}, io.BytesIO(b""))
        self.assertEqual(status, 405)
        self.assertEqual(headers["Allow"], "POST")

    def test_other_origin_is_refused(self) -> None:
        self.assertEqual(_post("ls", origin="https://evil.example")[0], 403)

    def test_cross_site_fetch_metadata_is_refused(self) -> None:
        body = json.dumps({"text": "ls"}).encode()
        headers = {"Host": HOST, "Content-Type": "application/json", "Content-Length": str(len(body))}
        headers["Sec-Fetch-Site"] = "cross-site"
        self.assertEqual(FUNCTION.respond("POST", headers, io.BytesIO(body))[0], 403)

    def test_same_origin_without_origin_header_is_allowed(self) -> None:
        self.assertEqual(_post("ls", origin=None)[0], 200)

    def test_too_long_is_refused(self) -> None:
        status, _, body = _post("a" * (FUNCTION.MAX_CHARS + 1))
        self.assertEqual(status, 413)
        self.assertIn("2,000", json.loads(body)["error"])

    def test_exactly_the_limit_is_allowed(self) -> None:
        self.assertEqual(_post("a" * FUNCTION.MAX_CHARS)[0], 200)

    def test_any_task_within_the_limit_fits_the_body_however_it_is_escaped(self) -> None:
        # json.dumps escapes non-ASCII: an accented letter takes 6 bytes and a sign outside the BMP takes 12.
        for ch in ("\u00e9", "\x01", "\U0001f600"):
            with self.subTest(ch=ascii(ch)):
                self.assertEqual(_post(ch * FUNCTION.MAX_CHARS)[0], 200)

    def test_oversized_body_is_refused_without_reading_it(self) -> None:
        headers = {"Host": HOST, "Content-Type": "application/json", "Content-Length": "999999"}
        self.assertEqual(FUNCTION.respond("POST", headers, io.BytesIO(b"{}"))[0], 413)

    def test_oversized_body_has_its_own_message(self) -> None:
        headers = {"Host": HOST, "Content-Type": "application/json", "Content-Length": "999999"}
        status, _, body = FUNCTION.respond("POST", headers, io.BytesIO(b"{}"))
        self.assertEqual(status, 413)
        self.assertIn("32 KiB", json.loads(body)["error"])

    def test_negative_content_length_is_refused_without_reading(self) -> None:
        headers = {"Host": HOST, "Content-Type": "application/json", "Content-Length": "-1"}
        self.assertEqual(FUNCTION.respond("POST", headers, io.BytesIO(b'{"text": "ls"}'))[0], 400)

    def test_missing_content_length_is_refused(self) -> None:
        headers = {"Host": HOST, "Content-Type": "application/json"}
        self.assertEqual(FUNCTION.respond("POST", headers, io.BytesIO(b'{"text": "ls"}'))[0], 411)

    def test_options_and_head_get_a_json_405(self) -> None:
        for method in ("OPTIONS", "HEAD", "PUT"):
            with self.subTest(method=method):
                status, headers, body = FUNCTION.respond(method, {"Host": HOST}, io.BytesIO(b""))
                self.assertEqual(status, 405)
                self.assertEqual(headers["Allow"], "POST")
                self.assertIn("error", json.loads(body))
        for method in ("GET", "POST", "PUT", "DELETE", "PATCH", "OPTIONS", "HEAD"):
            self.assertTrue(hasattr(FUNCTION.handler, f"do_{method}"), method)

    def test_bad_shapes_are_refused(self) -> None:
        for raw in (b"not json", b"[]", b'{"text": 3}', b'{"text": ""}', b'{"text": "   "}', b"\xff\xfe"):
            with self.subTest(raw=raw):
                self.assertEqual(_post(None, raw=raw)[0], 400)

    def test_wrong_content_type_is_refused(self) -> None:
        self.assertEqual(_post("ls", ctype="text/plain")[0], 415)

    def test_responses_are_not_cached_and_carry_no_input_echo_headers(self) -> None:
        status, headers, body = _post("rm -rf ~")
        self.assertEqual(status, 200)
        self.assertEqual(headers["Cache-Control"], "no-store")
        self.assertEqual(headers["Content-Type"], "application/json; charset=utf-8")
        self.assertEqual(json.loads(body)["risk_level"], "critical")

    def test_the_function_never_writes_to_stdout_or_stderr(self) -> None:
        out, err = io.StringIO(), io.StringIO()
        old = sys.stdout, sys.stderr
        sys.stdout, sys.stderr = out, err
        try:
            _post("cat .env")
            _post("x" * 5000)
            _post(None, raw=b"nope")
        finally:
            sys.stdout, sys.stderr = old
        self.assertEqual(out.getvalue() + err.getvalue(), "")


if __name__ == "__main__":
    unittest.main()
