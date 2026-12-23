"""Runtime resources in the wheel, source checkout and PyInstaller bundle."""

import json
from pathlib import Path

APP_NAME = "MAX-PUMP Sprite Studio"
ROOT = Path(__file__).resolve().parent
DEMO_PROJECT = ROOT / "assets/skeleton.mpsproject"
AKANE_PROJECT = ROOT / "assets/akane.mpsproject"
DEMO_PROJECTS = (AKANE_PROJECT, DEMO_PROJECT)


def profile(name: str) -> dict:
    return json.loads((ROOT / "profiles" / f"{name}.json").read_text("utf8"))
