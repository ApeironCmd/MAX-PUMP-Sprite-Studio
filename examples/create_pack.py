"""Generate a small, original PNG fixture using only geometric shapes."""

import argparse
from pathlib import Path

from PIL import Image, ImageDraw


def create(root: Path):
    folder = root / "materials" / "dro" / "sprites" / "examples" / "Orbit"
    folder.mkdir(parents=True, exist_ok=False)
    for n, y in ((1, 60), (2, 52), (10, 44)):
        image = Image.new("RGBA", (192, 384))
        pen = ImageDraw.Draw(image)
        pen.rounded_rectangle((47, 103, 145, 339), radius=38, fill="#6454cc")
        pen.ellipse((50, 17, 142, 109), fill="#8ce9e7")
        pen.rounded_rectangle((60, 44, 132, 79), radius=15, fill="#151c39")
        for x in (80, 112):
            pen.ellipse((x - 5, y - 4, x + 5, y + 5), fill="#ffcc72")
        pen.polygon([(96, 145), (116, 165), (96, 185), (76, 165)], fill="#ffcc72")
        image.save(folder / f"ct_sprite_{n}.png")
    print(folder.resolve())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", nargs="?", type=Path, default=Path("qa/orbit"))
    create(parser.parse_args().folder)
