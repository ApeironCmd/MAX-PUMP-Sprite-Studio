"""Source-space editing with a zoomable, pannable viewport."""

from math import floor

from PIL import ImageDraw
from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtGui import QColor, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QSizePolicy, QWidget

from max_pump_sprite_studio.features.rendering.layers import (
    bounds,
    color_mask,
    draw_mark,
    move,
    soft_stroke,
)
from max_pump_sprite_studio.interfaces.gui.common import qimage


class Grid(QWidget):
    def __init__(self, editor):
        super().__init__()
        self.d = editor
        self.setMinimumSize(220, 200)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setMouseTracking(True)
        self.setCursor(Qt.CrossCursor)
        self.start = self.pan = self.selection = None
        self.area = QRect()
        self.offset = QPoint()
        self.zoom = 0
        self.tile = QPixmap(24, 24)
        self.tile.fill(QColor("#303942"))
        with QPainter(self.tile) as p:
            for n in (0, 12):
                p.fillRect(n, n, 12, 12, QColor("#404952"))

    def set_zoom(self, scale=0):
        self.zoom = scale
        self.offset = QPoint()
        self.update()

    def wheelEvent(self, event):
        if not event.angleDelta().y():
            return
        scale = max(0.02, min(64, self.step * (1.25 if event.angleDelta().y() > 0 else 0.8)))
        pos = event.position().toPoint() - self.rect().center()
        self.offset = pos - (pos - self.offset) * (scale / self.step)
        self.zoom = scale
        self.update()

    def paintEvent(self, event):
        d = self.d
        w, h = d.current().size
        fit = min(self.width() / w, self.height() / h)
        self.step = self.zoom or (max(1, floor(fit)) if d.pixel else fit)
        u, v = max(1, round(w * self.step)), max(1, round(h * self.step))
        self.area = QRect((self.width() - u) // 2, (self.height() - v) // 2, u, v).translated(self.offset)
        d.zoom_label.setText(f"{self.step * 100:.0f}%")
        with QPainter(self) as p:
            p.fillRect(self.rect(), QColor("#0d141c"))
            p.setClipRect(self.area)
            p.drawTiledPixmap(self.rect(), self.tile)
            if d.pixel and d.onion.isChecked():
                p.setOpacity(0.32)
                p.drawImage(self.area, qimage(d.flatten((d.idx - 1) % 3)))
                p.setOpacity(1)
            p.setRenderHint(QPainter.SmoothPixmapTransform, not d.pixel and self.step < 1)
            p.drawImage(self.area, qimage(d.flatten()))
            p.translate(self.area.topLeft())
            if d.lines.isChecked() and self.step >= 4:
                p.setPen(QPen(QColor(10, 10, 20, 52), 1))
                for i in range(w):
                    x = round(i * u / w)
                    p.drawLine(x, 0, x, v)
                for j in range(h):
                    y = round(j * v / h)
                    p.drawLine(0, y, u, y)
            if self.selection:
                x, y, r, b = self.selection
                box = QRect(
                    round(x * u / w), round(y * v / h), round((r - x) * u / w), round((b - y) * v / h)
                )
                p.setPen(QPen(Qt.black, 2))
                p.drawRect(box)
                p.setPen(QPen(QColor("#5ad7ff"), 1, Qt.DashLine))
                p.drawRect(box)

    def point(self, e):
        pos = e.position().toPoint() - self.area.topLeft()
        w, h = self.d.current().size
        return (
            max(0, min(w - 1, pos.x() * w // self.area.width())),
            max(0, min(h - 1, pos.y() * h // self.area.height())),
        )

    def mousePressEvent(self, e):
        if e.button() == Qt.MiddleButton:
            self.pan = e.position().toPoint() - self.offset
            return
        if not self.area.contains(e.position().toPoint()) or self.start is not None:
            return
        d = self.d
        pt = self.point(e)
        kind = "eraser" if e.button() == Qt.RightButton else d.tool_name
        if kind == "picker" or e.modifiers() & Qt.AltModifier:
            d.set_color(d.flatten().getpixel(pt))
            return
        if kind == "select":
            self.selection = bounds(pt, pt)
        elif not d.writable():
            return
        elif kind == "text":
            d.text_layer(pt)
            return
        elif kind in ("flood", "replace", "remove"):
            if self.selection and not self.inside(pt):
                return

            def fill(im):
                x, y, _, _ = self.selection or (0, 0, 0, 0)
                pos = (pt[0] - x, pt[1] - y)
                if kind == "flood":
                    ImageDraw.floodfill(im, pos, d.color, thresh=d.tolerance.value())
                else:
                    mask = color_mask(im, im.getpixel(pos), d.tolerance.value())
                    im.paste(d.color if kind == "replace" else (0, 0, 0, 0), mask=mask)
                return im

            d.apply_pixels(fill)
            return
        else:
            d.push()
        self.kind = kind
        self.start = self.last = pt
        self.original = d.current()
        self.scratch = self.original.copy() if kind in ("pencil", "eraser", "brush") else None
        self.mouseMoveEvent(e)

    def inside(self, pt):
        x, y, r, b = self.selection
        return x <= pt[0] < r and y <= pt[1] < b

    def mouseMoveEvent(self, e):
        if self.pan is not None:
            self.offset = e.position().toPoint() - self.pan
            self.update()
            return
        if self.area.isEmpty():
            return
        d = self.d
        pt = self.point(e)
        d.coords.setText(f"X {pt[0]}   Y {pt[1]}")
        if self.start is None:
            return
        if self.kind == "select":
            self.selection = bounds(self.start, pt)
            x, y, r, b = self.selection
            d.coords.setText(f"{r - x} × {b - y} px")
        else:
            if self.kind == "move":
                im = move(self.original, pt[0] - self.start[0], pt[1] - self.start[1], self.selection)
            else:
                im = self.scratch if self.scratch is not None else self.original.copy()
                if self.kind == "brush":
                    soft_stroke(im, self.last, pt, d.color, d.width_px.value(), d.mirror.isChecked())
                else:
                    draw_mark(
                        im,
                        self.kind,
                        self.last if self.scratch is not None else self.start,
                        pt,
                        d.color,
                        d.width_px.value(),
                        d.filled.isChecked(),
                        d.mirror.isChecked(),
                    )
                if self.selection:
                    clipped = self.original.copy()
                    clipped.paste(im.crop(self.selection), self.selection)
                    im = clipped
            d.replace_pixels(im)
        self.last = pt
        self.update()

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.MiddleButton:
            self.pan = None
        elif self.start is not None:
            if self.point(e) != self.last:
                self.mouseMoveEvent(e)
            if self.kind == "move":
                self.selection = None
            self.original = self.scratch = self.start = None
            self.update()
