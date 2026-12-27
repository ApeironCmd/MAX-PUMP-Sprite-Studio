import stat
import zipfile

import pytest
from PIL import Image

from max_pump_sprite_studio.core.models import MAX
from max_pump_sprite_studio.features.exporting.exporter import export
from max_pump_sprite_studio.features.exporting.validator import structure
from max_pump_sprite_studio.features.porting.importer import import_character, ingest, scan
from max_pump_sprite_studio.features.porting.sprite_mapper import auto_port
from max_pump_sprite_studio.infrastructure.storage.archive_loader import extract


def test_auto_port_missing_run_frame(tmp_path, png):
    source = tmp_path / "source"
    png(source / "pixel_sprite.png")
    png(source / "run_2.png", color="blue")
    bank = tmp_path / "bank"
    p = import_character(scan(source, tmp_path)[0], bank)
    first, second = p.assets["run_1"], p.assets["run_2"]
    assert first.placeholder and first.source == p.assets["pixel"].source
    assert first.t is not p.assets["pixel"].t
    assert not second.placeholder and p.sources[second.source] == "run_2.png"
    before = p.dump()
    assert auto_port(p, bank).dump() == before
    assert auto_port(p, bank, overwrite=True).dump() == before

    # A real frame added later takes precedence over a static placeholder.
    sid = ingest(p, bank, png(source / "run_1.png", color="red"))
    auto_port(p, bank)
    assert p.assets["run_1"].source == sid and not p.assets["run_1"].placeholder
    assert p.assets["run_2"] == second


def test_detection(tmp_path, png):
    base = (
        tmp_path
        / "длинная папка с пробелами"
        / ("пакет" * 24)
        / ("длинный" * 16)
        / "materials/dro/sprites/test"
    )
    for name in ["Женя", "Smile"]:
        for n in (10, 2, 1):
            png(base / name / f"ct_sprite_{n}.png")
        png(base / name / "bonus.png")
    found = scan(tmp_path, tmp_path)
    assert len(found) == 2
    p = import_character(found[1], tmp_path / "bank")
    assert len(p.sources) == 4 and p.token == "zhenya"
    assert [e.index for e in p.emotions] == [1, 2, 10]
    assert list(p.numbers().values()) == [1, 2, 3]
    assert all(e.portrait.source == e.full.source for e in p.emotions)
    p.original_indices = True
    assert any(i.message == "Index gaps" for i in structure(p))
    p.emotions[0].index = 2
    assert any(i.level == "Error" for i in structure(p))
    p.emotions[0].enabled = False
    assert list(p.numbers().values()) == [2, 10]


@pytest.mark.parametrize(
    "value", ["../outside.png", "C:/outside.png", "/outside.png", r"safe\..\outside.png", "symlink.png"]
)
def test_archive(value, tmp_path):
    src = tmp_path / "test.zip"
    with zipfile.ZipFile(src, "w") as z:
        info = zipfile.ZipInfo(value)
        if value == "symlink.png":
            info.external_attr = stat.S_IFLNK << 16
        z.writestr(info, b"bad")
    with pytest.raises(ValueError):
        extract(src, tmp_path / "unpacked")
    assert not (tmp_path / "outside.png").exists()


def test_zip_in_nested_folder(tmp_path):
    p = tmp_path / "ct_sprite_1.png"
    Image.new("RGBA", (30, 60), "red").save(p)
    z = tmp_path / "упаковка.zip"
    with zipfile.ZipFile(z, "w") as out:
        for i in [3, 20, 1]:
            out.write(p, f"вложение/далее/материалы/герой/ct_sprite_{i}.png")
        out.write(p, "вложение/далее/материалы/герой/неизвестно.png")
    found = scan(z, tmp_path)
    assert len(found) == 1
    bank = tmp_path / "bank"
    q = import_character(found[0], bank)
    assert len(q.sources) == 4
    q.emotions[0].portrait.edited = True
    q.emotions[0].portrait.t.x = 70
    q.assets["greeting_new"].enabled = False
    q.groups["portrait"]["top"] = 11
    auto_port(q, bank)
    assert not q.assets["greeting_new"].enabled
    assert q.groups["portrait"]["top"] == 11 and q.emotions[0].portrait.t.x == 70
    q.emotions[0].enabled = False
    result = export(q, bank, tmp_path)
    gallery = result / MAX["root"] / q.token / "emoji"
    assert sorted(f.name for f in gallery.iterdir()) == ["1.png", "1_m.png", "2.png", "2_m.png"]
    assert not list(result.rglob("greeting_new.png"))
    (result / "notes.txt").write_text("prior pack")
    export(q, bank, tmp_path, overwrite=True)
    assert not (result / "notes.txt").exists()
    assert next((tmp_path / ".mps-backups").rglob("notes.txt")).read_text() == "prior pack"
