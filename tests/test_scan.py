"""Secret scanning (plan task 1.9).

Every key-shaped fixture is assembled at runtime from parts, so this file never holds a
literal that the scanner (or any other secret scanner) would report.
"""

from __future__ import annotations

import contextlib
import io
import json
import random
import subprocess
import tempfile
import unittest
from pathlib import Path

from pharaohs.cli import main
from pharaohs.scan import redact_text, scan_paths, scan_text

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


if __name__ == "__main__":
    unittest.main()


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
