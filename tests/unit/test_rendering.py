from max_pump_sprite_studio.core.models import Asset, Project
from max_pump_sprite_studio.features.exporting.validator import structure, validate
from max_pump_sprite_studio.features.porting.importer import ingest
from max_pump_sprite_studio.features.porting.sprite_mapper import add_pair, auto_port
from max_pump_sprite_studio.features.rendering.render_engine import render


def test_images(tmp_path, png):
    bank = tmp_path
    p = Project()
    s = ingest(p, bank, png(bank / "a.png"))
    e = add_pair(p, s)
    auto_port(p, bank)
    a = render(p, bank, "full").image
    b = render(p, bank, "portrait").image
    assert a.size == (1300, 2048) and b.size == (400, 560)
    assert a.getchannel("A").getextrema() == (0, 255)
    logo = render(p, bank, "logo").image.tobytes()
    p.groups["portrait"]["top"] += 4
    assert render(p, bank, "logo").image.tobytes() == logo
    e.portrait.t.x += 100
    assert render(p, bank, "portrait").image.tobytes() != b.tobytes()
    assert render(p, bank, "full").image.tobytes() == a.tobytes()
    white = render(p, bank, "white").image
    assert white.getchannel("A").tobytes() == a.getchannel("A").tobytes()
    assert white.convert("RGB").getextrema() == ((255, 255),) * 3
    assert render(p, bank, "select").image.getpixel((44, 44))[0] > 100
    p.assets["logo"].t.x = 1000
    assert render(p, bank, "select").image.getpixel((44, 44))[-1] == 165
    p.assets["pixel"] = Asset(s)
    assert set(render(p, bank, "pixel").image.get_flattened_data()) <= {
        (0, 0, 0, 0),
        (255, 0, 66, 100),
        (0, 128, 0, 255),
    }
    e.full.t.x = 5000
    assert any(i.level == "Error" for i in validate(p, bank))
    e.full.source = ""
    assert any(i.message == "Incomplete pair" for i in structure(p))
