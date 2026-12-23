import csv
import re
from pathlib import Path

from PIL import Image, ImageDraw

base = Path("references")
panels = []
with (base / "measurements.csv").open("w", newline="", encoding="utf-8-sig") as file:
    w = csv.writer(file)
    w.writerow(["path", "mode", "W", "H", "alpha_min", "alpha_max", "left", "top", "right", "bottom"])
    for p in sorted((base / "pRoJJect").rglob("*.png")):
        im = Image.open(p)
        mode = im.mode
        im = im.convert("RGBA")
        a = im.getchannel("A")
        box = a.getbbox()
        w.writerow([p.relative_to(base), mode, *im.size, *a.getextrema(), *(box or [])])
        char = p.parent if p.parent.name != "emoji" else p.parent.parent
        if re.search(r"\d", p.stem) and p.stem not in [
            "1",
            "1_m",
            "2",
            "2_m",
            "ct_sprite_1",
            "ct_sprite_2",
            "run_1",
            "run_2",
        ]:
            continue
        print(char.name, p.stem, mode, im.size, box)
        panel = Image.new("RGB", (152, 180), "#656572")
        im.thumbnail((150, 150))
        panel.paste(im, ((152 - im.width) // 2, 150 - im.height), im)
        ImageDraw.Draw(panel).text((3, 154), char.name[:4] + " " + p.stem)
        panels.append(panel)
sheet = Image.new("RGB", (152 * 8, 180 * ((len(panels) + 7) // 8)))
for i, panel in enumerate(panels):
    sheet.paste(panel, (152 * (i % 8), 180 * (i // 8)))
sheet.save(base / "inventory.png")
