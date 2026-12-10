"""Deprecated alias for :mod:`pharaohs`, kept for one release (1.0.x).

``import aegisforge`` and ``import aegisforge.<module>`` return the very same
module objects as ``pharaohs`` and ``pharaohs.<module>``, so ``isinstance``
checks and module state stay consistent. Importing this package emits a
``DeprecationWarning``. Migrate by replacing ``aegisforge`` with ``pharaohs``.
"""

from __future__ import annotations

import importlib
import importlib.abc
import importlib.machinery
import importlib.util
import sys
from types import ModuleType
import warnings

from pharaohs import *  # noqa: F401,F403  (re-export the public API)
from pharaohs import __all__, __version__  # noqa: F401
from pharaohs._identity import LEGACY_NAME, NAME
from pharaohs._legacy import NOTICE

warnings.warn(NOTICE, DeprecationWarning, stacklevel=2)


class _AliasLoader(importlib.abc.Loader):
    def __init__(self, target: str) -> None:
        self._target = target

    def create_module(self, spec: importlib.machinery.ModuleSpec) -> ModuleType:
        return importlib.import_module(self._target)

    def exec_module(self, module: ModuleType) -> None:
        """The target module is already executed."""


class _AliasFinder(importlib.abc.MetaPathFinder):
    """Resolve ``aegisforge.x.y`` to the already-imported ``pharaohs.x.y``."""

    prefix = LEGACY_NAME + "."

    def find_spec(self, fullname: str, path: object = None, target: object = None) -> importlib.machinery.ModuleSpec | None:
        if not fullname.startswith(self.prefix) or fullname == f"{LEGACY_NAME}.__main__":
            return None
        real = NAME + fullname[len(LEGACY_NAME):]
        if importlib.util.find_spec(real) is None:
            return None
        return importlib.machinery.ModuleSpec(fullname, _AliasLoader(real))


if not any(isinstance(finder, _AliasFinder) for finder in sys.meta_path):
    sys.meta_path.insert(0, _AliasFinder())

