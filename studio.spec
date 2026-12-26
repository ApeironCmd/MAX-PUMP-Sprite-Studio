from pathlib import Path
import sys

base = Path(SPECPATH)
src = base / "src"
package = src / "max_pump_sprite_studio"
sys.path.insert(0, str(src))
from max_pump_sprite_studio import __version__
from max_pump_sprite_studio.config import APP_NAME

version_info = None
if sys.platform == "win32":
    from PyInstaller.utils.win32 import versioninfo as vi
    from max_pump_sprite_studio.infrastructure.updates import platform_asset

    major, minor, patch = map(int, __version__.split("."))
    numbers = (major, minor, patch, 0)
    if not all(0 <= n <= 65535 for n in numbers):
        raise ValueError("Windows version components must fit in 16 bits")
    fields = {
        "ProductName": APP_NAME,
        "ProductVersion": __version__,
        "FileDescription": APP_NAME,
        "FileVersion": __version__,
        "OriginalFilename": platform_asset(),
    }
    # English (US), Unicode. Match the translation entry to the string table.
    table = vi.StringTable("040904B0", [vi.StringStruct(k, v) for k, v in fields.items()])
    version_info = vi.VSVersionInfo(
        ffi=vi.FixedFileInfo(filevers=numbers, prodvers=numbers),
        kids=[
            vi.StringFileInfo([table]),
            vi.VarFileInfo([vi.VarStruct("Translation", [0x0409, 1200])]),
        ],
    )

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
    name=APP_NAME, version=version_info, debug=False, strip=False, upx=False,
    console=False, icon=str(package / "assets/studio.ico") if sys.platform=="win32" else None,
)
if version_info is not None:
    actual = vi.read_version_info_from_executable(exe.name)
    if actual is None or actual.toRaw() != version_info.toRaw():
        raise ValueError(f"Incorrect Windows version resource in {exe.name}")
