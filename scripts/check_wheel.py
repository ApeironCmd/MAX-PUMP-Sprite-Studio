"""Check the exact wheel contents and run a Qt smoke check outside the checkout."""

import os
import subprocess
import sys
import tempfile
import tomllib
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = "max_pump_sprite_studio"


def main():
    with (ROOT / "pyproject.toml").open("rb") as f:
        version = tomllib.load(f)["project"]["version"]
    wheel = ROOT / "dist" / f"{PACKAGE}-{version}-py3-none-any.whl"
    with tempfile.TemporaryDirectory() as work, zipfile.ZipFile(wheel) as archive:
        assert archive.testzip() is None
        members = archive.namelist()
        meta = f"{PACKAGE}-{version}.dist-info"
        assert "License-Expression: Apache-2.0" in archive.read(meta + "/METADATA").decode()
        assert archive.read(meta + "/licenses/LICENSE").split() == (ROOT / "LICENSE").read_bytes().split()
        assert "max-pump-sprite-studio" in archive.read(meta + "/entry_points.txt").decode()
        banner = PACKAGE + "/assets/skeletea.png"
        demo = PACKAGE + "/assets/skeleton.mpsproject"
        resources = (banner, demo, PACKAGE + "/assets/akane.mpsproject")
        resources += tuple(
            f"{PACKAGE}/assets/fonts/{family}{suffix}"
            for family in ("Geologica", "Unbounded")
            for suffix in (".ttf", "-OFL.txt")
        )
        for resource in resources:
            assert archive.read(resource) == (ROOT / "src" / resource).read_bytes()
        assert all(
            n.startswith((PACKAGE + "/", meta + "/"))
            and (n in resources or not n.lower().endswith((".png", ".rar", ".mpsproject", ".pyc")))
            for n in members
        )
        archive.extractall(work)
        code = """
import sys
from pathlib import Path
sys.path.insert(0, str(Path.cwd()))
from max_pump_sprite_studio.config import ROOT, profile
from max_pump_sprite_studio.main import Window, application
# Windows runners may expose the temporary directory through an 8.3 alias.
# Check the actual directory identity to reject imports from the checkout.
assert ROOT.parent.samefile(Path.cwd()), (ROOT.parent, Path.cwd())
assert profile("max_pump")["sizes"]["full"] == [1300,2048]
app=application()
w=Window(Path.cwd()/"settings")
assert not w.windowIcon().isNull()
assert not w.cover.pixmap().isNull()
assert w.demo_btn.isEnabled() and w.open_demo() and w.path is None
assert len(w.p.emotions) == 8
assert w.akane_btn.isEnabled()
w.akane_btn.click()
assert len(w.p.emotions) == 27 and w.path is None
w.close()
"""
        subprocess.run(
            [sys.executable, "-I", "-c", code],
            cwd=work,
            env={**os.environ, "QT_QPA_PLATFORM": "offscreen"},
            check=True,
        )
    print(f"Verified {wheel.name}")


if __name__ == "__main__":
    main()
