"""Validate six native distributions before staging a GitHub release draft."""

import hashlib
import json
import shutil
import struct
import sys
import tarfile
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MACHINES = {
    "Windows": {"x64": 0x8664, "arm64": 0xAA64},
    "Linux": {"x64": 62, "arm64": 183},
    "macOS": {"x64": 0x01000007, "arm64": 0x0100000C},
}


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def machine(path, system):
    with path.open("rb") as f:
        header = f.read(64)
        if system == "Windows" and header[:2] == b"MZ":
            f.seek(struct.unpack_from("<I", header, 60)[0])
            if f.read(4) == b"PE\0\0":
                return struct.unpack("<H", f.read(2))[0]
        if system == "Linux" and header[:6] == b"\x7fELF\x02\x01":
            return struct.unpack_from("<H", header, 18)[0]
        if system == "macOS" and header[:4] == b"\xcf\xfa\xed\xfe":
            return struct.unpack_from("<I", header, 4)[0]
    raise ValueError(f"Unknown binary format in {path}")


def verify_native(binary, system, arch):
    name = binary.name
    if machine(binary, system) != MACHINES[system][arch]:
        raise ValueError(f"Wrong architecture for {name}")
    manifest = binary.with_name(name + ".json")
    checksum = digest(binary)
    if json.loads(manifest.read_text("utf8")) != {
        "name": name,
        "size": binary.stat().st_size,
        "digest": "sha256:" + checksum,
    }:
        raise ValueError(f"Invalid updater manifest for {name}")
    files = [binary, manifest]
    if system != "Windows":
        archive = binary.with_name(name + ".tar.gz")
        with tarfile.open(archive, "r:gz") as tar:
            entry = tar.getmember(name)
            if not entry.isfile() or not entry.mode & 0o111:
                raise ValueError(f"Missing executable in {archive}")
            with tar.extractfile(entry) as stream:
                if hashlib.file_digest(stream, "sha256").hexdigest() != checksum:
                    raise ValueError(f"Archive differs from updater binary for {name}")
        files.append(archive)
    expected = binary.with_name(name + ".sha256").read_text("utf8").splitlines()
    if expected != [f"{digest(path)}  {path.name}" for path in files]:
        raise ValueError(f"Invalid SHA-256 for {name}")
    print(f"Verified {name}  {checksum}")
    return files


def collect(downloads, output):
    version = tomllib.loads((ROOT / "pyproject.toml").read_text("utf8"))["project"]["version"]
    files = []
    for system, arches in MACHINES.items():
        for arch in arches:
            name = f"MAX-PUMP-Sprite-Studio-{system}-{arch}" + (".exe" if system == "Windows" else "")
            matches = list(downloads.rglob(name))
            binaries = [p for p in matches if p.is_file()]
            if len(binaries) != 1:
                raise ValueError(f"Expected exactly one {name}, found {binaries}")
            files.extend(verify_native(binaries[0], system, arch))
    # Only one copy of the platform-independent wheel and source distribution.
    packages = downloads / "Studio-windows-latest"
    for suffix in ("-py3-none-any.whl", ".tar.gz"):
        [package] = packages.rglob(f"max_pump_sprite_studio-{version}{suffix}")
        files.append(package)
    output.mkdir()
    lines = []
    for path in sorted(files, key=lambda p: p.name):
        shutil.copyfile(path, output / path.name)
        lines.append(f"{digest(output / path.name)}  {path.name}\n")
    (output / "SHA256SUMS.txt").write_text("".join(lines), encoding="utf8", newline="\n")


if __name__ == "__main__":
    collect(Path(sys.argv[1]), Path(sys.argv[2]))
