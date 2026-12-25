from pathlib import Path
import sys

base = Path(SPECPATH)
src = base / "src"
package = src / "max_pump_sprite_studio"
a = Analysis(
    [str(package / "__main__.py")],
    pathex=[str(src)],
    binaries=[],
    datas=[(str(package / d), package.name + "/" + d) for d in ("profiles", "assets")],
    hiddenimports=["PySide6.QtSvg", "PIL.PngImagePlugin"],
    hookspath=[],
    runtime_hooks=[],
    excludes=["tkinter", "PySide6.QtWebEngineCore", "PySide6.QtQml", "PySide6.QtQuick"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, a.binaries, a.datas, [],
    target_arch='universal2' if sys.platform=='darwin' else None,
    name="MAX-PUMP Sprite Studio", debug=False, strip=False, upx=False,
    console=False, icon=str(package / "assets/studio.ico") if sys.platform=="win32" else None,
)
