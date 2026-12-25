"""Secret scanning (plan task 1.9).

Every key-shaped fixture is assembled at runtime from parts, so this file never holds a
literal that the scanner (or any other secret scanner) would report.
"""

from __future__ import annotations

import contextlib
import errno
import io
import json
import os
import random
import re
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

from pharaohs.cli import _printable, main
from pharaohs.scan import _looks_generated, redact_text, scan_diff, scan_paths, scan_text

ROOT = Path(__file__).parents[1]
_RNG = random.Random(1729)
_UPPER = "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567"
_ALNUM = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789"
_B64 = _ALNUM + "+/"
_URLSAFE = _ALNUM + "-_"


def _chars(alphabet: str, length: int) -> str:
    return "".join(_RNG.choice(alphabet) for _ in range(length))


def _aws_key_id() -> str:
    return "AK" + "IA" + _chars(_UPPER, 16)


def _github_token() -> str:
    return "gh" + "p_" + _chars(_ALNUM, 36)


def _github_pat() -> str:
    return "github" + "_pat_" + _chars(_ALNUM, 22) + "_" + _chars(_ALNUM, 59)


def _jwt() -> str:
    header = "ey" + "J" + _chars(_URLSAFE, 30)
    payload = "ey" + "J" + _chars(_URLSAFE, 60)
    return f"{header}.{payload}.{_chars(_URLSAFE, 43)}"


def _slack_token() -> str:
    return "xo" + "xb-" + "-".join(_chars("0123456789", 12) for _ in range(2)) + "-" + _chars(_ALNUM, 24)


def _stripe_key() -> str:
    return "s" + "k_" + "live_" + _chars(_ALNUM, 24)


def _google_key() -> str:
    return "AI" + "za" + _chars(_URLSAFE, 35)


def _private_key() -> str:
    dashes = "-" * 5
    body = "\n".join(_chars(_B64, 64) for _ in range(4))
    return f"{dashes}BEGIN RSA PRIVATE KEY{dashes}\n{body}\n{dashes}END RSA PRIVATE KEY{dashes}"


def _random_secret() -> str:
    return _chars(_B64, 40)


TRUE_POSITIVES = {
    "aws-access-key-id": lambda: f"aws_access_key_id = {_aws_key_id()}",
    "aws-secret-access-key": lambda: f"aws_secret_access_key = {_random_secret()}",
    "github-token": lambda: f"export GH_TOKEN={_github_token()}",
    "github-fine-grained-token": lambda: f"token: {_github_pat()}",
    "private-key": _private_key,
    "jwt": lambda: f"Authorization: Bearer {_jwt()}",
    "slack-token": lambda: f'SLACK_BOT_TOKEN="{_slack_token()}"',
    "stripe-secret-key": lambda: f"STRIPE_KEY={_stripe_key()}",
    "google-api-key": lambda: f'const key = "{_google_key()}";',
    "high-entropy-secret": lambda: f'client_secret = "{_random_secret()}"',
}

FALSE_POSITIVES = [
    "sha256 = " + "0123456789abcdef" * 4,  # a content digest
    "id: 3f2b8c1e-4d5a-4b6c-9e7f-1a2b3c4d5e6f",  # a UUID
    'password = "changeme"',  # a placeholder
    'api_key = os.environ["API_KEY"]',  # read from the environment
    "token: ${{ secrets.GITHUB_TOKEN }}",  # a CI expression
    'secret = "<your-secret-here>"',  # a template
    "AWS example key: AK" + "IAIOSFODNN7" + "EXAMPLE",  # AWS's documented example
    "publishable = p" + "k_live_" + "abcdefghijklmnopqrstuvwx",  # Stripe publishable keys are public
    "Never commit a line like -----BEGIN PRIVATE KEY----- to git.",  # prose with no key body
    "The JWT header starts with ey" + "J and has three parts.",
    'token = "' + "a" * 40 + '"',  # long but not random
    "Run `pharaohs scan --diff HEAD~20` before you push.",
    "PASS secret-handling: critical/high-assurance",  # an evaluation result, found in this repo
    "token_strategy: refresh-token-rotation-with-reuse-detection",  # words, not a value
]


class TruePositiveTests(unittest.TestCase):
    def test_each_kind_is_found(self) -> None:
        for rule, build in TRUE_POSITIVES.items():
            with self.subTest(rule=rule):
                findings = scan_text(build(), "fixture.txt")
                self.assertIn(rule, {f.rule for f in findings}, findings)

    def test_secret_in_a_json_ledger_with_escaped_newlines_is_found(self) -> None:
        entry = json.dumps({"event": "note", "text": "key follows\n" + _private_key()})
        self.assertIn("private-key", {f.rule for f in scan_text(entry, "ledger.jsonl")})

    def test_finding_has_a_location(self) -> None:
        text = "first line\nsecond line\n" + TRUE_POSITIVES["github-token"]()
        finding = scan_text(text, "notes.md")[0]
        self.assertEqual((finding.path, finding.line), ("notes.md", 3))
        self.assertGreater(finding.column, 0)


class FalsePositiveTests(unittest.TestCase):
    def test_lookalikes_are_not_reported(self) -> None:
        for text in FALSE_POSITIVES:
            with self.subTest(text=text):
                self.assertEqual(scan_text(text, "fixture.txt"), [])

    def test_inline_allow_marker_suppresses_a_line(self) -> None:
        text = TRUE_POSITIVES["google-api-key"]() + "  # pharaohs-scan: allow"
        self.assertEqual(scan_text(text, "fixture.py"), [])


class RedactionTests(unittest.TestCase):
    def test_output_never_contains_the_secret(self) -> None:
        for rule, build in TRUE_POSITIVES.items():
            text = build()
            with self.subTest(rule=rule):
                for finding in scan_text(text, "fixture.txt"):
                    self.assertNotIn(finding.secret_for_tests(), json.dumps(finding.to_dict()))
                    self.assertNotIn(finding.secret_for_tests(), finding.excerpt)

    def test_redact_text_replaces_every_secret(self) -> None:
        secrets = [_github_token(), _stripe_key(), _aws_key_id()]
        text = "a " + secrets[0] + " b " + secrets[1] + "\nc " + secrets[2]
        redacted, findings = redact_text(text)
        self.assertEqual(len(findings), 3)
        for secret in secrets:
            self.assertNotIn(secret, redacted)
        self.assertIn("[REDACTED:github-token]", redacted)

    def test_cli_output_is_redacted(self) -> None:
        secret = _github_token()
        with tempfile.TemporaryDirectory() as directory:
            Path(directory, "config.env").write_text(f"GH_TOKEN={secret}\n", encoding="utf-8")
            for flags in ([], ["--json"]):
                output = io.StringIO()
                with self.subTest(flags=flags), contextlib.redirect_stdout(output):
                    self.assertEqual(main(["scan", directory, *flags]), 1)
                self.assertNotIn(secret, output.getvalue())
                self.assertIn("github-token", output.getvalue())


class PathTests(unittest.TestCase):
    def test_directory_scan_skips_binary_and_vendored_files(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "image.png").write_bytes(b"\x89PNG\x00" + _github_token().encode())
            (root / "node_modules" / "pkg").mkdir(parents=True)
            (root / "node_modules" / "pkg" / "index.js").write_text(_github_token(), encoding="utf-8")
            (root / "app.py").write_text("print('hello')\n", encoding="utf-8")
            self.assertEqual(scan_paths([root]).findings, [])

    def test_git_directory_scan_respects_excludes(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            subprocess.run(["git", "init", "-q", str(root)], check=True)
            (root / ".gitignore").write_text("ignored.txt\n", encoding="utf-8")
            (root / "ignored.txt").write_text(_github_token(), encoding="utf-8")
            (root / ".git" / "info").mkdir(parents=True, exist_ok=True)
            (root / ".git" / "info" / "exclude").write_text("private.json\n", encoding="utf-8")
            (root / "private.json").write_text(_github_token(), encoding="utf-8")
            (root / "tracked.txt").write_text(_stripe_key(), encoding="utf-8")
            report = scan_paths([root])
        self.assertEqual({f.path for f in report.findings}, {"tracked.txt"})
        self.assertNotIn("private.json", report.files)

    def test_diff_scan_reports_only_added_lines(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            git = ["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@example.invalid"]
            subprocess.run(["git", "init", "-q", str(root)], check=True)
            (root / "a.txt").write_text("old line\n", encoding="utf-8")
            subprocess.run([*git, "add", "."], check=True)
            subprocess.run([*git, "commit", "-qm", "one"], check=True)
            (root / "a.txt").write_text(f"old line\nnew {_github_token()}\n", encoding="utf-8")
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                code = main(["scan", "--diff", "HEAD", "--root", str(root), "--json"])
        payload = json.loads(output.getvalue())
        self.assertEqual(code, 1)
        self.assertEqual(
            [(f["path"], f["line"], f["rule"]) for f in payload["findings"]], [("a.txt", 2, "github-token")]
        )


class RepositoryTests(unittest.TestCase):
    def test_this_test_file_is_clean(self) -> None:
        self.assertEqual(scan_paths([Path(__file__)]).findings, [])


class PinTests(unittest.TestCase):
    """Plan task 1.10: unpinned GitHub Actions, missing lockfiles, unpinned pip requirements."""

    def _pins(self, files: dict[str, str]) -> list[tuple[str, int, str]]:
        from pharaohs.scan import scan_pins

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name, text in files.items():
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                (root / name).write_text(text, encoding="utf-8")
            return [(f.path, f.line, f.rule) for f in scan_pins([root]).findings]

    def test_tag_and_branch_refs_are_flagged(self) -> None:
        workflow = (
            "jobs:\n  build:\n    steps:\n      - uses: actions/checkout@v4\n"
            "      - uses: actions/setup-python@main\n"
            "  reuse:\n    uses: octo/repo/.github/workflows/ci.yml@v1\n"
        )
        self.assertEqual(
            self._pins({".github/workflows/ci.yml": workflow}),
            [
                (".github/workflows/ci.yml", 4, "unpinned-action"),
                (".github/workflows/ci.yml", 5, "unpinned-action"),
                (".github/workflows/ci.yml", 7, "unpinned-action"),
            ],
        )

    def test_sha_local_and_digest_refs_pass(self) -> None:
        sha = "b4ffde65f46336ab88eb53be808477a3936bae11"
        workflow = (
            f"steps:\n  - uses: actions/checkout@{sha} # v4.1.1\n  - uses: ./.github/actions/setup\n"
            f"  - uses: docker://alpine@sha256:{'ab' * 32}\n  - name: no uses here\n"
        )
        self.assertEqual(self._pins({".github/workflows/ci.yml": workflow}), [])

    def test_docker_tag_is_flagged(self) -> None:
        self.assertEqual(
            self._pins({"ci.yml": "steps:\n  - uses: docker://alpine:3.19\n"}), [("ci.yml", 2, "unpinned-action")]
        )

    def test_package_json_needs_a_lockfile(self) -> None:
        self.assertEqual(self._pins({"site/package.json": "{}"}), [("site/package.json", 0, "missing-lockfile")])
        self.assertEqual(self._pins({"site/package.json": "{}", "site/package-lock.json": "{}"}), [])
        self.assertEqual(self._pins({"site/package.json": "{}", "site/pnpm-lock.yaml": ""}), [])

    def test_unpinned_requirements_are_flagged(self) -> None:
        requirements = (
            "# tools\nrequests==2.32.3\nflask>=3.0\nnumpy\n-r base.txt\n"
            "rich==13.7.1 \\\n    --hash=sha256:" + "0" * 64 + "\npydantic~=2.6\n"
        )
        self.assertEqual(
            self._pins({"requirements-dev.txt": requirements}),
            [
                ("requirements-dev.txt", 3, "unpinned-requirement"),
                ("requirements-dev.txt", 4, "unpinned-requirement"),
                ("requirements-dev.txt", 8, "unpinned-requirement"),
            ],
        )

    def test_this_repository_is_pinned(self) -> None:
        # The workflows, the CI examples under docs/ and requirements/dev.txt; CI runs the same check.
        from pharaohs.scan import scan_pins

        report = scan_pins([ROOT])
        self.assertEqual([(f.path, f.line, f.rule) for f in report.findings], [])
        self.assertGreaterEqual(len(report.files), 4)

    def test_cli_pins_exit_code(self) -> None:
        with tempfile.TemporaryDirectory() as directory, contextlib.redirect_stdout(io.StringIO()) as output:
            Path(directory, "ci.yml").write_text("steps:\n  - uses: actions/checkout@v4\n", encoding="utf-8")
            self.assertEqual(main(["scan", "--pins", directory]), 1)
            Path(directory, "ci.yml").write_text("steps:\n  - run: echo ok\n", encoding="utf-8")
            self.assertEqual(main(["scan", "--pins", directory]), 0)
        self.assertIn("unpinned-action", output.getvalue())


def _git(root: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True)


def _git_repo(directory: str) -> Path:
    root = Path(directory)
    _git(root, "init", "-q")
    _git(root, "config", "user.email", "test@example.invalid")
    _git(root, "config", "user.name", "Test")
    _git(root, "config", "commit.gpgsign", "false")
    return root


class HardeningTests(unittest.TestCase):
    """Findings of the Gate 1 quality review. Each one failed before its fix."""

    def assert_fast(self, text: str, limit: float = 2.0) -> None:
        started = time.perf_counter()
        scan_text(text, "x")
        redact_text(text)
        self.assertLess(time.perf_counter() - started, limit)

    def test_no_catastrophic_backtracking(self) -> None:
        self.assert_fast('<path d="' + _chars(_ALNUM + " .-", 100_000) + '"/>')
        self.assert_fast("token_" * 2_000)
        self.assert_fast(_chars(_URLSAFE, 60_000))
        self.assert_fast("-----BEGIN PRIVATE KEY-----\n" + "A: " * 200 + "!")
        self.assert_fast("-----BEGIN PRIVATE KEY-----\n" + "Proc-Type: x\n" * 5_000 + "!")

    def test_many_findings_scale_linearly(self) -> None:
        lines = "\n".join(f"key{i} = {_aws_key_id()}" for i in range(4_000))
        started = time.perf_counter()
        self.assertEqual(len(scan_text(lines, "x")), 4_000)
        self.assertLess(time.perf_counter() - started, 3.0)

    def test_overlapping_matches_are_redacted_together(self) -> None:
        secret = _random_secret()
        for text in (
            f"aws_credentials: {_aws_key_id()}:{secret}",
            f"GIT_TOKEN={_github_token()}:{secret}",
        ):
            with self.subTest(text=text[:12]):
                redacted, findings = redact_text(text)
                self.assertNotIn(secret, redacted)
                self.assertTrue(findings)
                self.assertTrue(all(secret not in finding.excerpt for finding in findings))

    def test_a_whole_private_key_is_redacted(self) -> None:
        key = _private_key()
        text = "config = (\n" + key + "\n)\nafter = 1\n"
        redacted, findings = redact_text(text)
        for body_line in key.splitlines()[1:-1]:
            self.assertNotIn(body_line, redacted)
        self.assertIn("after = 1", redacted)
        self.assertEqual(len(findings), 1)
        self.assertEqual(redacted.count("\n"), text.count("\n"))

    def test_more_secret_shapes(self) -> None:
        cases = {
            "connection string": "DATABASE_URL=postgres://app:" + _chars(_ALNUM, 20) + "@db.internal:5432/app",
            "anthropic key": '{"key": "sk-' + "ant-api03-" + _chars(_URLSAFE, 90) + '"}',
            "openai key": "OPENAI=sk-" + "proj-" + _chars(_URLSAFE, 60),
            "bearer header": '"Authorization": "Bearer ' + _chars(_URLSAFE, 40) + '"',
            "gitlab token": "token glpat" + "-" + _chars(_URLSAFE, 20),
        }
        for name, text in cases.items():
            with self.subTest(name=name):
                self.assertTrue(scan_text(text, "x"), name)

    def test_connection_string_placeholders_pass(self) -> None:
        for text in ("postgres://user:password@localhost/db", "postgres://app:${DB_PASSWORD}@db/app"):
            with self.subTest(text=text):
                self.assertEqual(scan_text(text, "x"), [])

    def test_excerpt_line_matches_with_form_feed(self) -> None:
        key = _aws_key_id()
        findings = scan_text(f"a\fb\nid = {key}\n", "x")
        self.assertEqual(findings[0].line, 2)
        self.assertIn("id = [REDACTED:aws-access-key-id]", findings[0].excerpt)

    def test_utf16_files_are_scanned(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory, "settings.ps1")
            path.write_bytes(f"$id = '{_aws_key_id()}'\r\n".encode("utf-16"))
            self.assertEqual(len(scan_paths([path]).findings), 1)

    def test_tracked_files_in_skip_directories_are_scanned(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = _git_repo(directory)
            (root / "dist").mkdir()
            (root / "dist" / "config.js").write_text(f"const id = '{_aws_key_id()}';\n", encoding="utf-8")
            _git(root, "add", "-f", "dist/config.js")
            self.assertEqual([f.path for f in scan_paths([root]).findings], ["dist/config.js"])

    def test_missing_path_or_nothing_scanned_is_an_error(self) -> None:
        with tempfile.TemporaryDirectory() as directory, contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(main(["scan", str(Path(directory, "no-such-file"))]), 2)
            self.assertEqual(main(["scan", directory]), 2)

    def test_diff_with_non_ascii_path_and_plus_plus_lines(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = _git_repo(directory)
            (root / "seed.txt").write_text("seed\n", encoding="utf-8")
            _git(root, "add", ".")
            _git(root, "commit", "-q", "-m", "seed")
            (root / "sécret.env").write_text(f"ID={_aws_key_id()}\n", encoding="utf-8")
            (root / "a.txt").write_text(f"++ counter\nid = {_aws_key_id()}\n", encoding="utf-8")
            _git(root, "add", ".")
            report = scan_diff(root, "HEAD")
            self.assertEqual(sorted(f.path for f in report.findings), ["a.txt", "sécret.env"])
            self.assertEqual([f.line for f in report.findings if f.path == "a.txt"], [2])

    def test_quoted_diff_paths_are_unquoted(self) -> None:
        from pharaohs.scan import _diff_path

        self.assertEqual(_diff_path('"b/s\\303\\251cret.env"'), "s\u00e9cret.env")
        self.assertEqual(_diff_path('"b/tab\\there"'), "tab\there")
        self.assertEqual(_diff_path("b/plain.txt"), "plain.txt")
        self.assertIsNone(_diff_path("/dev/null"))

    def test_removed_and_added_lines_that_look_like_headers(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = _git_repo(directory)
            (root / "notes.txt").write_text("-- old\n", encoding="utf-8")
            _git(root, "add", ".")
            _git(root, "commit", "-q", "-m", "seed")
            (root / "notes.txt").write_text(f"++ new\nid = {_aws_key_id()}\n", encoding="utf-8")
            report = scan_diff(root, "HEAD")
            self.assertEqual([(f.path, f.line) for f in report.findings], [("notes.txt", 2)])


class SecondReviewTests(unittest.TestCase):
    """Findings of the second Gate 1 review. Each one failed before its fix."""

    def _repo_with_change(self, directory: str, name: str, content: bytes, *, attributes: str = "") -> Path:
        root = _git_repo(directory)
        (root / "seed.txt").write_text("seed\n", encoding="utf-8", newline="\n")
        if attributes:
            (root / ".gitattributes").write_text(attributes, encoding="utf-8", newline="\n")
        _git(root, "add", ".")
        _git(root, "commit", "-q", "-m", "seed")
        (root / name).write_bytes(content)
        _git(root, "add", name)
        return root

    def test_diff_ignores_the_users_prefix_settings(self) -> None:
        for setting in ("diff.noprefix", "diff.mnemonicPrefix"):
            with self.subTest(setting=setting), tempfile.TemporaryDirectory() as directory:
                root = self._repo_with_change(directory, "creds.txt", f"id = {_aws_key_id()}\n".encode())
                _git(root, "config", setting, "true")
                report = scan_diff(root, "HEAD")
                self.assertEqual([(f.path, f.rule) for f in report.findings], [("creds.txt", "aws-access-key-id")])

    def test_diff_scans_files_git_shows_as_binary(self) -> None:
        secret = f"id = {_aws_key_id()}\n"
        cases = {
            "-diff attribute": ("creds.txt", secret.encode(), "creds.txt -diff\n"),
            "utf-16": ("creds16.txt", secret.encode("utf-16"), ""),
        }
        for label, (name, content, attributes) in cases.items():
            with self.subTest(case=label), tempfile.TemporaryDirectory() as directory:
                root = self._repo_with_change(directory, name, content, attributes=attributes)
                report = scan_diff(root, "HEAD")
                self.assertEqual([(f.path, f.rule) for f in report.findings], [(name, "aws-access-key-id")])

    def test_diff_reports_a_real_binary_file_as_skipped(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = self._repo_with_change(directory, "image.bin", b"\x00\x01\x02" * 50)
            report = scan_diff(root, "HEAD")
            self.assertEqual(report.skipped, ["image.bin"])

    def test_unparseable_diff_header_is_an_error(self) -> None:
        from pharaohs.scan import _diff_path

        with self.assertRaises(ValueError):
            _diff_path("w/creds.txt")

    def test_pins_on_a_missing_path_exits_2(self) -> None:
        stderr = io.StringIO()
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(stderr):
            code = main(["scan", "--pins", str(ROOT / "no-such-directory")])
        self.assertEqual(code, 2)
        self.assertIn("no such file or directory", stderr.getvalue())

    def test_utf32_is_decoded(self) -> None:
        secret = f"id = {_aws_key_id()}\n"
        for codec in ("utf-32", "utf-32-be"):
            with self.subTest(codec=codec), tempfile.TemporaryDirectory() as directory:
                path = Path(directory, "creds.txt")
                data = secret.encode(codec)
                if codec == "utf-32-be":
                    data = b"\x00\x00\xfe\xff" + data
                path.write_bytes(data)
                self.assertEqual([f.rule for f in scan_paths([path]).findings], ["aws-access-key-id"])

    @unittest.skipIf(os.name == "nt" or os.geteuid() == 0, "needs a POSIX user that file modes apply to")
    def test_an_unreadable_file_fails_the_scan(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory, "locked.txt")
            path.write_text("text\n", encoding="utf-8", newline="\n")
            path.chmod(0)
            try:
                with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                    self.assertEqual(main(["scan", str(path)]), 2)
            finally:
                path.chmod(0o600)

    def test_unreadable_file_is_reported_not_skipped(self) -> None:
        from unittest import mock

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory, "locked.txt")
            path.write_text("text\n", encoding="utf-8", newline="\n")
            with mock.patch.object(Path, "read_bytes", side_effect=PermissionError(13, "Permission denied")):
                report = scan_paths([path])
                stderr = io.StringIO()
                with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(stderr):
                    code = main(["scan", str(path)])
        self.assertEqual((report.unreadable, report.skipped), ([str(path)], []))
        self.assertEqual(code, 2)
        self.assertIn("could not read", stderr.getvalue())

    def test_connection_string_shapes(self) -> None:
        password = "Xk9mQ2vL7pR4zz"
        for url in (
            f"redis://:{password}@cache:6379/0",
            "postgres" + "://app:" + password[:6] + "/" + password[6:] + "@db.internal:5432/app",
        ):
            with self.subTest(url=url):
                self.assertEqual([f.rule for f in scan_text(f"URL = {url}\n", "x")], ["connection-string-password"])
        for benign in ("https://registry.example:443/@scope/pkg", "postgres://app:${DB_PASSWORD}@db/app"):
            with self.subTest(benign=benign):
                self.assertEqual(scan_text(f"URL = {benign}\n", "x"), [])

    def test_private_key_in_escaped_json_and_string_pieces(self) -> None:
        key = _private_key()
        escaped = json.dumps({"key": key}).replace("/", "\\/")
        pieces = "key = (\n" + "\n".join(f'    "{line}\\n"' for line in key.split("\n")) + "\n)\n"
        for label, text in (("json with escaped slashes", escaped), ("string pieces", pieces)):
            with self.subTest(shape=label):
                self.assertEqual([f.rule for f in scan_text(text, "x")], ["private-key"])
                redacted, _ = redact_text(text)
                for line in key.split("\n")[1:-1]:
                    self.assertNotIn(line[:20], redacted.replace("\\/", "/"))

    def test_placeholder_words_by_chance_inside_a_random_secret(self) -> None:
        """Found while writing the test below: a random token containing "yOUr" or "FAke" was skipped."""
        for word in ("yOUr", "FAke", "sAMPLE", "dummY"):
            token = _jwt()
            token = token[:20] + word + token[24:]
            with self.subTest(word=word):
                self.assertEqual([f.rule for f in scan_text(f"token={token}\n", "x")], ["jwt"])
        for placeholder in (
            "your-api-key-here-0123456789",
            "EXAMPLE_TOKEN_0123456789abcdef",
            "fake_9f8e7d6c5b4a3f2e1d0c",
        ):
            with self.subTest(placeholder=placeholder):
                self.assertEqual(scan_text(f"api_key = {placeholder}\n", "x"), [])

    def test_control_characters_in_a_path_are_escaped_in_output(self) -> None:
        """Second Gate 1 review, finding G: a path with a newline could forge an extra output line."""
        with tempfile.TemporaryDirectory() as directory:
            try:
                (Path(directory) / "a\nb.txt").write_bytes(b"")
            except OSError:
                self.skipTest("this file system does not allow control characters in names (Windows)")
            (Path(directory) / "a\nb.txt").unlink()
            root = self._repo_with_change(directory, "a\nb.txt", f"id = {_aws_key_id()}\n".encode())
            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(io.StringIO()):
                code = main(["scan", "--diff", "HEAD", "--root", str(root)])
        self.assertEqual(code, 1)
        first = stdout.getvalue().splitlines()[0]
        self.assertTrue(first.startswith("a\\nb.txt:1:"), first)

    def test_printed_paths_escape_every_control_character(self) -> None:
        """Runs everywhere, including Windows, where such a file cannot exist on disk."""
        self.assertEqual(_printable("a\nb\rc\td\x1be\x7ff.txt"), "a\\nb\\rc\\td\\x1be\\x7ff.txt")
        self.assertEqual(_printable("docs/ünïcode name.md"), "docs/ünïcode name.md")

    def test_many_secrets_on_one_line_stay_linear(self) -> None:
        line = " ".join(f"token={_jwt()}" for _ in range(2000))
        started = time.perf_counter()
        findings = scan_text(line, "x")
        redact_text(line)
        elapsed = time.perf_counter() - started
        self.assertEqual(len(findings), 2000)
        self.assertLess(elapsed, 3.0)


class ThirdReviewTests(unittest.TestCase):
    """Findings of the third Gate 1 review. Each one failed before its fix."""

    def test_diff_ignores_diff_relative_from_a_subdirectory(self) -> None:
        """N2: with diff.relative, git printed paths relative to the subdirectory and the scan saw 0 files."""
        with tempfile.TemporaryDirectory() as directory:
            root = _git_repo(directory)
            sub = root / "sub"
            sub.mkdir()
            (root / "top.txt").write_text("seed\n", encoding="utf-8", newline="\n")
            (sub / "wide.txt").write_bytes(b"")
            _git(root, "add", ".")
            _git(root, "commit", "-q", "-m", "seed")
            (root / "top.txt").write_text(f"id = {_aws_key_id()}\n", encoding="utf-8", newline="\n")
            (sub / "wide.txt").write_bytes(f"id = {_aws_key_id()}\n".encode("utf-16"))
            _git(root, "config", "diff.relative", "true")
            report = scan_diff(sub, "HEAD")
        self.assertEqual(sorted({finding.path for finding in report.findings}), ["sub/wide.txt", "top.txt"])

    def test_a_deleted_binary_file_is_not_reported(self) -> None:
        """N2 guard: deletions now come from git, not from a missing file, and still add nothing to scan."""
        with tempfile.TemporaryDirectory() as directory:
            root = _git_repo(directory)
            (root / "wide.txt").write_bytes("seed\n".encode("utf-16"))
            _git(root, "add", ".")
            _git(root, "commit", "-q", "-m", "seed")
            (root / "wide.txt").unlink()
            report = scan_diff(root, "HEAD")
        self.assertEqual((report.files, report.missing, report.findings), ([], [], []))

    def test_tracked_files_with_non_utf8_names_are_scanned(self) -> None:
        """N4: ls-files names were decoded with "replace", so such a file was never opened."""
        if sys.platform == "win32" or sys.getfilesystemencoding().lower() not in {"utf-8", "utf8"}:
            self.skipTest("needs a POSIX file system that stores raw bytes in names")
        with tempfile.TemporaryDirectory() as directory:
            root = _git_repo(directory)
            name = os.fsdecode(b"caf\xe9.txt")
            try:
                (root / name).write_text(f"id = {_aws_key_id()}\n", encoding="utf-8", newline="\n")
            except OSError as error:  # macOS (APFS) refuses names that are not UTF-8
                if error.errno != errno.EILSEQ:
                    raise
                self.skipTest("this file system refuses names that are not UTF-8")
            _git(root, "add", ".")
            report = scan_paths([root])
        self.assertEqual(len(report.findings), 1)
        self.assertEqual(report.files, [name])

    def test_a_failed_git_command_is_named_in_the_error(self) -> None:
        """N8: the message said "git -c failed" for a diff error."""
        from pharaohs.scan import _git_output

        with tempfile.TemporaryDirectory() as directory:
            root = _git_repo(directory)
            with self.assertRaisesRegex(ValueError, r"^git diff failed"):
                _git_output(root, "-c", "core.quotePath=false", "diff", "--no-such-option")
            # A revision that names no commit is reported as such before any diff runs.
            with self.assertRaisesRegex(ValueError, "does not name one"):
                scan_diff(root, "no-such-revision")

    def test_excerpts_cannot_forge_output_lines(self) -> None:
        """N5: a finding's excerpt was printed raw, so a carriage return could hide it on a terminal."""
        with tempfile.TemporaryDirectory() as directory:
            file = Path(directory) / "x.txt"
            file.write_bytes(f"token={_jwt()}\rclean.txt:1:1: nothing\x1b[2K\n".encode())
            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(io.StringIO()):
                code = main(["scan", str(file)])
        self.assertEqual(code, 1)
        self.assertNotIn("\r", stdout.getvalue())
        self.assertNotIn("\x1b", stdout.getvalue())

    def test_a_port_and_path_are_not_a_connection_string_password(self) -> None:
        """N7: allowing "/" in the password made "host:443/path@version" look like user:password@host."""
        urls = (
            "https://cdn.jsdelivr.net:443/npm/lodash4x@4.17.21/lodash.min.js",
            "docker://registry.local:5000/team/api7Svc@sha256:0f3c",
            "http://localhost:3000/api/v1/Auth2Token@home",
        )
        for url in urls:
            with self.subTest(url=url):
                self.assertEqual(scan_text(f"see {url}\n", "x"), [])
        # A "/" inside a real password still counts; the string is split so this file does not hold a secret.
        found = scan_text("url = postgres://app:" + "Qx7mR2" + "/kP9vLwZ3t" + "@db.internal/app\n", "x")
        self.assertEqual([finding.rule for finding in found], ["connection-string-password"])

    def test_mixed_case_pieces_joined_by_a_separator_are_not_words(self) -> None:
        """Found while testing N7: 12% of random 12-letter passwords with a "/" were taken for words."""
        rng = random.Random(5)
        letters = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
        passwords = []
        for _ in range(500):
            token = "".join(rng.choice(letters) for _ in range(12))
            passwords.append(token[:4] + "/" + token[4:])
        # Only the words check is under test; a few random tokens also fall under the separate entropy floor.
        mixed = [p for p in passwords if re.search("[a-z]", p) and re.search("[A-Z]", p)]
        self.assertEqual([p for p in mixed if not _looks_generated(p)], [])
        self.assertEqual(len(scan_text("url = postgres://app:" + "UTLz" + "/FoJusTeK" + "@db.internal/app\n", "x")), 1)
        for words in ("high-assurance", "Release/Notes", "README.md", "API_KEY_NAME"):
            with self.subTest(words=words):
                self.assertEqual(scan_text(f"token = {words}\n", "x"), [])


class FourthReviewTests(unittest.TestCase):
    """Findings of the fourth Gate 1 review. Each one failed before its fix."""

    def test_a_password_may_start_with_digits_and_a_slash(self) -> None:
        """m1: the port exclusion also hid real passwords such as "12345/..." when no host came before them."""
        tail = "".join(_RNG.choice(_ALNUM) for _ in range(14))
        for line in (
            "url = postgres://user:" + "12345/" + tail + "@db/app",
            "url = redis://:" + "443/" + tail + "@cache:6379",
        ):
            with self.subTest(line=line[:24]):
                self.assertEqual([f.rule for f in scan_text(line + "\n", "x")], ["connection-string-password"])

    def _repo(self, directory: str) -> Path:
        root = _git_repo(directory)
        (root / "seed.txt").write_text("seed\n", encoding="utf-8", newline="\n")
        _git(root, "add", ".")
        _git(root, "commit", "-q", "-m", "seed")
        return root

    def test_a_revision_range_is_refused(self) -> None:
        """m2: a range compares two commits, but binary files were read from the working tree."""
        with tempfile.TemporaryDirectory() as directory:
            root = self._repo(directory)
            for revision in ("HEAD~1..HEAD", "HEAD...main", "main..", "..HEAD"):
                with self.subTest(revision=revision), self.assertRaisesRegex(ValueError, "range"):
                    scan_diff(root, revision)

    def test_a_file_replaced_by_a_symlink_is_skipped_not_missing(self) -> None:
        """m3: a binary file replaced by a symlink to a directory failed the scan as a missing file."""
        if sys.platform == "win32":
            self.skipTest("symbolic links need extra rights on Windows")
        with tempfile.TemporaryDirectory() as directory:
            root = self._repo(directory)
            (root / "bin.dat").write_bytes(b"\x00\x01binary")
            (root / "folder").mkdir()
            _git(root, "add", ".")
            _git(root, "commit", "-q", "-m", "binary")
            (root / "bin.dat").unlink()
            (root / "bin.dat").symlink_to("folder")
            report = scan_diff(root, "HEAD")
        self.assertEqual(report.missing, [])
        self.assertIn("bin.dat", report.skipped)

    def test_context_settings_do_not_shift_line_numbers(self) -> None:
        """nit: diff.interHunkContext and GIT_DIFF_OPTS could add context lines between added lines."""
        with tempfile.TemporaryDirectory() as directory:
            root = self._repo(directory)
            lines = [f"line {n}" for n in range(1, 11)]
            (root / "app.txt").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
            _git(root, "add", ".")
            _git(root, "commit", "-q", "-m", "app")
            lines[1] = "changed"
            lines[4] = f"id = {_aws_key_id()}"
            (root / "app.txt").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
            _git(root, "config", "diff.interHunkContext", "10")
            report = scan_diff(root, "HEAD")
        self.assertEqual([(f.path, f.line) for f in report.findings], [("app.txt", 5)])


class FifthReviewTests(unittest.TestCase):
    """Findings of the fifth Gate 1 review. Each one failed before its fix."""

    def test_a_single_label_host_with_a_port_and_path_is_not_a_password(self) -> None:
        """N4: only dotted hosts and localhost were excluded, so internal hosts were flagged."""
        for url in (
            "http://verdaccio:4873/npm/left-pad@1.3.0",
            "docker://registry:5000/team/node@sha256:0f3c",
            "pip install git+https://gitea:3000/org/repo.git@v1.2.3",
            "curl http://api:8080/users/jane@example.com",
            "go get https://goproxy:8080/mod/pkg@v1.2.3",
        ):
            with self.subTest(url=url):
                self.assertEqual(scan_text(url + "\n", "x"), [])
        tail = "".join(_RNG.choice(_ALNUM) for _ in range(14))
        self.assertEqual(len(scan_text("url = redis://:" + "443/" + tail + "@cache:6379\n", "x")), 1)

    def test_revision_forms_that_name_a_range_are_refused(self) -> None:
        """N5: "HEAD^!" and "HEAD^-" are ranges without "..", and binary files were read from the working tree."""
        with tempfile.TemporaryDirectory() as directory:
            root = _git_repo(directory)
            for number in (1, 2):
                (root / "f.txt").write_text(f"{number}\n", encoding="utf-8", newline="\n")
                _git(root, "add", ".")
                _git(root, "commit", "-q", "-m", str(number))
            for revision in ("HEAD^!", "HEAD^-", "HEAD^-1", "HEAD^@"):
                with self.subTest(revision=revision), self.assertRaises(ValueError):
                    scan_diff(root, revision)
            self.assertEqual(scan_diff(root, "HEAD~1").findings, [])


class SixthReviewTests(unittest.TestCase):
    """Minor findings of the sixth Gate 1 review (m2). Each one failed before its fix."""

    def test_a_revision_named_by_its_message_is_resolved(self) -> None:
        """ ":/message" was read together with "^{commit}" as one search pattern and always refused."""
        with tempfile.TemporaryDirectory() as directory:
            root = _git_repo(directory)
            for message in ("first", "second"):
                (root / "f.txt").write_text(f"{message}\n", encoding="utf-8", newline="\n")
                _git(root, "add", ".")
                _git(root, "commit", "-q", "-m", message)
            self.assertEqual(scan_diff(root, ":/first").findings, [])
            self.assertEqual(scan_diff(root, "HEAD^{/first}").findings, [])
            with self.assertRaises(ValueError):
                scan_diff(root, ":/no commit says this")

    def test_a_package_and_its_version_after_a_port_is_not_a_password(self) -> None:
        """A one-segment registry path ending in "@x.y.z" is a package version, not user:password@host. A
        pre-release suffix is not excused: "@1.2.3-db" could be a host, so it fails closed."""
        for url in ("http://verdaccio:4873/left-pad@1.3.0", "https://registry:5000/react@18.2.0"):
            with self.subTest(url=url):
                self.assertEqual(scan_text(url + "\n", "x"), [])
        tail = "".join(_RNG.choice(_ALNUM) for _ in range(14))
        for host in (
            "10.0.0.5:6379",
            "cache:6379",
            "db.internal",
            "1.2.3:3306/db",
            "1.2.3.4",
            "1.2.3-db",
            "1.2.3-rc.1",
        ):
            with self.subTest(host=host):
                self.assertEqual(len(scan_text("url = redis://:" + "443/" + tail + "@" + host + "\n", "x")), 1)


if __name__ == "__main__":
    unittest.main()
