import json
import zipfile

import pytest

from max_pump_sprite_studio.core.models import Asset, Project
from max_pump_sprite_studio.features.exporting.exporter import export
from max_pump_sprite_studio.features.porting.importer import ingest
from max_pump_sprite_studio.infrastructure.storage.project_manager import open_project


def test_export(tmp_path, png):
    bank = tmp_path
    p = Project()
    p.assets["pixel"] = Asset(ingest(p, bank, png(bank / "1.png")))
    path = export(p, bank, tmp_path)
    assert (path / "addon.json").exists()
    with pytest.raises(FileExistsError):
        export(p, bank, tmp_path)

    def cancel(*args):
        raise InterruptedError

    with pytest.raises(InterruptedError):
        export(p, bank, tmp_path, overwrite=True, progress=cancel)
    assert (path / "addon.json").exists()
    z = export(p, bank, tmp_path, "zip")
    blob = z.read_bytes()
    assert blob == export(p, bank, tmp_path, "zip", True).read_bytes()
    assert len(zipfile.ZipFile(z).namelist()) == 2
    p.assets["pixel"].source = ingest(p, bank, png(bank / "2.png"))
    (bank / p.assets["pixel"].source).write_bytes(b"bad")
    with pytest.raises(ValueError):
        export(p, bank, tmp_path, overwrite=True)
    assert (path / "addon.json").exists()
    assert not list(tmp_path.glob(".mps-*"))


def test_project_path(tmp_path):
    doc = json.loads(Project().dump())
    doc["sources"] = {"../evil": "image.png"}
    with zipfile.ZipFile(tmp_path / "bad.mpsproject", "w") as z:
        z.writestr("project.json", json.dumps(doc))
    with pytest.raises(ValueError):
        open_project(tmp_path / "bad.mpsproject", tmp_path / "bank")
