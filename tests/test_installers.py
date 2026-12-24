"""The one-line installers check the download before they install it.

``install.sh`` runs here against a local server holding a stand-in executable and its ``SHA256SUMS``. The
Distributions workflow runs both installers (``install.ps1`` on Windows) against the real executables.
"""

from __future__ import annotations

import functools
import hashlib
import http.server
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
INSTALL_SH = REPO / "site" / "public" / "install.sh"
INSTALL_PS1 = REPO / "site" / "public" / "install.ps1"


def _asset() -> str:
    system = "macos" if sys.platform == "darwin" else "linux"
    machine = {"amd64": "x86_64", "aarch64": "arm64"}.get(platform.machine().lower(), platform.machine().lower())
    return f"pharaohs-{system}-{machine}"


class _Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: object) -> None:
        pass


@unittest.skipIf(os.name == "nt" or shutil.which("sh") is None, "install.sh is for macOS and Linux")
class InstallShTests(unittest.TestCase):
    def setUp(self) -> None:
        self.work = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.work, ignore_errors=True)
        self.release = self.work / "release"
        self.release.mkdir()
        stand_in = self.release / _asset()
        stand_in.write_text("#!/bin/sh\necho 'pharaohs 9.9.9'\n", encoding="utf-8")
        digest = hashlib.sha256(stand_in.read_bytes()).hexdigest()
        (self.release / "SHA256SUMS").write_text(f"{digest}  {_asset()}\n", encoding="utf-8")
        handler = functools.partial(_Quiet, directory=str(self.release))
        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.shutdown)
        self.addCleanup(self.server.server_close)

    def install(self) -> subprocess.CompletedProcess[str]:
        env = {
            "PATH": os.environ.get("PATH", ""),
            "HOME": str(self.work / "home"),
            "PHARAOHS_DOWNLOAD_URL": f"http://127.0.0.1:{self.server.server_address[1]}",
            "PHARAOHS_INSTALL_DIR": str(self.work / "bin"),
        }
        return subprocess.run(
            ["sh", str(INSTALL_SH)], env=env, capture_output=True, encoding="utf-8", check=False, timeout=60
        )

    def test_installs_a_checked_download(self) -> None:
        done = self.install()
        self.assertEqual(done.returncode, 0, done.stderr)
        installed = self.work / "bin" / "pharaohs"
        self.assertTrue(os.access(installed, os.X_OK))
        self.assertIn("checksum ok", done.stdout)
        self.assertIn("installed pharaohs 9.9.9", done.stdout)
        self.assertIn("is not on your PATH", done.stdout)

    def test_refuses_a_download_that_does_not_match(self) -> None:
        (self.release / _asset()).write_text("#!/bin/sh\necho tampered\n", encoding="utf-8")
        done = self.install()
        self.assertNotEqual(done.returncode, 0)
        self.assertIn("checksum mismatch", done.stderr)
        self.assertFalse((self.work / "bin" / "pharaohs").exists())

    def test_a_download_that_does_not_run_leaves_the_old_install(self) -> None:
        self.assertEqual(self.install().returncode, 0)
        broken = self.release / _asset()
        broken.write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
        digest = hashlib.sha256(broken.read_bytes()).hexdigest()
        (self.release / "SHA256SUMS").write_text(f"{digest}  {_asset()}\n", encoding="utf-8")
        done = self.install()
        self.assertNotEqual(done.returncode, 0)
        self.assertIn("did not run", done.stderr)
        self.assertIn("9.9.9", (self.work / "bin" / "pharaohs").read_text(encoding="utf-8"))
        self.assertEqual([path.name for path in (self.work / "bin").iterdir()], ["pharaohs"])  # nothing staged left

    def test_refuses_a_release_without_a_checksum_entry(self) -> None:
        (self.release / "SHA256SUMS").write_text("0" * 64 + "  some-other-file\n", encoding="utf-8")
        done = self.install()
        self.assertNotEqual(done.returncode, 0)
        self.assertIn("has no entry", done.stderr)


class InstallerTextTests(unittest.TestCase):
    """What both scripts promise, kept true by reading them."""

    def test_neither_script_asks_for_elevation_or_phones_home(self) -> None:
        for script in (INSTALL_SH, INSTALL_PS1):
            text = script.read_text(encoding="utf-8")
            self.assertNotIn("sudo", text.replace("No sudo", ""), script.name)
            self.assertNotIn("RunAs", text, script.name)
            self.assertIn("SHA256SUMS", text, script.name)
            hosts = {line for line in text.splitlines() if "https://" in line and not line.lstrip().startswith("#")}
            for line in hosts:
                self.assertIn("github.com/", line, f"{script.name} reaches somewhere other than GitHub: {line}")

    def test_scripts_use_unix_line_endings(self) -> None:
        self.assertNotIn(b"\r\n", INSTALL_SH.read_bytes())


if __name__ == "__main__":
    unittest.main()
