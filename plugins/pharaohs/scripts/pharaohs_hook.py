"""Run the Pharaohs tool-call hook from the copy of Pharaohs bundled with this plugin."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "lib"))

from pharaohs.hooks import main  # noqa: E402

raise SystemExit(main())
