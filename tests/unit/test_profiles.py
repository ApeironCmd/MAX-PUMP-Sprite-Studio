import json

import pytest

from max_pump_sprite_studio.config import ROOT, profile
from max_pump_sprite_studio.core.exceptions import ProjectFormatError
from max_pump_sprite_studio.core.models import Project


def test_bundled_profiles():
    assert profile("max_pump")["sizes"]["portrait"] == [400, 560]
    assert profile("shinri_trial")["mapping"]["pixel"] == "pixel_sprite.png"
    for filename in ("studio.ico", "studio.svg", "dark.qss", "up.svg", "down.svg"):
        assert (ROOT / "assets" / filename).stat().st_size


def test_legacy_and_future_schema():
    data = json.loads(Project().dump())
    del data["frame_top"]
    assert Project.load(json.dumps(data)).frame_top == data["groups"]["portrait"]["top"]
    data["version"] = 999
    with pytest.raises(ProjectFormatError):
        Project.load(json.dumps(data))
