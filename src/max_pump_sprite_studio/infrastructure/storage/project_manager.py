import os
import shutil
from pathlib import Path
from tempfile import NamedTemporaryFile
from zipfile import ZipFile

from max_pump_sprite_studio.config import DEMO_PROJECT
from max_pump_sprite_studio.core.models import Project
from max_pump_sprite_studio.infrastructure.storage.archive_loader import idle


def demo_icon(path=DEMO_PROJECT):
    """Read only the small preview frame, without extracting the demo bank."""
    with ZipFile(path) as archive:
        project = Project.load(archive.read("project.json"))
        return archive.read("sources/" + project.assets["run_1"].source + ".png")


def members(p):
    for sid, name in p.sources.items():
        yield sid, f"sources/{sid}.png", name
    for key in p.layer_files():
        yield key, f"layers/{key}.png", "Layer PNG"


def save(p: Project, bank: Path, path: Path, progress=idle):
    with NamedTemporaryFile(dir=path.parent, delete=False) as f:
        tmp = Path(f.name)
    try:
        with ZipFile(tmp, "w", allowZip64=True) as z:
            z.writestr("project.json", p.dump().encode())
            files = list(members(p))
            for i, (sid, member, name) in enumerate(files):
                progress(i, len(files), name)
                z.write(bank / sid, member)
        progress(len(files), len(files), path.name)
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def open_project(path: Path, bank: Path, progress=idle):
    bank.mkdir(parents=True, exist_ok=True)
    with ZipFile(path) as z:
        if z.getinfo("project.json").file_size > 64 * 1024**2:
            raise ValueError("Project metadata exceeds 64 MiB")
        p = Project.load(z.read("project.json"))
        files = list(members(p))
        if sum(z.getinfo(member).file_size for _, member, _ in files) > shutil.disk_usage(bank).free:
            raise OSError("Недостаточно места / Disk full")
        for i, (sid, member, name) in enumerate(files):
            progress(i, len(files), name)
            f = bank / sid
            with z.open(member) as reader, f.open("xb") as writer:
                shutil.copyfileobj(reader, writer, 1024 * 1024)
    return p
