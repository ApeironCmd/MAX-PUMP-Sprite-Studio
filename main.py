"""Compatibility launcher for existing Windows shortcuts."""

import sys
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
    from max_pump_sprite_studio.main import main

    raise SystemExit(main())
