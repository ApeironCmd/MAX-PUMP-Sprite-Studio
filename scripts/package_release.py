"""Run the frozen smoke test and collect only the assets from this build."""

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tomllib
from pathlib import Path

from max_pump_sprite_studio import __version__
from max_pump_sprite_studio.infrastructure.updates import platform_asset

ROOT = Path(__file__).resolve().parents[1]


def main():
    name = platform_asset()
    if sys.platform == "darwin":
        # Universal2 also runs on Intel. The native x64 distribution is separate.
        name = "MAX-PUMP-Sprite-Studio-macOS-arm64"
    version = tomllib.loads((ROOT / "pyproject.toml").read_text("utf8"))["project"]["version"]
    if version != __version__ or (
        os.getenv("GITHUB_REF_TYPE") == "tag" and os.environ["GITHUB_REF_NAME"] != "v" + version
    ):
        raise SystemExit("Package, tag and project versions must match")
    dist = ROOT / "dist"
    exe = dist / ("MAX-PUMP Sprite Studio" + (".exe" if sys.platform == "win32" else ""))
    subprocess.run(
        [str(exe), "--self-test"],
        check=True,
        timeout=150,
        env={**os.environ, "QT_QPA_PLATFORM": "offscreen"},
    )
    out = dist / ("release-" + version) / name.removesuffix(".exe")
    out.mkdir(parents=True, exist_ok=True)
    target = out / name
    shutil.copy2(exe, target)
    with target.open("rb") as f:
        digest = hashlib.file_digest(f, "sha256").hexdigest()
    manifest = {"name": name, "size": target.stat().st_size, "digest": "sha256:" + digest}
    (out / (name + ".json")).write_text(json.dumps(manifest, indent=2) + "\n", "utf8")
    files = [target, out / (name + ".json")]
    if sys.platform != "win32":
        archive = out / (name + ".tar.gz")
        with tarfile.open(archive, "w:gz") as tar:
            tar.add(target, arcname=name)
            for path in ["LICENSE", "NOTICE", "README.md", "docs"]:
                tar.add(ROOT / path, arcname=path)
        files.append(archive)
    else:
        for path in ["LICENSE", "NOTICE", "README.md"]:
            shutil.copy2(ROOT / path, out / path)
        shutil.copytree(ROOT / "docs", out / "docs", dirs_exist_ok=True)
    lines = []
    for path in files:
        with path.open("rb") as f:
            lines.append(f"{hashlib.file_digest(f, 'sha256').hexdigest()}  {path.name}\n")
    (out / (name + ".sha256")).write_text("".join(lines), "utf8", newline="\n")
    print(target, digest)


if __name__ == "__main__":
    main()
