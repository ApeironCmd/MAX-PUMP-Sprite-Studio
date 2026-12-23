from copy import deepcopy

from PIL import Image
from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QBrush, QColor, QImage, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QSizePolicy, QWidget

from max_pump_sprite_studio.core.models import MAX, PARTS, PIXEL
from max_pump_sprite_studio.features.rendering.render_engine import render
from max_pump_sprite_studio.interfaces.gui.common import background, button, label, qimage, row, tr

SMALL_IMAGE = 256


class Canvas(QWidget):
    moved = Signal(int, int)
    zoomed = Signal(float)
    ready = Signal(object)

    def __init__(self):
        super().__init__()
        self.setMinimumSize(180, 120)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.zoom = 1.0
        self.bg = 0
        self.guides = False
        self.pixel = False
        self.absolute = False
        self.small = False
        self.small_preset = 2
        self.scale_buttons = {}
        self.image = self.ghost = self.box = None
        self._scaled = {}
        self.message = ""
        self.size_hint = (400, 560)
        self.origin = None
        self.delta = QPointF()
        self.pan = QPointF()
        self.queue = None
        self.busy = False
        self.ticket = 0
        self.timer = QTimer(self, singleShot=True, interval=35)
        self.timer.timeout.connect(self.process)
        tile = QPixmap(24, 24)
        tile.fill(QColor("#303942"))
        qp = QPainter(tile)
        for i in (0, 12):
            qp.fillRect(i, i, 12, 12, QColor("#39424b"))
        qp.end()
        self.texture = QBrush(tile)

    def request(self, p, bank, k, eid="", onion="", source=None):
        self.ticket += 1
        size = tuple(MAX["sizes"][k])
        if self.size_hint != size and not source:
            # Never stretch the previous frame into a new asset's aspect ratio.
            self.image = self.ghost = self.box = None
            self.size_hint = size
            self.update()
        self.pixel = k in PIXEL
        # Snapshot mutable fields before a worker touches them.
        snap = deepcopy(p, {id(p.sources): p.sources, id(p.emotions): []})
        if k in PARTS and not source:
            snap.emotions = [deepcopy(e) for e in p.emotions if e.id in (eid, onion, p.main)]

        def work():
            if source:
                with Image.open(bank / source) as im:
                    return (qimage(im), None, None)
            result = render(snap, bank, k, eid)
            ghost = None
            if onion:
                try:
                    ghost = qimage(
                        render(snap, bank, k if k in PARTS else onion, onion if k in PARTS else "").image
                    )
                except (ValueError, OSError, AttributeError):
                    pass
            return qimage(result.image), ghost, result

        self.queue = (self.ticket, work)
        self.timer.start()

    def process(self):
        if self.busy or not self.queue:
            return
        seq, work = self.queue
        self.queue = None
        self.busy = True

        def display(result):
            self.busy = False
            try:
                if seq == self.ticket:
                    if isinstance(result, Exception):
                        self.image = self.box = self.ghost = None
                        self.message = str(result)[:140]
                        self.set_small(False)
                        self.ready.emit(None)
                    else:
                        self.image, self.ghost, info = result
                        self.message = ""
                        self.box = info.box if info else None
                        self.size_hint = (self.image.width(), self.image.height())
                        self.set_small(not self.pixel and max(self.size_hint) <= SMALL_IMAGE)
                        self.ready.emit(info)
                    self.delta = QPointF()
                    self.update()
                if self.queue:
                    self.process()
            except RuntimeError:
                pass

        background(work, display)

    def small_controls(self, show_size=False):
        size = label("", "sub")
        for preset, text in ((1, "1:1"), (2, "2×"), ("fit", tr("Fit"))):
            b = button(text, lambda preset=preset: self.scale_icon(preset), style="part")
            b.setCheckable(True)
            self.scale_buttons[preset] = b
        controls = row(size, *self.scale_buttons.values(), gap=4)
        controls.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)
        controls.hide()

        def refresh():
            controls.setVisible(self.small)
            size.setVisible(show_size)
            if show_size:
                w, h = self.size_hint
                size.setText(f"{w} × {h} px   ")

        self.ready.connect(refresh)
        return controls

    def set_scale_preset(self, preset):
        self.small_preset = preset
        for key, b in self.scale_buttons.items():
            b.setChecked(key == preset)

    def set_small(self, small):
        if small != self.small:
            self.small = small
            self.pan = QPointF()
            if small:
                self.scale_icon(2 if self.fit_scale() * self.devicePixelRatioF() >= 2 else "fit")
            else:
                self.zoom = 1
                self.zoomed.emit(self.zoom)
        elif small and self.small_preset:
            self.scale_icon(self.small_preset, recenter=False)

    def scale_icon(self, preset, recenter=True):
        if not self.small:
            return
        self.set_scale_preset(preset)
        if recenter:
            self.pan = QPointF()
        fit = self.fit_scale() * self.devicePixelRatioF()
        self.zoom = max(0.1, min(16, fit)) if preset == "fit" else preset
        self.zoomed.emit(self.zoom)
        self.update()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.small and self.small_preset:
            self.scale_icon(self.small_preset, recenter=False)

    def fit_scale(self):
        w, h = self.size_hint
        return min((self.width() - 44) / w, (self.height() - 36) / h)

    def area(self):
        w, h = self.size_hint
        if self.small:
            dpr = self.devicePixelRatioF()
            self.factor = self.zoom / dpr
            x = (self.width() - w * self.factor) / 2 + self.pan.x()
            y = (self.height() - h * self.factor) / 2 + self.pan.y()
            return QRectF(round(x * dpr) / dpr, round(y * dpr) / dpr, w * self.factor, h * self.factor)
        self.factor = (1 if self.absolute else self.fit_scale()) * self.zoom
        return QRectF(
            (self.width() - w * self.factor) / 2 + self.pan.x(),
            (self.height() - h * self.factor) / 2 + self.pan.y(),
            w * self.factor,
            h * self.factor,
        )

    def _draw_layer(self, painter, rect, image, layer):
        # Use physical screen pixels for the preview cache and keep the original
        # available for 1:1 display, further zoom changes and editing.
        dpr = painter.device().devicePixelRatioF()
        width = max(1, round(rect.width() * dpr))
        height = max(1, round(rect.height() * dpr))
        enlarge = width > image.width() or height > image.height()
        if self.pixel or (
            enlarge and (max(image.width(), image.height()) > SMALL_IMAGE or max(width, height) > 1024)
        ):
            self._scaled.pop(layer, None)
            painter.drawImage(rect, image)
            return

        key = (image.cacheKey(), width, height)
        cached = self._scaled.get(layer)
        if not cached or cached[0] != key:
            if enlarge:
                # Only resample small previews. Bound the allocation even at maximum zoom.
                rgba = image.convertToFormat(QImage.Format_RGBA8888)
                source = Image.frombytes("RGBA", (rgba.width(), rgba.height()), bytes(rgba.constBits()))
                scaled = qimage(source.resize((width, height), Image.Resampling.LANCZOS))
            elif (width, height) == (image.width(), image.height()):
                scaled = image
            else:
                premultiplied = image.convertToFormat(QImage.Format_ARGB32_Premultiplied)
                scaled = premultiplied.scaled(width, height, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
            self._scaled[layer] = key, scaled
        else:
            scaled = cached[1]

        # Snap only the displayed copy to avoid a second filtering pass.
        target = QRectF(
            round(rect.x() * dpr) / dpr,
            round(rect.y() * dpr) / dpr,
            width / dpr,
            height / dpr,
        )
        painter.drawImage(target, scaled)

    def paintEvent(self, event):
        pa = QPainter(self)
        pa.fillRect(self.rect(), QColor("#0a1016"))
        r = self.area()
        pa.fillRect(r, self.texture if self.bg == 0 else QColor(["", "white", "black", "#808080"][self.bg]))
        pa.setClipRect(r)
        pa.setRenderHint(QPainter.SmoothPixmapTransform, not self.pixel)
        if self.image:
            self._draw_layer(pa, r.translated(self.delta), self.image, "sprite")
        else:
            self._scaled.pop("sprite", None)
        if self.ghost:
            pa.setOpacity(0.34)
            self._draw_layer(pa, r, self.ghost, "ghost")
            pa.setOpacity(1)
        else:
            self._scaled.pop("ghost", None)
        if self.guides:
            pa.setPen(QPen(QColor(91, 210, 255, 175), 1, Qt.DashLine))
            for f in (0.25, 0.5, 0.75):
                pa.drawLine(
                    QPointF(r.left() + r.width() * f, r.top()),
                    QPointF(r.left() + r.width() * f, r.bottom()),
                )
                pa.drawLine(
                    QPointF(r.left(), r.top() + r.height() * f),
                    QPointF(r.right(), r.top() + r.height() * f),
                )
            if self.box:
                left_edge, u, x, b = self.box
                pa.setPen(QPen(QColor("#60e5bc"), 1, Qt.DashLine))
                pa.drawRect(
                    QRectF(
                        r.x() + left_edge * self.factor,
                        r.y() + u * self.factor,
                        (x - left_edge) * self.factor,
                        (b - u) * self.factor,
                    ).translated(self.delta)
                )
        pa.setClipping(False)
        pa.setPen(QPen(QColor("#64798e"), 0 if self.small else 1))
        if self.small:
            # Keep the outline outside the icon, including its first row and column.
            inset = 1 / self.devicePixelRatioF()
            pa.drawRect(r.adjusted(-inset, -inset, 0, 0))
        else:
            pa.drawRect(r)
        if self.message:
            pa.fillRect(self.rect(), QColor(10, 16, 22, 185))
            pa.setPen(QColor("#e5edf5"))
            pa.drawText(
                self.rect().adjusted(10, 8, -10, -8), Qt.AlignCenter | Qt.TextWordWrap, self.message
            )
        pa.end()

    def mousePressEvent(self, event):
        if event.button() in (Qt.LeftButton, Qt.MiddleButton):
            self.origin = event.position()
            self.panning = event.button() == Qt.MiddleButton
            self.startpan = self.pan
            self.setCursor(Qt.ClosedHandCursor)

    def mouseMoveEvent(self, event):
        if self.origin is None:
            return
        diff = event.position() - self.origin
        if self.panning:
            self.pan = self.startpan + diff
        else:
            self.delta = diff
        self.update()

    def mouseReleaseEvent(self, event):
        if self.origin is None:
            return
        self.origin = None
        self.unsetCursor()
        if not self.panning and not self.delta.isNull():
            self.moved.emit(round(self.delta.x() / self.factor), round(self.delta.y() / self.factor))
            self.delta = QPointF()
            self.update()

    def wheelEvent(self, event):
        self.zoomed.emit(min(16.0, max(0.1, self.zoom * 1.12 ** (event.angleDelta().y() / 120))))

    def reset_view(self):
        self.pan = QPointF()
        self.small = False
        self.zoom = 1
        self.update()
