import json
import zipfile

import pytest

from max_pump_sprite_studio.config import AKANE_PROJECT, DEMO_PROJECT
from max_pump_sprite_studio.core.models import PIXEL, Asset, Project
from max_pump_sprite_studio.features.exporting.exporter import export
from max_pump_sprite_studio.features.exporting.validator import validate
from max_pump_sprite_studio.features.porting.importer import ingest
from max_pump_sprite_studio.features.porting.sprite_mapper import auto_port
from max_pump_sprite_studio.features.rendering.render_engine import render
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


@pytest.mark.parametrize("demo", [AKANE_PROJECT, DEMO_PROJECT])
def test_demo_port_preserves_composition(tmp_path, demo):
    p = open_project(demo, tmp_path)
    before = p.dump()
    assert auto_port(p, tmp_path, True).dump() == before
    if demo == AKANE_PROJECT:
        assert len(list(p.outputs())) == len(p.sources) == 66
        assert all(p.sources[a.source] == name for name, _, _, a in p.outputs())
        assert all(i.level == "Info" for i in validate(p, tmp_path))


def test_skeleton_demo(tmp_path):
    p = open_project(DEMO_PROJECT, tmp_path)
    assert len(list(p.outputs())) == 28
    assert not any(a.placeholder for a in p.assets.values())
    assert p.assets["select"].link == "logo" and p.assets["white"].link == "hud"
    issues = validate(p, tmp_path)
    assert all(i.level == "Info" for i in issues), issues
    frames = [render(p, tmp_path, key).image for key in PIXEL]
    assert len({frame.tobytes() for frame in frames}) == 3
    assert all(frame.getpixel((0, 0))[3] == 0 for frame in frames)


def test_project_path(tmp_path):
    doc = json.loads(Project().dump())
    doc["sources"] = {"../evil": "image.png"}
    with zipfile.ZipFile(tmp_path / "bad.mpsproject", "w") as z:
        z.writestr("project.json", json.dumps(doc))
    with pytest.raises(ValueError):
        open_project(tmp_path / "bad.mpsproject", tmp_path / "bank")
