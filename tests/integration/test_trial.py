import io
import json
import zipfile

import pytest
from PIL import Image

from max_pump_sprite_studio.core.models import MAX
from max_pump_sprite_studio.features.exporting.exporter import export
from max_pump_sprite_studio.features.porting.importer import import_character, scan


def test_trial_after_auto_port(tmp_path):
    source = tmp_path / "trial"
    source.mkdir()
    for i in (1, 2, 4):
        image = Image.new("RGBA", (1300, 2048))
        image.paste("green", (300, 100, 800, 1900))
        image.putpixel((0, 0), (255, 255, 255, 15))
        image.putpixel((250, 80), (255, 255, 255, 16))
        image.save(source / f"ct_sprite_{i}.png")
    bank = tmp_path / "bank"
    project = import_character(scan(source, tmp_path)[0], bank)
    project.original_indices = True
    project.emotions[1].enabled = False
    project.emotions[2].full.t.x = 40
    project.groups["full"]["y"] = 10
    folder = export(project, bank, tmp_path)
    root = folder / MAX["root"] / project.token
    assert not (root / "emoji/2.png").exists()
    with zipfile.ZipFile(export(project, bank, tmp_path, "zip")) as archive:
        for path in root.rglob("*.png"):
            data = archive.read(path.relative_to(tmp_path).as_posix())
            assert data == path.read_bytes()
            with Image.open(io.BytesIO(data)) as png:
                field = png.text.get("MAX-PUMP-Trial")
            if path.name in ("1.png", "4.png"):
                dx = 40 if path.name == "4.png" else 0
                assert field == f"1 {250 + dx} 90 {800 + dx} 1910"
                # The server reads a bounded prefix, without decoding IDAT.
                assert data[37:41] == b"tEXt" and field.encode() in data[:96]
            else:
                assert field is None

    # A MAX-PUMP reimport must recompute metadata after manual changes.
    native = import_character(scan(folder, tmp_path)[0], bank)
    native.emotions[0].full.t.y = 25
    native.token = "reexport"
    new = export(native, bank, tmp_path)
    with Image.open(new / MAX["root"] / native.token / "emoji/1.png") as png:
        assert png.text["MAX-PUMP-Trial"] == "1 250 115 800 1935"

    target = tmp_path / "trial_profiles.json"
    other = [3, 0, 0, 1, 1]
    target.write_text(json.dumps({"other": other, project.token: other}), encoding="utf8")
    with pytest.raises(FileExistsError):
        export(project, bank, tmp_path, "trial")
    assert export(project, bank, tmp_path, "trial", True) == target
    assert json.loads(target.read_text(encoding="utf8")) == {
        "other": other,
        project.token: [2, 0.192308, 0.043945, 0.646154, 0.932617],
    }

    target.write_bytes(b"broken")
    with pytest.raises(ValueError):
        export(project, bank, tmp_path, "trial", True)
    assert target.read_bytes() == b"broken"
