"""Local diagnostics only."""

import traceback
from pathlib import Path


def write_error(home: Path, kind, value, tb) -> None:
    try:
        (home / "error.log").write_text(
            "".join(traceback.format_exception(kind, value, tb)), encoding="utf8"
        )
    except OSError:
        # Keep the error dialog usable if the settings directory is read-only.
        traceback.print_exception(kind, value, tb)
