"""Compile the application's SVG mark into a multi-resolution Windows icon."""

import struct
from pathlib import Path

from PySide6.QtCore import QBuffer, QIODevice, Qt
from PySide6.QtGui import QImage, QPainter
from PySide6.QtSvg import QSvgRenderer


def main():
    assets = Path(__file__).resolve().parents[1] / "src/max_pump_sprite_studio/assets"
    renderer = QSvgRenderer(str(assets / "studio.svg"))
    if not renderer.isValid():
        raise ValueError("Invalid studio.svg")
    sizes = [16, 20, 24, 32, 40, 48, 64, 128, 256]
    entries = bytearray(struct.pack("<HHH", 0, 1, len(sizes)))
    offset = 6 + 16 * len(sizes)
    payload = bytearray()
    for size in sizes:
        image = QImage(size, size, QImage.Format_ARGB32)
        image.fill(Qt.transparent)
        with QPainter(image) as painter:
            renderer.render(painter)
        buf = QBuffer()
        buf.open(QIODevice.WriteOnly)
        if not image.save(buf, "PNG"):
            raise OSError("Icon encoding failed")
        # A zero width/height in the ICO directory denotes 256 pixels.
        entries.extend(struct.pack("<BBBBHHII", size % 256, size % 256, 0, 0, 1, 32, buf.size(), offset))
        payload.extend(buf.data())
        offset += buf.size()
    (assets / "studio.ico").write_bytes(entries + payload)


if __name__ == "__main__":
    main()
