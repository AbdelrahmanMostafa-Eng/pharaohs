"""Package data is found the same way from a folder, a wheel and a zip archive, on every platform."""

from __future__ import annotations

import os
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

from pharaohs import _resources


class CacheDirTests(unittest.TestCase):
    def test_override_wins(self):
        with mock.patch.dict(os.environ, {"PHARAOHS_CACHE_DIR": "somewhere"}):
            self.assertEqual(_resources.cache_dir(), Path("somewhere"))

    def test_each_platform_has_its_usual_place(self):
        env = {key: value for key, value in os.environ.items() if key not in {"PHARAOHS_CACHE_DIR", "XDG_CACHE_HOME"}}
        home = Path("home")
        with mock.patch.dict(os.environ, env, clear=True), mock.patch.object(Path, "home", return_value=home):
            with mock.patch.object(_resources.sys, "platform", "darwin"):
                self.assertEqual(_resources.cache_dir(), home / "Library" / "Caches" / "pharaohs")
            with mock.patch.object(_resources.sys, "platform", "linux"):
                self.assertEqual(_resources.cache_dir(), home / ".cache" / "pharaohs")
                with mock.patch.dict(os.environ, {"XDG_CACHE_HOME": "xdg"}):
                    self.assertEqual(_resources.cache_dir(), Path("xdg") / "pharaohs")
            with mock.patch.object(_resources.sys, "platform", "win32"):
                with mock.patch.dict(os.environ, {"LOCALAPPDATA": "local"}):
                    self.assertEqual(_resources.cache_dir(), Path("local") / "pharaohs" / "Cache")
                os.environ.pop("LOCALAPPDATA", None)
                self.assertEqual(_resources.cache_dir(), home / "AppData" / "Local" / "pharaohs" / "Cache")


class ZippedBundleTests(unittest.TestCase):
    """Inside the zipapp the bundle is a zip member; it is unpacked once, whole, into the cache."""

    def setUp(self):
        work = Path(tempfile.mkdtemp())
        self.addCleanup(__import__("shutil").rmtree, work, ignore_errors=True)
        archive = work / "bundle.zip"
        with zipfile.ZipFile(archive, "w") as zipped:
            zipped.writestr("pharaohs/resources/bundle/hieroglyphics/canon/canon.json", '{"skills": []}\n')
            zipped.writestr("pharaohs/resources/bundle/skills/a/b/SKILL.md", "# b\n")
        self.zipped = zipfile.Path(archive, "pharaohs/resources/bundle/")
        self.cache = work / "cache"

    def bundle(self) -> Path:
        with (
            mock.patch.object(_resources, "resource", return_value=self.zipped),
            mock.patch.dict(os.environ, {"PHARAOHS_CACHE_DIR": str(self.cache)}),
        ):
            return _resources.bundled_root()

    def test_unpacks_into_the_cache_once(self):
        first = self.bundle()
        self.assertTrue(_resources.is_checkout(first))
        self.assertEqual((first / "skills" / "a" / "b" / "SKILL.md").read_text(encoding="utf-8"), "# b\n")
        self.assertTrue(first.name.startswith(f"bundle-{_resources.__version__}-"))
        with mock.patch.object(_resources.os, "replace", side_effect=AssertionError("unpacked twice")):
            self.assertEqual(self.bundle(), first)
        self.assertEqual([path.name for path in self.cache.iterdir()], [first.name])  # no staging folder left

    def test_a_lost_race_keeps_the_winner(self):
        def other_process_wins(stage, target):
            Path(target, "hieroglyphics", "canon").mkdir(parents=True)
            Path(target, "hieroglyphics", "canon", "canon.json").write_text("{}", encoding="utf-8")
            raise OSError("target exists")

        with mock.patch.object(_resources.os, "replace", side_effect=other_process_wins):
            target = self.bundle()
        self.assertTrue(_resources.is_checkout(target))

    def test_a_failed_unpack_is_reported(self):
        with (
            mock.patch.object(_resources.os, "replace", side_effect=OSError("disk full")),
            self.assertRaisesRegex(OSError, "disk full"),
        ):
            self.bundle()
        self.assertEqual(list(self.cache.iterdir()), [])  # the half-written stage is gone


class RootTests(unittest.TestCase):
    def test_an_empty_project_uses_the_bundle_and_a_named_root_is_kept(self):
        with tempfile.TemporaryDirectory() as directory:
            cwd = os.getcwd()
            os.chdir(directory)
            try:
                self.assertTrue(_resources.is_checkout(_resources.canon_root(".")))
                self.assertTrue(_resources.is_checkout(_resources.catalog_root(".")))
                self.assertEqual(_resources.canon_root(directory), Path(directory).resolve())
            finally:
                os.chdir(cwd)


if __name__ == "__main__":
    unittest.main()
