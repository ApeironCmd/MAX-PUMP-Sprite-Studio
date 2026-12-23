import shutil

from max_pump_sprite_studio.core.models import MAX
from max_pump_sprite_studio.features.exporting.exporter import export
from max_pump_sprite_studio.features.porting.importer import import_character, scan
from max_pump_sprite_studio.infrastructure.storage.project_manager import open_project, save


def test_large(tmp_path, png):
    folder = tmp_path / "many"
    for i in range(1, 104):
        png(folder / f"ct_sprite_{i}.png")
    p = import_character(scan(folder, tmp_path)[0], tmp_path / "bank")
    assert len(p.emotions) == 103
    p.emotions[101].portrait.t.x = 14
    p.emotions.reverse()
    save(p, tmp_path / "bank", tmp_path / "большой.mpsproject")
    shutil.rmtree(folder)
    shutil.rmtree(tmp_path / "bank")
    q = open_project(tmp_path / "большой.mpsproject", tmp_path / "copy")
    assert q.dump() == p.dump()
    root = export(q, tmp_path / "copy", tmp_path)
    assert len(list(root.rglob("emoji/*.png"))) == 206
    assert (root / MAX["root"] / q.token / "emoji/103_m.png").exists()
