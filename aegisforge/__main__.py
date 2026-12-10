"""Deprecated ``python -m aegisforge``: runs ``pharaohs`` and prints one notice on stderr."""

from __future__ import annotations

from pharaohs._legacy import main

if __name__ == "__main__":
    raise SystemExit(main())
