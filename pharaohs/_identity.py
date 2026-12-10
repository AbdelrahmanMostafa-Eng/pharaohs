"""The project's name, kept in one place.

Every user-facing mention of the tool name in code reads these constants.
``LEGACY_NAME`` is the name before 1.0.0rc1; it survives for one release as a
deprecated console command and as an accepted data-format prefix.
"""

from __future__ import annotations

NAME = "pharaohs"
DISPLAY_NAME = "Pharaohs"
LEGACY_NAME = "aegisforge"
REPOSITORY_URL = "https://github.com/AbdelrahmanMostafa-Eng/pharaohs"


def format_id(kind: str, version: str) -> str:
    """Return a data-format identifier such as ``pharaohs.policy-scenarios/v2``."""
    return f"{NAME}.{kind}/{version}"


def legacy_format_id(kind: str, version: str) -> str:
    """Return the same identifier under the old name; loaders still accept it for one release."""
    return f"{LEGACY_NAME}.{kind}/{version}"
