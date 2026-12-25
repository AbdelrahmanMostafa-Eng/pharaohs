"""The entry point of the standalone executable and the zipapp.

Agents' hook and MCP files call ``<interpreter> -m pharaohs.hooks AGENT EVENT`` and ``<interpreter> -m pharaohs mcp``
(see ``adapters/hook_files.py`` and ``adapters/mcp_files.py``). In the standalone executable the interpreter is the
executable itself, so it accepts those two forms as well as the plain command line.
"""

from __future__ import annotations

import sys
from collections.abc import Sequence


def main(argv: Sequence[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if args[:2] == ["-m", "pharaohs.hooks"]:
        from . import hooks

        return hooks.main(args[2:])
    if args[:2] == ["-m", "pharaohs"]:
        args = args[2:]
    from . import cli

    return cli.main(args)


if __name__ == "__main__":
    raise SystemExit(main())
