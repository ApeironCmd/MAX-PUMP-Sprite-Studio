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


def save(p: Project, bank: Path, path: Path, progress=idle):
    with NamedTemporaryFile(dir=path.parent, delete=False) as f:
        tmp = Path(f.name)
    try:
        with ZipFile(tmp, "w", allowZip64=True) as z:
            z.writestr("project.json", p.dump().encode())
            for i, sid in enumerate(p.sources):
                progress(i, len(p.sources), p.sources[sid])
                z.write(bank / sid, "sources/" + sid + ".png")
        progress(len(p.sources), len(p.sources), path.name)
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def open_project(path: Path, bank: Path, progress=idle):
    bank.mkdir(parents=True, exist_ok=True)
    with ZipFile(path) as z:
        p = Project.load(z.read("project.json"))
        for i, sid in enumerate(p.sources):
            progress(i, len(p.sources), p.sources[sid])
            f = bank / sid
            with z.open("sources/" + sid + ".png") as reader, f.open("xb") as writer:
                shutil.copyfileobj(reader, writer, 1024 * 1024)
    return p
