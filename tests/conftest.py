import os
from pathlib import Path

import pytest
from PIL import Image

from max_pump_sprite_studio.features.porting.importer import scan

os.environ["QT_QPA_PLATFORM"] = "offscreen"


@pytest.fixture
def png():
    def create(path, color="green", size=(8, 16)):
        path.parent.mkdir(parents=True, exist_ok=True)
        im = Image.new("RGBA", size, color)
        im.putpixel((0, 0), (255, 0, 66, 100))
        im.save(path)
        return path

    return create


@pytest.fixture(scope="session")
def refs(tmp_path_factory):
    path = Path(os.environ.get("MPS_REFERENCE", Path(__file__).resolve().parents[2] / "pRoJJect.rar"))
    if not path.exists():
        pytest.skip("Set MPS_REFERENCE")
    cases = scan(path, tmp_path_factory.mktemp("rar"))
    assert len(cases) == 3
    return {c.root.name: c for c in cases}
