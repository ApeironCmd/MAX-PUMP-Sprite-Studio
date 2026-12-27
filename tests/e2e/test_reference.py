import pytest
from PIL import Image

from max_pump_sprite_studio.core.models import MAX
from max_pump_sprite_studio.features.exporting.exporter import export
from max_pump_sprite_studio.features.porting.importer import import_character


@pytest.mark.parametrize("name,n,count", [("femme soule", 18, 48), ("akane", 27, 66), ("buki", 7, 26)])
def test_reference(refs, tmp_path, name, n, count):
    bank = tmp_path / "bank"
    p = import_character(refs[name], bank)
    assert len(p.emotions) == n
    if name == "femme soule":
        for key in ("run_1", "run_2"):
            assert p.assets[key].placeholder and p.assets[key].source == p.assets["pixel"].source
    out = export(p, bank, tmp_path)
    files = list(out.rglob("*.png"))
    assert len(files) == count
    assert len(list(out.rglob("emoji/*_m.png"))) == n
    assert len(list(out.rglob("*.*"))) == count + 1
    if name == "femme soule":
        folder = out / MAX["root"] / p.token
        for key in ("run_1", "run_2"):
            assert (folder / f"{key}.png").read_bytes() == (folder / "pixel.png").read_bytes()
    for rel, key, eid, a in p.outputs():
        with Image.open(out / MAX["root"] / p.token / rel) as im:
            assert im.mode == "RGBA" and im.size == tuple(MAX["sizes"][key]) and im.getbbox()
            if name != "femme soule":
                with Image.open(bank / a.source) as original:
                    assert original.tobytes() == im.tobytes()
