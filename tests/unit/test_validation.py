import pytest
from PIL import Image

from max_pump_sprite_studio.core.models import Asset, Project
from max_pump_sprite_studio.features.exporting.exporter import export
from max_pump_sprite_studio.features.exporting.validator import validate


@pytest.mark.parametrize(
    "value", ["", ".", "..", "../escape", "a/b", r"a\b", "x:", "CON", "com1.txt", "abc. ", "Z:\\bad"]
)
def test_paths(value, tmp_path):
    with pytest.raises(ValueError):
        export(Project(token=value), tmp_path, tmp_path)


def test_empty_and_missing(tmp_path):
    p = Project()
    sid = "a" * 32
    p.sources[sid] = "x.png"
    p.assets["logo"] = Asset(sid)
    Image.new("RGBA", (10, 10)).save(tmp_path / sid, format="PNG")
    assert any(i.level == "Error" for i in validate(p, tmp_path))
    (tmp_path / sid).unlink()
    assert any(i.level == "Error" for i in validate(p, tmp_path))
