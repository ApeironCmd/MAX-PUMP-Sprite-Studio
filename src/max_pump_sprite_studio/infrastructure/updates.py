"""Opt-in updates for the single-file build. Never run downloaded code here."""

import hashlib
import json
import os
import platform
import re
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from max_pump_sprite_studio import __version__

REPO = "ApeironCmd/MAX-PUMP-Sprite-Studio"
RELEASES = f"https://github.com/{REPO}/releases"
API = f"https://api.github.com/repos/{REPO}/releases/latest"


def asset_name(system, machine):
    arch = {"amd64": "x64", "x86_64": "x64", "aarch64": "arm64", "arm64": "arm64"}.get(machine.lower())
    os_name = {"win32": "Windows", "linux": "Linux", "darwin": "macOS"}.get(system)
    if not os_name or not arch:
        raise ValueError(f"{system} / {machine}")
    return f"MAX-PUMP-Sprite-Studio-{os_name}-{arch}" + (".exe" if system == "win32" else "")


@dataclass(frozen=True)
class Release:
    tag: str
    name: str
    digest: str
    size: int

    @property
    def url(self):
        return f"{RELEASES}/download/{self.tag}/{self.name}"


def select_release(data, name, current=__version__):
    tag = data["tag_name"]
    if data["draft"] or data["prerelease"] or not re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+", tag):
        raise ValueError("Expected stable release / Нужен стабильный выпуск")
    if tuple(map(int, tag[1:].split("."))) <= tuple(map(int, current.split("."))):
        return None
    for asset in data["assets"]:
        if asset["name"] != name:
            continue
        digest = asset.get("digest") or ""
        size = asset["size"]
        if (
            not re.fullmatch("sha256:[0-9a-f]{64}", digest)
            or type(size) is not int
            or not 0 < size <= 512 * 1024**2
        ):
            raise ValueError("Invalid size or SHA-256 / Некорректный размер или SHA-256")
        return Release(tag, name, digest[7:], size)
    raise ValueError(f"{name} — {RELEASES}/tag/{tag}")


def latest():
    try:
        with urlopen(
            Request(API, headers={"User-Agent": f"MAX-PUMP-Studio/{__version__}"}), timeout=15
        ) as stream:
            return json.loads(stream.read(2 * 1024**2))
    except HTTPError as error:
        if error.code not in (403, 429):
            raise
        error.close()
    # Anonymous GitHub API clients can share a rate limit behind a proxy.
    with urlopen(RELEASES + "/latest", timeout=15) as page:
        prefix = RELEASES + "/tag/"
        if not page.geturl().startswith(prefix):
            raise ValueError("Invalid release URL")
        tag = page.geturl()[len(prefix) :]
    data = {"tag_name": tag, "draft": False, "prerelease": False, "assets": []}
    if not re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+", tag):
        raise ValueError("Invalid release tag")
    if tuple(map(int, tag[1:].split("."))) > tuple(map(int, __version__.split("."))):
        with urlopen(f"{RELEASES}/download/{tag}/{platform_asset()}.json", timeout=15) as stream:
            if not stream.geturl().startswith("https://"):
                raise ValueError("HTTPS required")
            data["assets"].append(json.loads(stream.read(4096)))
    return data


def install(release, target: Path, progress):
    if target.is_symlink() or not target.is_file():
        raise ValueError("Expected a portable executable / Выберите переносимую сборку")
    digest = hashlib.sha256()
    with tempfile.TemporaryDirectory(dir=target.parent, prefix=".mps-update-") as work:
        staged = Path(work) / release.name
        with urlopen(release.url, timeout=30) as stream, staged.open("xb") as f:
            if not stream.geturl().startswith("https://"):
                raise ValueError("HTTPS required")
            while chunk := stream.read(512 * 1024):
                if f.tell() + len(chunk) > release.size:
                    raise ValueError("Size mismatch / Размер не совпадает")
                digest.update(chunk)
                f.write(chunk)
                progress(f.tell(), release.size, release.name)
            if f.tell() != release.size or digest.hexdigest() != release.digest:
                raise ValueError("SHA-256 mismatch / Контрольная сумма не совпадает")
            f.flush()
            os.fsync(f.fileno())
        staged.chmod(0o755)
        progress(release.size, release.size, "SHA-256 OK")
        return swap_binary(target, staged)


def swap_binary(target, staged):
    # A unique backup never replaces an older rollback copy.
    backup = target.with_name(f"{target.stem}-v{__version__}-{os.urandom(4).hex()}{target.suffix}")
    if os.name == "nt":
        # A running image cannot be overwritten directly on Windows.
        target.rename(backup)
        try:
            staged.rename(target)
        except BaseException:
            backup.rename(target)
            raise
    else:
        os.link(target, backup)
        os.replace(staged, target)
    return backup


def platform_asset():
    return asset_name(sys.platform, platform.machine())
