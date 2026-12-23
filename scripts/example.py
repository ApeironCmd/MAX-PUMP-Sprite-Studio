"""Make the local, editable QA example. Does not export a game addon."""

import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from PIL import Image, ImageDraw

from max_pump_sprite_studio.core.models import SPECIAL
from max_pump_sprite_studio.features.porting.importer import import_character, scan
from max_pump_sprite_studio.features.rendering.render_engine import render
from max_pump_sprite_studio.infrastructure.storage.project_manager import save

with tempfile.TemporaryDirectory() as work:
    bank = Path(work)
    case = next(c for c in scan(Path("references/pRoJJect"), bank) if c.kind == "Shinri Trial")
    p = import_character(case, bank)
    p.name = "Femme Soule"
    p.addon["title"] = "Femme Soule FOR MAX-PUMP"
    folder = Path("examples")
    folder.mkdir(exist_ok=True)
    file = folder / "Femme Soule.mpsproject"
    if not file.exists():
        save(p, bank, file)
    view = Image.new("RGB", (1080, 720), "#383642")
    draw = ImageDraw.Draw(view)
    for i, k in enumerate(["full", "portrait", *SPECIAL]):
        x = i % 5 * 216
        y = i // 5 * 240
        draw.text((x + 10, y + 200), k)
        if not p.asset(k).source and not p.asset(k).link:
            continue
        im = render(p, bank, k).image
        im.thumbnail((210, 184))
        view.paste(im, (x + (216 - im.width) // 2, y + 184 - im.height), im)
    Path("qa").mkdir(exist_ok=True)
    view.save("qa/example.png")
