from copy import deepcopy

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QBrush, QColor, QImage, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QSizePolicy, QWidget

from max_pump_sprite_studio.core.models import MAX, PARTS, PIXEL
from max_pump_sprite_studio.features.rendering.render_engine import render
from max_pump_sprite_studio.interfaces.gui.common import background, qimage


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
        self.size_hint = tuple(MAX["sizes"][k])
        self.pixel = k in PIXEL
        # Snapshot mutable fields before a worker touches them.
        snap = deepcopy(p, {id(p.sources): p.sources, id(p.emotions): []})
        if k in PARTS and not source:
            snap.emotions = [deepcopy(e) for e in p.emotions if e.id in (eid, onion, p.main)]

        def work():
            if source:
                from PIL import Image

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
                        self.ready.emit(None)
                    else:
                        self.image, self.ghost, info = result
                        self.message = ""
                        self.box = info.box if info else None
                        self.size_hint = (self.image.width(), self.image.height())
                        self.ready.emit(info)
                    self.delta = QPointF()
                    self.update()
                if self.queue:
                    self.process()
            except RuntimeError:
                pass

        background(work, display)

    def area(self):
        w, h = self.size_hint
        self.factor = (
            1 if self.absolute else min((self.width() - 44) / w, (self.height() - 36) / h)
        ) * self.zoom
        return QRectF(
            (self.width() - w * self.factor) / 2 + self.pan.x(),
            (self.height() - h * self.factor) / 2 + self.pan.y(),
            w * self.factor,
            h * self.factor,
        )

    def _draw_layer(self, painter, rect, image, layer):
        # Direct bilinear drawing skips thin lines at small zoom levels. Average
        # the source area into physical screen pixels before painting instead.
        dpr = painter.device().devicePixelRatioF()
        width = max(1, round(rect.width() * dpr))
        height = max(1, round(rect.height() * dpr))
        if self.pixel or width >= image.width() or height >= image.height():
            self._scaled.pop(layer, None)
            painter.drawImage(rect, image)
            return

        key = (image.cacheKey(), width, height)
        cached = self._scaled.get(layer)
        if not cached or cached[0] != key:
            premultiplied = image.convertToFormat(QImage.Format_ARGB32_Premultiplied)
            reduced = premultiplied.scaled(width, height, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
            self._scaled[layer] = key, reduced
        else:
            reduced = cached[1]

        # Snap only the displayed copy to avoid a second filtering pass.
        target = QRectF(
            round(rect.x() * dpr) / dpr,
            round(rect.y() * dpr) / dpr,
            width / dpr,
            height / dpr,
        )
        painter.drawImage(target, reduced)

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
        pa.setPen(QColor("#64798e"))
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
        self.zoom = 1
        self.update()
