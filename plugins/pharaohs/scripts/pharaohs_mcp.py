"""Run the Pharaohs MCP server (read-only tools; ledgers are read inside the working directory) from the copy of Pharaohs bundled with this plugin."""

import sys

sys.dont_write_bytecode = True  # never write __pycache__ into the installed plugin
if sys.version_info < (3, 11):
    sys.stderr.write("Pharaohs needs Python 3.11 or newer, so the MCP server is not available.\n")
    raise SystemExit(1)
try:
    import importlib.machinery
    from pathlib import Path

    lib = Path(__file__).resolve().parent.parent / "lib"
    # Only the standard finders: another one (an editable install's, say) would quietly serve a module
    # this copy lacks from a different copy of Pharaohs.
    machinery = importlib.machinery
    standard = (machinery.BuiltinImporter, machinery.FrozenImporter, machinery.PathFinder)
    sys.meta_path[:] = [finder for finder in sys.meta_path if finder in standard]
    sys.path.insert(0, str(lib))
    from pharaohs.mcp import serve
    import pharaohs

    if not Path(pharaohs.__file__).resolve().is_relative_to(lib):
        raise ImportError("not the copy bundled with this plugin")
except BaseException as error:  # a damaged install must not fail open
    sys.stderr.write("Pharaohs could not start (%s), so the MCP server is not available.\n" % type(error).__name__)
    raise SystemExit(1)

raise SystemExit(serve(Path.cwd(), skills=Path(__file__).resolve().parent.parent / "skills"))
