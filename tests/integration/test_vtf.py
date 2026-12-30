import struct
import zipfile

import pytest
from PIL import Image
from PySide6.QtWidgets import QMessageBox

from max_pump_sprite_studio.core.models import MAX
from max_pump_sprite_studio.features.exporting.exporter import export
from max_pump_sprite_studio.features.porting.importer import (
    import_character,
    open_bitmap,
    scan,
    selected_shinri,
)
from max_pump_sprite_studio.features.porting.sprite_mapper import auto_port, choose_main
from max_pump_sprite_studio.infrastructure.storage.project_manager import open_project, save
from max_pump_sprite_studio.interfaces.gui.dialogs import Choose, Report
from max_pump_sprite_studio.interfaces.gui.gallery import thumbnail
from max_pump_sprite_studio.main import Window, application


def texture(fmt=15, *, minor=2, width=4, frames=1, flags=0, depth=1):
    """Red top mip, black lower mip and a DXT1 thumbnail. No private assets."""
    header = bytearray(80 if minor < 3 else 96)
    struct.pack_into("<4sIIIHHIH", header, 0, b"VTF\0", 7, minor, len(header), width, 4, flags, frames)
    struct.pack_into("<iBiBBH", header, 52, fmt, 2, 13, 4, 4, depth)
    if minor >= 3:
        struct.pack_into("<I", header, 68, 2)
        struct.pack_into("<IIII", header, 80, 1, 96, 0x30, 112)
        header += bytes(8)
    color = struct.pack("<HHI", 0xF800, 0, 0)
    if fmt in (0, 12):
        pixel = b"\xff\0\0\x80" if fmt == 0 else b"\0\0\xff\x80"
        return header + bytes(8 + 16) + pixel * 16
    alpha = {14: b"\x88" * 8, 15: b"\x80\xff" + bytes(6)}.get(fmt, b"")
    return header + bytes(8 + len(alpha) + 8) + alpha + color


@pytest.mark.parametrize("minor", [0, 2, 5])
@pytest.mark.parametrize("fmt,alpha", [(0, 128), (12, 128), (13, 255), (14, 136), (15, 128), (20, 255)])
def test_full_resolution_and_alpha(tmp_path, fmt, alpha, minor):
    f = tmp_path / "source.VTF"
    f.write_bytes(texture(fmt, minor=minor) + b"trailing metadata")
    im = open_bitmap(f)
    assert im.size == (4, 4) and im.mode == "RGBA"
    assert im.tobytes() == bytes([255, 0, 0, alpha]) * 16


@pytest.mark.parametrize(
    "bad",
    [
        b"VTF",
        bytes(100),
        texture()[:-1],
        texture(999),
        texture(width=0),
        texture(depth=2),
        texture(frames=2),
        texture(flags=0x4000),
        texture(minor=5)[:88] + bytes(8) + texture(),
    ],
)
def test_invalid_vtf_names_the_file(tmp_path, bad):
    f = tmp_path / "broken.vtf"
    f.write_bytes(bad)
    with pytest.raises(ValueError, match="broken.vtf"):
        open_bitmap(f)


def test_legacy_pack(tmp_path):
    src = tmp_path / "Старый формат.zip"
    base = "materials/dro/sprites/test/"
    with zipfile.ZipFile(src, "w") as archive:
        archive.writestr("addon.json", '{"title":"Имя"}')
        archive.writestr("materials/wall.vtf", b"unrelated")
        for stem in (
            "ct_sprite_10",
            "ct_sprite_2",
            "CT_SPRITEICO_2",
            "ct_spriteico_5",
            "ct_argue",
            "vote_ico",
            "vote_sprite",
            "sprite_white",
            "pixel_sprite",
            "dead",
            "run_2",
            "hud_ico",
            "pixel_ico",
            "ct_hud_ico",
        ):
            archive.writestr(base + stem + ".VTF", texture())
    (case,) = scan(src, tmp_path)
    assert case.kind == "Shinri Trial" and case.formats == ["VTF"]
    assert case.cover.stem == "ct_sprite_2" and not thumbnail(case.cover).isNull()
    bank = tmp_path / "bank"
    p = import_character(case, bank)
    assert p.token == "test" and p.addon["title"] == "Имя" and len(p.sources) == 14
    assert [e.index for e in p.emotions] == [2, 10]
    first, second = p.emotions
    assert p.sources[first.portrait.source] == "CT_SPRITEICO_2.VTF"
    assert first.portrait.t.mode == "fit"
    assert second.portrait.source == second.full.source and second.portrait.t.mode == "frame"
    for k, stem in {
        "argue": "ct_argue",
        "logo": "vote_ico",
        "splash": "vote_sprite",
        "greeting_splash": "vote_sprite",
        "pixel": "pixel_sprite",
        "run_2": "run_2",
        "dead": "dead",
        "white": "sprite_white",
        "hud": "ct_sprite_2",
    }.items():
        assert p.sources[p.assets[k].source] == stem + ".VTF"
    assert p.assets["select"].link == "logo"
    assert p.assets["run_1"].placeholder and not p.assets["run_2"].placeholder
    before = p.dump()
    assert auto_port(p, bank, overwrite=True).dump() == before
    first.portrait.t.x = 3
    first.portrait.edited = True
    choose_main(p, second.id)
    assert auto_port(p, bank).emotions[0].portrait.t.x == 3
    assert p.sources[p.assets["logo"].source] == "vote_ico.VTF"
    project = tmp_path / "test.mpsproject"
    save(p, bank, project)
    copy = tmp_path / "copy"
    q = open_project(project, copy)
    assert q.dump() == p.dump()
    out = export(q, copy, tmp_path)
    assert len(list(out.rglob("*.png"))) == 16 and not list(out.rglob("*.vtf"))
    with Image.open(out / MAX["root"] / "test/emoji/1_m.png") as im:
        assert im.size == (400, 560) and im.getpixel((200, 280))[3] == 128


def test_mixed_selection_and_folder(tmp_path, png):
    folder = tmp_path / "hero"
    png(folder / "ct_sprite_1.png")
    png(folder / "ct_objection.png")
    (folder / "CT_SPRITE_1.VTF").write_bytes(b"shadowed")
    (folder / "ct_spriteico_1.vtf").write_bytes(texture())
    (folder / "ct_argue.vtf").write_bytes(texture())
    (case,) = scan(folder, tmp_path)
    assert case == selected_shinri(list(folder.iterdir()))
    assert case.formats == ["PNG", "VTF"]
    p = import_character(case, tmp_path / "bank")
    (e,) = p.emotions
    assert p.sources[e.full.source] == "ct_sprite_1.png"
    assert p.sources[e.portrait.source] == "ct_spriteico_1.vtf"
    assert p.sources[p.assets["argue"].source] == "ct_objection.png"
    assert p.assets["white"].link == "hud"


def test_legacy_import_in_editor(tmp_path, monkeypatch):
    app = application()
    window = Window(tmp_path / "settings")
    folder = tmp_path / "hero"
    folder.mkdir()
    for name in ("ct_sprite_1.vtf", "ct_spriteico_1.vtf", "vote_ico.vtf"):
        (folder / name).write_bytes(texture())
    reports = []
    monkeypatch.setattr(Report, "exec", lambda self: reports.append(self) or 0)
    monkeypatch.setattr(QMessageBox, "warning", lambda *args: pytest.fail(str(args[-1])))
    try:
        dialog = Choose(window, scan(folder, tmp_path))
        assert "3 VTF" in dialog.list.currentIndex().data()
        window.import_path(folder, "Shinri Trial")
        window.dirty = False
        window.png_project(list(folder.iterdir()))
        assert len(reports) == 2
        (e,) = window.p.emotions
        assert window.p.sources[e.portrait.source] == "ct_spriteico_1.vtf"
    finally:
        window.dirty = False
        window.close()
        app.processEvents()
