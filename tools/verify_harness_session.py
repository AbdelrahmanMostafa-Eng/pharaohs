"""Dispatch to a harness-specific clean-session verifier."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Callable
from importlib import import_module
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def main() -> int:
    parser = argparse.ArgumentParser(add_help=False, allow_abbrev=False)
    parser.add_argument("--agent", choices=("codex", "copilot", "kilo-code", "claude-code"), default="kilo-code")
    args, _ = parser.parse_known_args()
    modules = {
        "codex": "tools.verify_codex_session",
        "copilot": "tools.verify_copilot",
        "kilo-code": "tools.verify_kilo_session",
        "claude-code": "tools.verify_claude_code_session",
    }
    run: Callable[[], int] = import_module(modules[args.agent]).main
    return run()


if __name__ == "__main__":
    raise SystemExit(main())
