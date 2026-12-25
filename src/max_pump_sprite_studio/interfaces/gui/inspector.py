from copy import deepcopy

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QDialog,
    QFormLayout,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from max_pump_sprite_studio.core.models import MAX, PARTS, PIXEL, Transform
from max_pump_sprite_studio.features.porting.sprite_mapper import dead_asset, link_asset
from max_pump_sprite_studio.interfaces.gui.common import (
    button,
    col,
    combo,
    label,
    okbar,
    row,
    spin,
    tool,
    tr,
    warn,
)


class Inspector(QScrollArea):
    def __init__(self, w):
        super().__init__()
        self.w = w
        self.loading = True
        self.clipboard = None
        self.setWidgetResizable(True)
        self.setMinimumWidth(308)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        pane = QWidget()
        layout = QVBoxLayout(pane)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(8)
        add = layout.addWidget
        self.title = label("", "subtitle")
        self.status = label("", "sub")
        add(row(self.title, None, self.status))
        self.enabled = QCheckBox(tr("Include in export", "Включить в экспорт"))
        self.enabled.toggled.connect(self.toggle)
        add(self.enabled)
        self.source = combo([])
        self.source.setMinimumWidth(60)
        self.source.setSizeAdjustPolicy(self.source.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.source.activated.connect(self.assign)
        add(label(tr("Source"), "section"))
        replace = tool("plus", tr("Replace source", "Заменить исходник"), w.replace_file)
        replace.setFixedWidth(36)
        add(row(self.source, replace))
        self.link = QCheckBox()
        self.link.clicked.connect(self.toggle_link)
        add(self.link)
        self.effect = QCheckBox()
        self.effect.clicked.connect(self.toggle_effect)
        add(self.effect)
        self.cross_btn = button(tr("Cross settings", "Параметры креста"), self.cross)
        add(self.cross_btn)
        self.generate = button(tr("Generate from portrait", "Создать из основной эмоции"), self.dead)
        add(self.generate)
        self.draw_btn = button(tr("Draw and edit layers", "Рисование и слои"), w.edit_art, "layers")
        self.draw_btn.setToolTip("Ctrl+Shift+E")
        add(self.draw_btn)
        self.pixels = col(
            button(
                tr("Copy static to missing frames", "Заполнить пропуски заглушками"), w.use_placeholders
            ),
        )
        add(self.pixels)
        add(label(tr("Transform", "Преобразование"), "section"))
        self.mode = combo([tr("Fit"), tr("Fill"), tr("Frame"), tr("Bottom"), "1 ∶ 1"])
        self.mode.activated.connect(self.preset)
        self.modes = ["fit", "fill", "frame", "bottom", "actual"]
        self.scale = spin(0.01, 10000, 100, 1, 2)
        self.scale.setSuffix(" %")
        self.x = spin(-100000, 100000)
        self.y = spin(-100000, 100000)
        self.angle = spin(-360, 360, 0, 1, 1)
        self.angle.setSuffix("°")
        for b in (self.x, self.y, self.scale, self.angle):
            b.setMinimumWidth(56)
            b.setAlignment(Qt.AlignRight)
            b.valueChanged.connect(self.values)
        add(row(self.mode, self.scale))
        add(row(label("X"), self.x, label("Y"), self.y))
        self.h = tool("horizontal", tr("Flip horizontally", "Отразить по горизонтали"), self.values)
        self.v = tool("vertical", tr("Flip vertically", "Отразить по вертикали"), self.values)
        self.h.setCheckable(True)
        self.v.setCheckable(True)
        add(row(label(tr("Rotation")), self.angle, self.h, self.v))
        alignment = [
            button(tr(key), lambda key=key: self.align(key))
            for key in ("Left", "Center", "Right", "Top", "Bottom")
        ]
        add(
            col(
                row(*alignment[:3], gap=4),
                row(*alignment[3:], button(tr("Crop", "Обрезка"), self.crop), gap=4),
                gap=4,
            )
        )
        self.paste_btn = button(tr("Paste"), self.paste, style="ghost")
        self.paste_btn.setEnabled(False)
        add(
            row(
                button(tr("Reset"), lambda: self.set_t(Transform()), style="ghost"),
                button(tr("Copy"), self.copy, style="ghost"),
                self.paste_btn,
                gap=4,
            )
        )
        self.apply_selected_btn = button(
            tr("Apply to selection", "К выделенным"), lambda: self.ask_fields(False)
        )
        apply_all = button(tr("Apply to all", "Ко всем"), lambda: self.ask_fields(True))
        apply_all.setToolTip(tr("Includes emotions hidden by search", "Включая эмоции, скрытые поиском"))
        self.batch = col(
            label(tr("Emotion group", "Группа эмоций"), "section"),
            button(tr("Group settings", "Общая рамка и положение"), self.group),
            row(self.apply_selected_btn, apply_all),
        )
        add(self.batch)
        self.tip = label(
            tr(
                "Drag to move · Scroll to zoom\nHold the middle button to pan",
                "Тяните спрайт · Колесо — масштаб\nЗажмите колесо для сдвига холста",
            ),
            "sub",
        )
        self.tip.setWordWrap(True)
        add(self.tip)
        layout.addStretch()
        self.setWidget(pane)
        self.source_signature = None

    def fill(self):
        self.loading = True
        w = self.w
        p = w.p
        k = w.key
        a = w.asset()
        if not a:
            self.setEnabled(False)
            return
        self.setEnabled(True)
        self.title.setText(k + ".png" if k not in PARTS else tr(k.title()))
        emo = k in PARTS
        enabled = p.emotion(w.eid).enabled if emo else a.enabled
        self.status.setText(tr(a.status(k) if enabled else "Disabled"))
        self.enabled.setChecked(enabled)
        sign = (id(p.sources), len(p.sources))
        if self.source_signature != sign:
            self.source.clear()
            self.source.addItem("—", "")
            for sid, name in p.sources.items():
                self.source.addItem(name, sid)
            self.source_signature = sign
        self.source.setCurrentIndex(max(0, self.source.findData(a.source)))
        self.source.setToolTip(p.sources.get(a.source, ""))
        self.batch.setVisible(emo)
        self.link.setVisible(k in MAX["links"])
        self.link.setText(tr("Link to ", "Связать с ") + MAX["links"].get(k, "") + ".png")
        self.link.setChecked(bool(a.link))
        self.effect.setVisible(k in ("select", "white", "dead"))
        self.effect.setText(
            tr("White silhouette", "Белый силуэт") if k == "white" else tr("Red cross", "Крест")
        )
        self.effect.setChecked(bool(a.effect))
        self.cross_btn.setVisible(a.effect == "cross")
        self.generate.setVisible(k == "dead")
        self.pixels.setVisible(k in PIXEL)
        t = a.t
        self.mode.setCurrentIndex(self.modes.index(t.mode))
        self.scale.setValue(t.scale * 100)
        self.x.setValue(t.x)
        self.y.setValue(t.y)
        self.angle.setValue(t.angle)
        self.h.setChecked(t.flip_x)
        self.v.setChecked(t.flip_y)
        self.loading = False

    def toggle(self, v):
        if self.loading:
            return
        w = self.w
        if w.key in PARTS:
            from max_pump_sprite_studio.features.porting.sprite_mapper import choose_main

            w.p.emotion(w.eid).enabled = v
            if not w.p.emotion(w.p.main).enabled:
                choose_main(w.p, next((e.id for e in w.p.emotions if e.enabled), w.p.main))
        else:
            w.asset().enabled = v
        w.changed()

    def assign(self, index):
        if not self.loading:
            self.w.assign(self.source.itemData(index))

    def toggle_link(self, value):
        w = self.w
        k = w.key
        a = w.asset()
        if value:
            w.p.assets[k] = link_asset(k)
        else:
            # Freeze the linked composition as an independent, lossless PNG.
            from max_pump_sprite_studio.features.rendering.render_engine import render

            try:
                im = render(w.p, w.bank, a.link).image
                a.source = w.store_image(im, "snapshot-" + a.link + ".png")
                a.link = ""
            except (OSError, ValueError, OverflowError) as error:
                self.link.setChecked(True)
                warn(w, error)
                return
        w.asset().edited = True
        w.changed()

    def toggle_effect(self, value):
        self.w.asset().effect = ("white" if self.w.key == "white" else "cross") if value else ""
        self.w.asset().edited = True
        self.w.changed()

    def dead(self):
        w = self.w
        e = w.p.emotion(w.p.main)
        if not e or not e.full.source:
            return warn(w, tr("Missing"))
        w.p.assets["dead"] = dead_asset(e.full.source)
        w.changed()

    def values(self):
        if self.loading:
            return
        t = self.w.asset().t
        t.scale = self.scale.value() / 100
        t.angle = self.angle.value()
        t.x = self.x.value()
        t.y = self.y.value()
        t.flip_x = self.h.isChecked()
        t.flip_y = self.v.isChecked()
        self.w.asset().edited = True
        self.w.changed(False)

    def preset(self, i):
        t = self.w.asset().t
        t.mode = self.modes[i]
        t.x = t.y = 0
        t.scale = 1
        t.align_x = t.align_y = "center"
        self.set_t(t)

    def align(self, key):
        t = self.w.asset().t
        if key in ("Left", "Center", "Right"):
            t.align_x = key.lower()
            t.x = 0
        if key in ("Top", "Center", "Bottom"):
            t.align_y = key.lower()
            t.y = 0
            if key == "Center":
                t.align_y = "middle"
        self.set_t(t)

    def set_t(self, t):
        self.w.asset().t = deepcopy(t)
        self.w.asset().edited = True
        self.w.changed(False)

    def copy(self):
        self.clipboard = deepcopy(self.w.asset().t)
        self.paste_btn.setEnabled(True)

    def paste(self):
        if self.clipboard:
            self.set_t(self.clipboard)
        else:
            warn(self.w, tr("Copy settings first", "Сначала скопируйте параметры"))

    def ask_fields(self, all_items):
        d = QDialog(self)
        d.setWindowTitle(tr("Apply"))
        form = QFormLayout(d)
        fields = []
        for title, keys in [
            (tr("Scale"), ["scale"]),
            ("X / Y", ["x", "y"]),
            (tr("Rotation"), ["angle"]),
            (tr("Mirror", "Отражение"), ["flip_x", "flip_y"]),
            (tr("Crop", "Обрезка"), ["crop"]),
            (tr("Framing", "Композиция"), ["mode", "align_x", "align_y"]),
        ]:
            check = QCheckBox(title)
            check.setChecked(True)
            fields.append((check, keys))
            form.addRow(check)
        form.addRow(okbar(d))
        if d.exec():
            self.apply(all_items, [k for check, keys in fields if check.isChecked() for k in keys])

    def apply(self, all_items, fields=None):
        w = self.w
        selected = w.gallery.selected()
        if not selected and not all_items:
            return warn(w, tr("Select emotions", "Выберите эмоции"))
        t = w.asset().t
        for e in w.p.emotions:
            if all_items or e.id in selected:
                a = getattr(e, w.key)
                if fields is None:
                    a.t = deepcopy(t)
                else:
                    for key in fields:
                        setattr(a.t, key, deepcopy(getattr(t, key)))
                if fields is None or fields:
                    a.edited = True
        w.changed()

    def form(self, name, params, colour=None):
        d = QDialog(self)
        d.setWindowTitle(name)
        layout = QFormLayout(d)
        d.setMinimumWidth(325)
        fields = {}
        for k, title, value, lo, hi, digits in params:
            fields[k] = spin(lo, hi, value, 1, digits)
            layout.addRow(title, fields[k])
        if colour:
            b = button(colour)

            def change():
                c = QColorDialog.getColor(QColor(b.text()), d)
                if c.isValid():
                    b.setText(c.name())

            b.clicked.connect(change)
            layout.addRow(tr("Color"), b)
        layout.addRow(okbar(d))
        if d.exec():
            out = {k: v.value() for k, v in fields.items()}
            if colour:
                out["color"] = b.text()
            return out

    def group(self):
        w = self.w
        g = w.p.groups[w.key]
        names = [
            ("scale", tr("Scale") + " ×", 0.01, 100, 3),
            ("x", "X", -100000, 100000, 0),
            ("y", "Y", -100000, 100000, 0),
            ("anchor", tr("Anchor X", "Привязка X") + " %", 0, 100, 1),
            ("baseline", tr("Baseline", "Линия низа") + " %", -1000, 1000, 1),
        ]
        if w.key == "portrait":
            names.append(("top", tr("Frame top", "Верх кадра") + " %", -100, 100, 2))
        data = self.form(tr(w.key.title()), [(k, n, g[k], a, b, c) for k, n, a, b, c in names])
        if data:
            g.update(data)
            w.p.framed = True
            w.changed(False)

    def crop(self):
        t = self.w.asset().t
        data = self.form(
            tr("Source margins (px)", "Обрезать от края исходника (px)"),
            [(i, tr(n), t.crop[i], 0, 100000, 0) for i, n in enumerate(("Left", "Top", "Right", "Bottom"))],
        )
        if data:
            t.crop = list(data.values())
            self.set_t(t)

    def cross(self):
        c = self.w.p.cross
        data = self.form(
            tr("Cross · 88 px", "Крест · 88 px"),
            [
                (k, tr(n), c[k], lo, hi, 0)
                for k, n, lo, hi in [
                    ("width", "Thickness", 1, 100),
                    ("opacity", "Opacity", 0, 255),
                    ("x", "X", -88, 88),
                    ("y", "Y", -88, 88),
                    ("span", tr("Radius", "Радиус"), 1, 128),
                ]
            ],
            c["color"],
        )
        if data:
            c.update(data)
            self.w.asset().edited = True
            self.w.changed(False)
