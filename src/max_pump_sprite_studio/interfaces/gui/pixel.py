"""Shared layer editor for character sources and the three pixel scenes."""

from pathlib import Path

from PIL import Image, ImageChops, ImageOps, ImageQt
from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPixmap, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QCheckBox,
    QColorDialog,
    QDialog,
    QFileDialog,
    QFontDialog,
    QGridLayout,
    QInputDialog,
    QListWidget,
    QScrollArea,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from max_pump_sprite_studio.core.models import BLENDS, MAX_LAYERS, PIXEL, LayerInfo
from max_pump_sprite_studio.features.porting.importer import open_bitmap
from max_pump_sprite_studio.features.rendering.layers import (
    Layer,
    adjust,
    composite,
    fit_layer,
    load_layers,
    move,
    sheet_cells,
)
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
from max_pump_sprite_studio.interfaces.gui.drawing_canvas import Grid
from max_pump_sprite_studio.interfaces.gui.files import IMAGE_FILTER

TOOLS = [
    ("pencil", "Pencil", "Карандаш", "B"),
    ("brush", "Soft brush", "Мягкая кисть", "A"),
    ("eraser", "Eraser", "Ластик", "E"),
    ("picker", "Picker", "Пипетка", "I"),
    ("flood", "Flood fill", "Заливка", "G"),
    ("line", "Line", "Линия", "L"),
    ("rectangle", "Rectangle", "Рамка", "R"),
    ("ellipse", "Ellipse", "Эллипс", "O"),
    ("text", "Text", "Текст", "T"),
    ("select", "Select", "Выделить", "M"),
    ("move", "Move", "Сдвиг", "V"),
    ("replace", "Replace color", "Замена цвета", "K"),
    ("remove", "Erase color", "Убрать цвет", "W"),
]


def scroll(panel, width=None):
    area = QScrollArea()
    area.setWidgetResizable(True)
    area.setWidget(panel)
    if width:
        area.setFixedWidth(width)
    return area


class PixelEditor(QDialog):
    def __init__(self, parent, p, bank, key, eid="", blank=False):
        super().__init__(parent)
        self.pixel = key in PIXEL
        self.keys = PIXEL if self.pixel else [key]
        self.idx = self.keys.index(key)
        self.frames = [load_layers(p, bank, k, eid, blank) for k in self.keys]
        self.active = [len(stack) - 1 for stack in self.frames]
        self.cache = [None] * len(self.keys)
        self.past, self.future, self.modified = [], [], set()
        self.setWindowTitle(
            tr("Pixel editor") if self.pixel else tr("Draw on source", "Рисование на исходнике")
        )
        self.setWindowFlag(Qt.WindowMaximizeButtonHint)
        self.resize(QSize(1140, 760).boundedTo(self.screen().availableGeometry().size() - QSize(24, 56)))
        self.frame = combo(self.keys)
        self.frame.setCurrentIndex(self.idx)
        self.grid = Grid(self)
        self.lines = QCheckBox(tr("Grid", "Сетка"))
        self.lines.setChecked(self.pixel)
        self.onion = QCheckBox(tr("Onion skin"))
        self.onion.setVisible(self.pixel)
        self.onion.toggled.connect(self.grid.update)
        self.lines.toggled.connect(self.grid.update)
        self.zoom_label = label("", "sub")
        self.zoom_label.setFixedWidth(56)
        self.coords = label("", "sub")
        self.tools = QButtonGroup(self)
        buttons = []
        for i, (_, en, ru, shortcut) in enumerate(TOOLS):
            b = button(tr(en, ru))
            b.setShortcut(shortcut)
            b.setToolTip(f"{tr(en, ru)}   {shortcut}")
            b.setCheckable(True)
            self.tools.addButton(b, i)
            buttons.append(b)
        buttons[0].setChecked(True)
        self.width_px = spin(1, 256, 1 if self.pixel else max(1, self.current().width // 160))
        self.width_px.setSuffix(" px")
        self.filled = QCheckBox(tr("Filled", "С заливкой"))
        self.mirror = QCheckBox(tr("Symmetry", "Симметрия"))
        self.tolerance = spin(0, 255, 0)
        left = scroll(
            col(
                *buttons,
                label(tr("Width", "Толщина"), "sub"),
                self.width_px,
                self.filled,
                self.mirror,
                label(tr("Tolerance", "Допуск цвета"), "sub"),
                self.tolerance,
                None,
                gap=4,
            ),
            148,
        )
        self.color_btn = button("", self.choose)
        self.set_color((243, 96, 142, 255))
        palette = QWidget()
        layout = QGridLayout(palette)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        for i, c in enumerate(
            "13131a ffffff f66e85 9b77ff 51deb4 5995eb f6bc79 a097be 803f67 343058 864a39 d19e7f".split()
        ):
            b = button("", lambda c=c: self.set_color(QColor("#" + c).getRgb()))
            b.setStyleSheet("background:#" + c)
            b.setAccessibleName("#" + c)
            b.setToolTip("#" + c)
            layout.addWidget(b, i // 6, i % 6)
        self.tabs = QTabWidget()
        self.tabs.addTab(scroll(self.layers_panel()), tr("Layers", "Слои"))
        self.tabs.addTab(scroll(self.adjust_panel()), tr("Edit", "Правки"))
        self.timer = QTimer(self)
        if self.pixel:
            self.tabs.addTab(scroll(self.animation_panel()), tr("Run", "Бег"))
        panel = col(self.color_btn, palette, self.tabs, gap=8)
        panel.setFixedWidth(288)
        self.undo = tool("undo", tr("Undo") + "   Ctrl+Z", lambda: self.history(self.past, self.future))
        self.redo = tool("redo", tr("Redo") + "   Ctrl+Y", lambda: self.history(self.future, self.past))
        w, h = self.current().size
        header = row(
            self.frame
            if self.pixel
            else label(tr("New pose", "Новая поза") if blank else tr(key.title()), "brand"),
            label(f"{w} × {h} px", "sub"),
            self.undo,
            self.redo,
            None,
            button(tr("Copy"), self.copy),
            button(tr("Paste"), self.paste),
            button("PNG ↓", self.export_png),
            self.zoom_label,
            button("1:1", lambda: self.grid.set_zoom(1)),
            button(tr("Fit"), self.grid.set_zoom),
        )
        self.hint = label("", "sub")
        self.hint.setWordWrap(True)
        center = col(
            self.grid,
            row(
                self.lines,
                self.onion,
                None,
                self.coords,
                button(tr("Deselect", "Снять выделение"), self.deselect),
            ),
            self.hint,
        )
        content = row(left, center, panel, gap=8)
        content.layout().setStretch(1, 1)
        v = QVBoxLayout(self)
        v.setContentsMargins(12, 12, 12, 12)
        v.setSpacing(8)
        v.addWidget(header)
        v.addWidget(content, 1)
        v.addWidget(okbar(self))
        self.frame.currentIndexChanged.connect(self.change)
        for seq, fn in [
            ("Ctrl+Z", self.undo.click),
            ("Ctrl+Y", self.redo.click),
            ("Ctrl+Shift+Z", self.redo.click),
            ("Ctrl+C", self.copy),
            ("Ctrl+V", self.paste),
            ("Ctrl+X", self.cut),
            ("Ctrl+D", self.deselect),
            ("Delete", self.clear),
            ("Ctrl+0", self.grid.set_zoom),
            ("Ctrl+J", self.duplicate),
        ]:
            QShortcut(seq, self, activated=fn)
        self.sync()

    def layers_panel(self):
        self.list = QListWidget()
        self.list.setMinimumHeight(96)
        self.list.currentRowChanged.connect(self.select_layer)
        self.list.itemDoubleClicked.connect(lambda *_: self.rename())
        self.visible = QCheckBox(tr("Visible", "Виден"))
        self.locked = QCheckBox(tr("Lock", "Блокировка"))
        self.visible.clicked.connect(lambda v: self.setting(visible=v))
        self.clip = QCheckBox(tr("Clip to silhouette", "По силуэту нижних слоёв"))
        self.clip.clicked.connect(lambda v: self.setting(clip=v))
        self.locked.clicked.connect(lambda v: self.setting(locked=v))
        self.opacity = spin(0, 100, 100)
        self.opacity.setSuffix(" %")
        self.opacity.editingFinished.connect(lambda: self.setting(opacity=self.opacity.value()))
        self.blend = combo(
            [
                tr(en, ru)
                for en, ru in [
                    ("Normal", "Обычный"),
                    ("Multiply", "Умножение"),
                    ("Screen", "Экран"),
                    ("Overlay", "Перекрытие"),
                    ("Darken", "Затемнение"),
                    ("Lighten", "Осветление"),
                ]
            ]
        )
        self.blend.activated.connect(lambda i: self.setting(blend=BLENDS[i]))
        return col(
            self.list,
            row(self.visible, self.locked),
            self.clip,
            row(self.blend, self.opacity),
            row(
                button(tr("Layer", "Слой"), self.new_layer, "plus"), button(tr("Duplicate"), self.duplicate)
            ),
            row(
                button(tr("Up", "Выше"), lambda: self.reorder(1)),
                button(tr("Down", "Ниже"), lambda: self.reorder(-1)),
            ),
            row(button(tr("Rename"), self.rename), button(tr("Delete"), self.delete)),
            button(tr("Import as layer", "Импортировать слоем"), self.import_png),
            button(tr("Flatten visible", "Свести видимые слои"), self.merge),
            pad=4,
            gap=4,
        )

    def adjust_panel(self):
        self.sliders = []
        controls = []
        for en, ru, maximum, value in [
            ("Brightness", "Яркость", 300, 100),
            ("Contrast", "Контраст", 300, 100),
            ("Saturation", "Насыщенность", 300, 100),
            ("Blur", "Размытие", 32, 0),
        ]:
            control = spin(0, maximum, value)
            self.sliders.append(control)
            controls.append(row(label(tr(en, ru)), None, control))
        self.factor = spin(1, 400, 100)
        self.factor.setSuffix(" %")
        self.rotation = spin(-360, 360, 0)
        self.rotation.setSuffix("°")
        return col(
            label(tr("Layer or selection", "Слой или выделение"), "section"),
            *controls,
            button(tr("Apply adjustments", "Применить коррекцию"), self.adjustment),
            row(
                button(
                    tr("Invert", "Инверсия"), lambda: self.apply_pixels(lambda im: adjust(im, invert=True))
                ),
                button(tr("Outline", "Обводка"), self.outline),
            ),
            row(
                tool(
                    "horizontal",
                    tr("Flip horizontally", "Отразить по горизонтали"),
                    lambda: self.flip(True),
                ),
                tool("vertical", tr("Flip vertically", "Отразить по вертикали"), lambda: self.flip(False)),
                button(tr("Center", "По центру"), self.center),
            ),
            row(self.factor, self.rotation),
            button(tr("Scale and rotate", "Масштаб и поворот"), self.transform),
            button(tr("Keep selection only", "Оставить выделенное"), self.keep_selection),
            button(tr("Clear", "Очистить"), self.clear),
            None,
            pad=4,
            gap=4,
        )

    def animation_panel(self):
        self.fps = spin(1, 60, 6)
        self.preview = label("")
        self.preview.setFixedSize(224, 224)
        self.preview.setAlignment(Qt.AlignCenter)
        self.phase = 0
        self.timer.timeout.connect(self.animate)
        self.timer.start(166)
        self.fps.valueChanged.connect(lambda v: self.timer.setInterval(1000 // v))
        self.copy_from = combo(PIXEL)
        return col(
            self.preview,
            row(label("FPS"), self.fps),
            self.copy_from,
            button(tr("Copy as layer", "Взять кадр слоем"), self.copy_frame),
            button(tr("Import sprite sheet", "Нарезать лист кадров"), self.import_sheet),
            None,
            pad=4,
        )

    @property
    def tool_name(self):
        return TOOLS[self.tools.checkedId()][0]

    @property
    def layers(self):
        return self.frames[self.idx]

    @property
    def index(self):
        return self.active[self.idx]

    @property
    def layer(self):
        return self.layers[self.index]

    def current(self):
        return self.layer.image

    def flatten(self, i=None):
        i = self.idx if i is None else i
        if self.cache[i] is None:
            self.cache[i] = composite(self.frames[i])
        return self.cache[i]

    def set_color(self, rgba):
        self.color = rgba
        c = QColor(*rgba)
        self.color_btn.setText(c.name().upper() + f"    {round(rgba[3] * 100 / 255)}%")
        self.color_btn.setStyleSheet(
            "background:" + c.name() + ";color:" + ("#111" if c.lightness() > 135 else "#fff")
        )

    def choose(self):
        c = QColorDialog.getColor(QColor(*self.color), self, tr("Color"), QColorDialog.ShowAlphaChannel)
        if c.isValid():
            self.set_color(c.getRgb())

    def sync(self):
        self.list.blockSignals(True)
        self.list.clear()
        for layer in reversed(self.layers):
            info = layer.info
            self.list.addItem(("● " if info.visible else "○ ") + info.name + f"   {info.opacity}%")
        self.list.setCurrentRow(len(self.layers) - 1 - self.index)
        self.list.blockSignals(False)
        info = self.layer.info
        self.visible.setChecked(info.visible)
        self.locked.setChecked(info.locked)
        self.clip.setChecked(info.clip)
        self.clip.setEnabled(self.index > 0 or info.clip)
        self.opacity.setValue(info.opacity)
        self.blend.setCurrentIndex(BLENDS.index(info.blend))
        self.undo.setEnabled(bool(self.past))
        self.redo.setEnabled(bool(self.future))
        self.hint.setText(
            tr("Show and unlock the layer to draw", "Чтобы рисовать, покажите слой и снимите блокировку")
            if info.locked or not info.visible
            else tr(
                "Wheel to zoom · Middle drag to pan · Right click to erase · Alt to sample",
                "Колесо — масштаб · Зажатое колесо — сдвиг холста · ПКМ — ластик · Alt — пипетка",
            )
        )
        self.cache[self.idx] = None
        self.grid.update()

    def change(self, i):
        self.idx = i
        self.deselect()
        self.sync()

    def select_layer(self, i):
        if i >= 0:
            self.active[self.idx] = len(self.layers) - 1 - i
            self.sync()

    def writable(self):
        return self.layer.info.visible and not self.layer.info.locked

    def snapshot(self):
        return self.idx, [stack.copy() for stack in self.frames], self.active.copy(), self.modified.copy()

    def push(self):
        self.past.append(self.snapshot())
        self.future.clear()
        budget = 160 * 1024**2 // (4 * self.current().width * self.current().height)
        self.past = self.past[-max(1, min(160, budget)) :]
        self.modified.add(self.idx)
        self.undo.setEnabled(True)
        self.redo.setEnabled(False)

    def history(self, src, dest):
        if not src or self.grid.start is not None:
            return
        dest.append(self.snapshot())
        self.idx, self.frames, self.active, self.modified = src.pop()
        self.cache = [None] * len(self.keys)
        self.frame.setCurrentIndex(self.idx)
        self.deselect()
        self.sync()

    def setting(self, **changes):
        item = self.layer.settings(**changes)
        if item.info != self.layer.info:
            self.push()
            self.layers[self.index] = item
            self.sync()

    def replace_pixels(self, im):
        self.layers[self.index] = self.layer.pixels(im)
        self.cache[self.idx] = None
        self.grid.update()

    def apply_pixels(self, fn):
        if not self.writable():
            return
        im = self.current().copy()
        box = self.grid.selection
        if box:
            im.paste(fn(im.crop(box)), box)
        else:
            im = fn(im)
        self.push()
        self.replace_pixels(im)

    def deselect(self):
        self.grid.selection = None
        self.grid.update()

    def insert(self, layer):
        w, h = layer.image.size
        if len(self.layers) >= MAX_LAYERS or w * h * (len(self.layers) + 1) > 128_000_000:
            return warn(self, tr("Layer limit reached", "Достигнут предел слоёв"))
        self.push()
        self.active[self.idx] += 1
        self.layers.insert(self.index, layer)
        self.sync()

    def new_layer(self):
        self.insert(
            Layer(
                Image.new("RGBA", self.current().size),
                LayerInfo("", tr("Layer", "Слой") + f" {len(self.layers) + 1}"),
            )
        )

    def duplicate(self):
        self.insert(self.layer.settings(name=self.layer.info.name[:126] + " +", locked=False))

    def rename(self):
        name, ok = QInputDialog.getText(self, tr("Rename"), tr("Layer", "Слой"), text=self.layer.info.name)
        if ok and name.strip():
            self.setting(name=name.strip()[:128])

    def delete(self):
        if len(self.layers) <= 1 or self.layer.info.locked:
            return
        self.push()
        self.layers.pop(self.index)
        self.active[self.idx] = min(self.index, len(self.layers) - 1)
        self.sync()

    def reorder(self, delta):
        n = self.index + delta
        if 0 <= n < len(self.layers):
            self.push()
            self.layers.insert(n, self.layers.pop(self.index))
            self.active[self.idx] = n
            self.sync()

    def merge(self):
        if any(layer.info.locked and layer.info.visible for layer in self.layers):
            return warn(self, tr("Unlock visible layers first", "Снимите блокировку с видимых слоёв"))
        if not any(layer.info.visible for layer in self.layers):
            return
        self.push()
        hidden = [layer for layer in self.layers if not layer.info.visible]
        self.frames[self.idx] = [Layer(self.flatten(), LayerInfo("", tr("Merged", "Сведение"))), *hidden]
        self.active[self.idx] = 0
        self.sync()

    def copy(self):
        im = self.current()
        QApplication.clipboard().setImage(
            qimage(im.crop(self.grid.selection) if self.grid.selection else im)
        )

    def cut(self):
        if self.writable():
            self.copy()
            self.clear()

    def paste(self):
        q = QApplication.clipboard().image()
        if q.isNull():
            return
        im = ImageQt.fromqimage(q).convert("RGBA")
        canvas = Image.new("RGBA", self.current().size)
        if self.grid.selection:
            canvas.paste(im, self.grid.selection[:2])
        elif im.width > canvas.width or im.height > canvas.height:
            canvas = fit_layer(im, canvas.size, self.pixel)
        else:
            canvas.paste(im, ((canvas.width - im.width) // 2, (canvas.height - im.height) // 2))
        self.insert(Layer(canvas, LayerInfo("", tr("Clipboard", "Буфер обмена"))))
        self.deselect()

    def keep_selection(self):
        if self.grid.selection and self.writable():
            self.push()
            box = self.grid.selection
            im = Image.new("RGBA", self.current().size)
            im.paste(self.current().crop(box), box)
            self.replace_pixels(im)

    def clear(self):
        self.apply_pixels(lambda im: Image.new("RGBA", im.size))

    def flip(self, x):
        self.apply_pixels(ImageOps.mirror if x else ImageOps.flip)

    def center(self):
        def align(im):
            x, y, r, b = im.getbbox() or (0, 0, im.width, im.height)
            return move(im, (im.width - x - r) // 2, (im.height - y - b) // 2)

        self.apply_pixels(align)

    def transform(self):
        def transform(im):
            factor = self.factor.value() / 100
            size = max(1, round(im.width * factor)), max(1, round(im.height * factor))
            if size[0] * size[1] > 32_000_000:
                raise ValueError(tr("Reduce scale", "Уменьшите масштаб"))
            scaled = im.resize(size, Image.Resampling.NEAREST if self.pixel else Image.Resampling.LANCZOS)
            out = Image.new("RGBA", im.size)
            out.paste(scaled, ((im.width - scaled.width) // 2, (im.height - scaled.height) // 2))
            return out.rotate(
                -self.rotation.value(), Image.Resampling.NEAREST if self.pixel else Image.Resampling.BICUBIC
            )

        try:
            self.apply_pixels(transform)
        except ValueError as error:
            warn(self, error)

    def outline(self):
        def stroke(im):
            alpha = im.getchannel("A")
            radius = min(16, self.width_px.value())
            mask = alpha
            for axis in (0, 1):
                left = radius
                step = 1
                while left:
                    delta = min(step, left)
                    size = list(mask.size)
                    size[axis] += delta * 2
                    padded = Image.new("L", size)
                    padded.paste(mask, (delta, 0) if axis == 0 else (0, delta))
                    shifted = padded.crop((0, 0, *mask.size))
                    offset = (delta * 2, 0) if axis == 0 else (0, delta * 2)
                    other = padded.crop((*offset, *size))
                    mask = ImageChops.lighter(mask, ImageChops.lighter(shifted, other))
                    left -= delta
                    step *= 2
            border = Image.new("RGBA", im.size, self.color)
            border.putalpha(ImageChops.multiply(mask, border.getchannel("A")))
            return Image.alpha_composite(border, im)

        self.apply_pixels(stroke)

    def adjustment(self):
        self.apply_pixels(lambda im: adjust(im, *(control.value() for control in self.sliders)))

    def text_layer(self, pt):
        text, ok = QInputDialog.getText(self, tr("Text", "Текст"), tr("Text", "Текст"))
        if not ok or not text:
            return
        ok, font = QFontDialog.getFont(QFont(self.font().family(), 12 if self.pixel else 32), self)
        if not ok:
            return
        image = QImage(*self.current().size, QImage.Format_ARGB32)
        image.fill(Qt.transparent)
        with QPainter(image) as p:
            p.setFont(font)
            p.setPen(QColor(*self.color))
            p.drawText(pt[0], pt[1] + p.fontMetrics().ascent(), text)
        self.insert(Layer(ImageQt.fromqimage(image).convert("RGBA"), LayerInfo("", text[:128])))

    def copy_frame(self):
        i = self.copy_from.currentIndex()
        self.insert(Layer(self.flatten(i), LayerInfo("", PIXEL[i])))

    def import_png(self):
        path, _ = QFileDialog.getOpenFileName(self, tr("Import"), "", IMAGE_FILTER)
        if path:
            try:
                im = fit_layer(open_bitmap(path), self.current().size, self.pixel)
                self.insert(Layer(im, LayerInfo("", Path(path).name[:128])))
            except (OSError, ValueError, Image.DecompressionBombError) as error:
                warn(self, error)

    def export_png(self):
        path, _ = QFileDialog.getSaveFileName(self, "PNG", self.keys[self.idx] + ".png", "PNG (*.png)")
        if path:
            try:
                self.flatten().save(path, format="PNG")
            except OSError as error:
                warn(self, error)

    def import_sheet(self):
        path, _ = QFileDialog.getOpenFileName(self, tr("Import"), "", IMAGE_FILTER)
        if not path:
            return
        dialog = QDialog(self)
        dialog.setWindowTitle(tr("Sprite sheet", "Лист кадров"))
        columns, rows, first = spin(1, 1024, 3), spin(1, 1024, 1), spin(1, 1048576, 1)
        target = combo(["pixel → run_1 → run_2", "run_1 → run_2"])
        layout = QVBoxLayout(dialog)
        for title, control in [
            (tr("Columns", "Столбцы"), columns),
            (tr("Rows", "Строки"), rows),
            (tr("First cell", "Первая ячейка"), first),
        ]:
            layout.addWidget(row(label(title), control))
        layout.addWidget(target)
        layout.addWidget(okbar(dialog, tr("Replace frames", "Заменить кадры")))
        if dialog.exec():
            try:
                start = target.currentIndex()
                cells = list(
                    sheet_cells(
                        open_bitmap(path), columns.value(), rows.value(), first.value() - 1, 3 - start
                    )
                )
                self.replace_frames(start, cells)
            except (OSError, ValueError, Image.DecompressionBombError) as error:
                warn(self, error)

    def replace_frames(self, start, cells):
        frames = [fit_layer(im, self.current().size, True) for im in cells]
        if any(layer.info.locked for stack in self.frames[start:] for layer in stack):
            raise ValueError(tr("Unlock layers first", "Сначала разблокируйте слои"))
        old = self.modified.copy()
        self.push()
        self.modified = old.union(range(start, start + len(frames)))
        for i, im in enumerate(frames, start):
            self.frames[i] = [Layer(im, LayerInfo("", PIXEL[i]))]
            self.cache[i] = None
            self.active[i] = 0
        self.frame.setCurrentIndex(start)
        self.sync()

    def animate(self):
        if not self.preview.isVisible():
            return
        self.phase = 1 - self.phase
        self.preview.setPixmap(
            QPixmap.fromImage(qimage(self.flatten(1 + self.phase))).scaled(
                224, 224, Qt.KeepAspectRatio, Qt.FastTransformation
            )
        )

    def accept(self):
        if any(not self.flatten(i).getbbox() for i in self.modified):
            return warn(self, tr("Empty or invalid canvas"))
        super().accept()
