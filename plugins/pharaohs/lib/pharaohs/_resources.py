"""Package data, read the same way from a wheel, the single-file zipapp and a frozen binary.

Code reads its own data through :func:`resource` (``importlib.resources``), never through ``__file__``: inside
``pharaohs.pyz`` a module's ``__file__`` points into the archive, where ``open()`` fails.

The bundle (``resources/bundle``) is a small copy of the Pharaohs repository: the canon skills and the inputs of
the generated agent rules. Commands that need the canon use it when they are not run in a Pharaohs checkout, so
``pharaohs install --agent ...`` works for anyone who installed the package. ``tools/build_bundle.py`` writes it.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import sys
import tempfile
from collections.abc import Iterator
from importlib.resources import files
from importlib.resources.abc import Traversable
from pathlib import Path
from typing import Any

from . import __version__

CANON_MARKER = Path("hieroglyphics") / "canon" / "canon.json"


def resource(*parts: str) -> Traversable:
    """A file or directory inside the installed package."""
    node: Traversable = files("pharaohs")
    for part in parts:
        node = node / part
    return node


def read_json(*parts: str) -> Any:
    return json.loads(resource(*parts).read_text(encoding="utf-8"))


def cache_dir() -> Path:
    """The per-user cache: ``PHARAOHS_CACHE_DIR`` when set, else the platform's usual place."""
    override = os.environ.get("PHARAOHS_CACHE_DIR")
    if override:
        return Path(override)
    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        return Path(base) / "pharaohs" / "Cache"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Caches" / "pharaohs"
    return Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "pharaohs"


def walk(node: Traversable, prefix: str = "") -> Iterator[tuple[str, Traversable]]:
    """Every file below ``node`` as ``(relative posix name, node)``, in name order."""
    for child in sorted(node.iterdir(), key=lambda item: item.name):
        name = f"{prefix}{child.name}"
        if child.is_dir():
            yield from walk(child, name + "/")
        else:
            yield name, child


def bundled_root() -> Path:
    """A real directory holding the bundle; extracted once per version into the cache when zipped."""
    node = resource("resources", "bundle")
    if isinstance(node, Path):
        return node
    members = [(name, child.read_bytes()) for name, child in walk(node)]
    digest = hashlib.sha256()
    for name, data in members:
        digest.update(name.encode("utf-8") + b"\0" + hashlib.sha256(data).digest())
    target = cache_dir() / f"bundle-{__version__}-{digest.hexdigest()[:16]}"
    if (target / CANON_MARKER).is_file():
        return target
    target.parent.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix=".bundle-", dir=target.parent))
    try:
        for name, data in members:
            out = stage.joinpath(*name.split("/"))
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(data)
        try:
            os.replace(stage, target)
        except OSError:
            if not (target / CANON_MARKER).is_file():  # another process won the race only if the bundle is whole
                raise
    finally:
        shutil.rmtree(stage, ignore_errors=True)
    return target


def in_zipapp() -> bool:
    """True inside the single-file zipapp: the package is a zip member that no other interpreter can import."""
    return not getattr(sys, "frozen", False) and not isinstance(files("pharaohs"), Path)


def require_importable(what: str) -> None:
    """Refuse to write ``what`` (an agent's hook or MCP command) that would name an interpreter unable to import us."""
    if in_zipapp():
        raise ValueError(
            f"the zipapp cannot write {what}: an agent's interpreter cannot import Pharaohs from inside the archive. "
            "Install the executable or the package (pipx), or pass --python with an interpreter that has Pharaohs"
        )


def is_checkout(root: Path) -> bool:
    """True for a Pharaohs repository (or the bundle): the canon manifest is where commands expect it."""
    return (root / CANON_MARKER).is_file()


def canon_root(value: str | Path) -> Path:
    """The root that holds the canon: ``value`` when it is a checkout, else the bundle for the default ``.``."""
    root = Path(value).resolve()
    if is_checkout(root) or str(value) != ".":
        return root
    return bundled_root()


def catalog_root(value: str | Path) -> Path:
    """The root to search: ``value`` when it has skills of its own, else the bundle for the default ``.``."""
    root = Path(value).resolve()
    if str(value) != "." or is_checkout(root) or (root / "skills").is_dir() or (root / "registry").is_dir():
        return root
    return bundled_root()
