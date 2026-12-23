from PIL import Image, ImageDraw, ImageOps
from PySide6.QtCore import QRect, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QColorDialog,
    QDialog,
    QFileDialog,
    QGridLayout,
    QVBoxLayout,
    QWidget,
)

from max_pump_sprite_studio.core.models import MAX, PIXEL
from max_pump_sprite_studio.features.rendering.render_engine import render
from max_pump_sprite_studio.interfaces.gui.common import (
    button,
    col,
    combo,
    label,
    okbar,
    qimage,
    row,
    spin,
    tool,
    tr,
    warn,
)


class Grid(QWidget):
    def __init__(self, d):
        super().__init__()
        self.d = d
        self.setMinimumSize(384, 384)
        from PySide6.QtWidgets import QSizePolicy

        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.last = None
        self.setCursor(Qt.CrossCursor)

    def paintEvent(self, event):
        d = self.d
        pa = QPainter(self)
        step = max(1, min(self.width(), self.height()) // d.side)
        n = step * d.side
        self.area = QRect((self.width() - n) // 2, (self.height() - n) // 2, n, n)
        self.step = step
        pa.translate(self.area.topLeft())
        pa.fillRect(0, 0, n, n, QColor("#303942"))
        for i in range(0, n, step * 8):
            for j in range(0, n, step * 8):
                pa.fillRect(i, j, step * 4, step * 4, QColor("#404952"))
                pa.fillRect(i + step * 4, j + step * 4, step * 4, step * 4, QColor("#404952"))
        if d.onion.isChecked():
            pa.setOpacity(0.32)
            pa.drawImage(QRect(0, 0, n, n), qimage(d.images[(d.idx - 1) % 3]))
            pa.setOpacity(1.0)
        pa.drawImage(QRect(0, 0, n, n), qimage(d.current()))
        if d.lines.isChecked():
            pa.setPen(QPen(QColor(10, 10, 20, 68), 1))
            for i in range(0, n, step):
                pa.drawLine(i, 0, i, n)
                pa.drawLine(0, i, n, i)
        pa.end()

    def point(self, e):
        pos = e.position().toPoint() - self.area.topLeft()
        return pos.x() // self.step, pos.y() // self.step

    def mousePressEvent(self, e):
        if not self.area.contains(e.position().toPoint()):
            return
        d = self.d
        pt = self.point(e)
        self.tool = d.tools.checkedId()
        if e.button() == Qt.RightButton:
            self.tool = 1
        if self.tool == 2:
            d.set_color(d.current().getpixel(pt))
            return
        d.push()
        if self.tool == 3:
            ImageDraw.floodfill(d.current(), pt, d.color)
            self.update()
            return
        self.last = pt
        if self.tool == 4:
            self.original = d.current().copy()
        else:
            self.mouseMoveEvent(e)

    def mouseMoveEvent(self, e):
        if self.last is None:
            return
        d = self.d
        pt = self.point(e)
        if self.tool == 4:
            new = Image.new("RGBA", self.original.size)
            new.paste(self.original, (pt[0] - self.last[0], pt[1] - self.last[1]))
            d.images[d.idx] = new
        else:
            ImageDraw.Draw(d.current()).line(
                [self.last, pt], fill=(0, 0, 0, 0) if self.tool == 1 else d.color
            )
            self.last = pt
        self.update()

    def mouseReleaseEvent(self, e):
        self.last = None


class PixelEditor(QDialog):
    def __init__(self, parent, p, bank, key):
        super().__init__(parent)
        self.setWindowTitle(tr("Pixel editor"))
        self.resize(940, 710)
        self.idx = PIXEL.index(key)
        self.side = MAX["sizes"][key][0]
        self.images = []
        self.modified = set()
        self.past = []
        self.future = []
        for k in PIXEL:
            try:
                im = render(p, bank, k).image
            except (OSError, ValueError):
                im = Image.new("RGBA", (self.side, self.side))
            self.images.append(im)
        self.frame = combo(PIXEL)
        self.frame.setCurrentIndex(self.idx)
        self.grid = Grid(self)
        self.lines = QCheckBox(tr("Grid", "Сетка"))
        self.lines.setChecked(True)
        self.onion = QCheckBox(tr("Onion skin"))
        self.tools = QButtonGroup(self)
        buttons = []
        for i, (en, ru) in enumerate(
            [
                ("Pencil", "Карандаш"),
                ("Eraser", "Ластик"),
                ("Picker", "Пипетка"),
                ("Flood", "Заливка"),
                ("Move", "Сдвиг"),
            ]
        ):
            b = button(tr(en, ru))
            b.setCheckable(True)
            self.tools.addButton(b, i)
            buttons.append(b)
        buttons[0].setChecked(True)
        self.color_btn = button("", self.choose)
        self.set_color((243, 96, 142, 255))
        palette = QWidget()
        layout = QGridLayout(palette)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        for i, c in enumerate(
            [
                "13131a",
                "ffffff",
                "f66e85",
                "9b77ff",
                "51deb4",
                "5995eb",
                "f6bc79",
                "a097be",
                "803f67",
                "343058",
                "864a39",
                "d19e7f",
            ]
        ):
            b = button("", lambda c=c: self.set_color(QColor("#" + c).getRgb()))
            b.setStyleSheet("background:#" + c)
            b.setFixedSize(32, 32)
            layout.addWidget(b, i // 6, i % 6)
        self.fps = spin(1, 60, 6)
        self.preview = label("")
        self.preview.setFixedSize(224, 224)
        self.preview.setAlignment(Qt.AlignCenter)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.animate)
        self.phase = 0
        self.timer.start(166)
        self.fps.valueChanged.connect(lambda v: self.timer.setInterval(1000 // v))
        self.copy_from = combo(PIXEL)
        self.frame.currentIndexChanged.connect(self.change)
        self.onion.toggled.connect(self.grid.update)
        self.lines.toggled.connect(self.grid.update)
        undo = button(tr("Undo"), lambda: self.history(self.past, self.future), "undo")
        undo.setShortcut("Ctrl+Z")
        redo = button(tr("Redo"), lambda: self.history(self.future, self.past), "redo")
        redo.setShortcut("Ctrl+Y")
        tools = col(
            row(self.frame, undo, redo),
            row(*buttons),
            self.grid,
            row(
                self.lines,
                self.onion,
                None,
                tool(
                    "horizontal",
                    tr("Flip horizontally", "Отразить по горизонтали"),
                    lambda: self.flip(True),
                ),
                tool("vertical", tr("Flip vertically", "Отразить по вертикали"), lambda: self.flip(False)),
            ),
        )
        panel = col(
            self.color_btn,
            palette,
            button(tr("Transparent", "Прозрачный"), lambda: self.set_color((0, 0, 0, 0))),
            row(self.copy_from, button(tr("Copy"), self.copy_frame)),
            button(tr("Import PNG", "Импорт PNG"), self.import_png),
            label("run_1  /  run_2", "section"),
            self.preview,
            row(label("FPS"), self.fps),
            None,
        )
        panel.setFixedWidth(240)
        v = QVBoxLayout(self)
        v.addWidget(row(tools, panel, gap=12))
        v.addWidget(okbar(self))

    def change(self, i):
        self.idx = i
        self.grid.update()

    def current(self):
        return self.images[self.idx]

    def set_color(self, rgba):
        self.color = rgba
        c = QColor(*rgba)
        self.color_btn.setText(c.name(QColor.HexArgb).upper())
        self.color_btn.setStyleSheet(
            "background:" + c.name() + ";color:" + ("#111" if c.lightness() > 135 else "#fff")
        )

    def choose(self):
        c = QColorDialog.getColor(QColor(*self.color), self, tr("Color"), QColorDialog.ShowAlphaChannel)
        if c.isValid():
            self.set_color(c.getRgb())

    def push(self):
        self.past.append((self.idx, self.current().copy(), self.modified.copy()))
        self.past = self.past[-160:]
        self.modified.add(self.idx)
        self.future.clear()

    def history(self, src, dest):
        if not src:
            return
        i, im, mods = src.pop()
        dest.append((i, self.images[i], self.modified.copy()))
        self.images[i] = im
        self.modified = mods
        self.frame.setCurrentIndex(i)
        self.grid.update()

    def flip(self, x):
        self.push()
        self.images[self.idx] = (ImageOps.mirror if x else ImageOps.flip)(self.current())
        self.grid.update()

    def copy_frame(self):
        self.push()
        self.images[self.idx] = self.images[self.copy_from.currentIndex()].copy()
        self.grid.update()

    def import_png(self):
        path, _ = QFileDialog.getOpenFileName(self, "PNG", "", "PNG (*.png)")
        if not path:
            return
        try:
            with Image.open(path) as src:
                im = ImageOps.contain(src.convert("RGBA"), (self.side, self.side), Image.Resampling.NEAREST)
            self.push()
            self.images[self.idx] = Image.new("RGBA", (self.side, self.side))
            self.current().paste(im, ((self.side - im.width) // 2, (self.side - im.height) // 2))
            self.grid.update()
        except (OSError, ValueError, Image.DecompressionBombError) as e:
            warn(self, e)

    def animate(self):
        from PySide6.QtGui import QPixmap

        self.phase = 1 - self.phase
        self.preview.setPixmap(
            QPixmap.fromImage(qimage(self.images[1 + self.phase])).scaled(
                224, 224, Qt.KeepAspectRatio, Qt.FastTransformation
            )
        )

    def accept(self):
        if any(not self.images[i].getbbox() for i in self.modified):
            warn(self, tr("Empty or invalid canvas"))
            return
        super().accept()
