import json

import pytest
from PIL import Image

from max_pump_sprite_studio.core.models import Asset, LayerInfo, Project
from max_pump_sprite_studio.features.porting.importer import ingest
from max_pump_sprite_studio.features.rendering.layers import (
    Layer,
    adjust,
    color_mask,
    composite,
    draw_mark,
    load_layers,
    move,
    sheet_cells,
    store_layers,
)
from max_pump_sprite_studio.features.rendering.render_engine import render
from max_pump_sprite_studio.infrastructure.storage.project_manager import open_project, save


def test_stack_roundtrip(tmp_path):
    p = Project()
    assert "stacks" not in json.loads(p.dump())
    base = Layer(Image.new("RGBA", (128, 128), "red"), LayerInfo("", "Base", locked=True))
    blue = Layer(Image.new("RGBA", (128, 128), "blue"), LayerInfo("", "Свет", opacity=50))
    layers = [base, blue, base.settings(visible=False)]
    sid = store_layers(p, tmp_path, layers, "pixel.png")
    p.assets["pixel"] = Asset(sid)
    assert render(p, tmp_path, "pixel").image.getpixel((1, 1)) == (127, 0, 128, 255)
    save(p, tmp_path, tmp_path / "p")
    bank = tmp_path / "copy"
    q = open_project(tmp_path / "p", bank)
    stack = load_layers(q, bank, "pixel")
    assert q.version == 2 and q.dump() == p.dump()
    assert [v.info for v in stack] == p.stacks[sid]
    assert composite(stack).tobytes() == render(q, bank, "pixel").image.tobytes()
    assert composite([base, blue.settings(blend="multiply", opacity=100)]).getpixel((0, 0)) == (
        0,
        0,
        0,
        255,
    )
    for field, value in (("opacity", 101), ("key", "../x"), ("key", sid), ("blend", "unknown")):
        data = json.loads(p.dump())
        data["stacks"][sid][0][field] = value
        with pytest.raises(ValueError):
            Project.load(json.dumps(data))


def test_tools_and_sheet():
    im = Image.new("RGBA", (12, 6))
    ink = (250, 10, 20, 110)
    draw_mark(im, "rectangle", (3, 4), (1, 1), ink, 1, True, True)
    assert color_mask(im, ink, 0).getbbox() == (1, 1, 11, 5)
    assert move(im, -2, 0, (1, 1, 4, 5)).getpixel((0, 1)) == ink
    assert adjust(im, invert=True).getpixel((1, 1)) == (5, 245, 235, 110)
    assert adjust(im, blur=2).mode == "RGBA"
    left, right = sheet_cells(im, 2, 1, 0, 2)
    assert left.size == right.size == (6, 6)
    with pytest.raises(ValueError):
        list(sheet_cells(im, 5, 1, 0, 2))


@pytest.mark.parametrize("ext", ["jpg", "tiff", "bmp", "webp", "gif"])
def test_bitmap(tmp_path, ext):
    path = tmp_path / f"image.{ext}"
    Image.new("RGB", (37, 21), "blue").save(path)
    p = Project()
    sid = ingest(p, tmp_path, path)
    with Image.open(tmp_path / sid) as im:
        assert im.format == "PNG" and im.mode == "RGBA" and im.size == (37, 21)
