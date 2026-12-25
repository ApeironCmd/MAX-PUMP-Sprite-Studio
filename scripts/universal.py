"""Build the macOS universal2 fallback from the release's locked dependencies."""

import hashlib
import io
import subprocess
import sys
import tempfile
import tomllib
import urllib.request
import zipfile
from pathlib import Path


def check(path):
    subprocess.run(["lipo", str(path), "-verify_arch", "x86_64", "arm64"], check=True)


def merge_pillow():
    import PIL

    check(sys.executable)
    lock = tomllib.loads(Path("uv.lock").read_text())
    pillow = next(p for p in lock["package"] if p["name"] == "pillow")
    wheel = next(
        w for w in pillow["wheels"] if "cp312-cp312-macosx" in w["url"] and w["url"].endswith("_arm64.whl")
    )
    with urllib.request.urlopen(wheel["url"], timeout=45) as response:
        payload = response.read()
    assert "sha256:" + hashlib.sha256(payload).hexdigest() == wheel["hash"]
    root = Path(PIL.__file__).parent.parent
    with zipfile.ZipFile(io.BytesIO(payload)) as archive, tempfile.TemporaryDirectory() as work:
        for name in archive.namelist():
            if not name.endswith((".so", ".dylib")):
                continue
            original = root / name
            assert original.is_file() and original.resolve().is_relative_to(root.resolve()), name
            other = Path(work) / "arm"
            merged = Path(work) / "merged"
            other.write_bytes(archive.read(name))
            subprocess.run(
                ["lipo", "-create", str(original), str(other), "-output", str(merged)], check=True
            )
            check(merged)
            merged.chmod(0o755)
            merged.replace(original)
            print("Merged", name)


def check_binary():
    from PyInstaller.archive.readers import CArchiveReader

    program = Path("dist/MAX-PUMP Sprite Studio")
    check(program)
    subprocess.run(["codesign", "--verify", "--all-architectures", str(program)], check=True)
    package = CArchiveReader(str(program))
    with tempfile.TemporaryDirectory() as work:
        target = Path(work) / "library"
        count = 0
        for name, metadata in package.toc.items():
            if metadata[-1] != "b":
                continue
            target.write_bytes(package.extract(name))
            print("Verifying", name, flush=True)
            check(target)
            count += 1
        assert count > 10
        print("Verified both architectures for", count, "libraries")


if __name__ == "__main__":
    if sys.argv[1] == "merge":
        merge_pillow()
    else:
        check_binary()
