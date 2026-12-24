from PySide6.QtCore import QSignalBlocker, QSize, Qt, QTimer
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QDialog,
    QFormLayout,
    QLineEdit,
    QListView,
    QListWidget,
    QListWidgetItem,
    QPlainTextEdit,
    QTabWidget,
    QVBoxLayout,
)

from max_pump_sprite_studio.core.models import MAX, PARTS, PIXEL, token_for
from max_pump_sprite_studio.features.porting.repairs import proposals
from max_pump_sprite_studio.interfaces.gui.canvas import Canvas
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
)
from max_pump_sprite_studio.interfaces.gui.gallery import Thumbs


class Choose(QDialog):
    def __init__(self, parent, items):
        super().__init__(parent)
        self.setWindowTitle(tr("Character"))
        self.resize(760, 440)
        layout = QVBoxLayout(self)
        layout.addWidget(label(tr("Choose a character", "Выберите персонажа"), "brand"))
        self.list = QListView()
        m = Thumbs(self.list)
        self.list.setModel(m)
        self.list.setIconSize(QSize(78, 78))
        self.list.setUniformItemSizes(True)
        self.list.setHorizontalScrollMode(QAbstractItemView.ScrollPerPixel)
        m.reset_items(
            [
                (
                    i,
                    c.root.name
                    + "   ·   "
                    + c.kind
                    + "   ·   "
                    + str(len(c.files))
                    + " PNG\n"
                    + str(c.root)[-90:],
                    c.cover,
                    str(c.root),
                )
                for i, c in enumerate(items)
            ]
        )
        self.list.setCurrentIndex(m.index(0))
        self.list.doubleClicked.connect(self.accept)
        layout.addWidget(self.list)
        layout.addWidget(okbar(self, tr("Import")))


class Metadata(QDialog):
    def __init__(self, parent, p):
        super().__init__(parent)
        self.setWindowTitle(tr("Project"))
        self.setMinimumWidth(440)
        layout = QFormLayout(self)
        self.name = QLineEdit(p.name)
        self.token = QLineEdit(p.token)
        self.title = QLineEdit(p.addon["title"])
        self.kind = QLineEdit(p.addon["type"])
        self.tags = QLineEdit(", ".join(p.addon["tags"]))
        self.ignore = QLineEdit(", ".join(p.addon["ignore"]))
        layout.addRow(tr("Character"), self.name)
        layout.addRow(
            tr("Token", "Токен"),
            row(
                self.token,
                button(tr("Suggest", "Из имени"), lambda: self.token.setText(token_for(self.name.text()))),
            ),
        )
        layout.addRow("", label(tr("Recommended   a–z, 0–9, _", "Рекомендуется   a–z, 0–9, _"), "sub"))
        layout.addRow(label("addon.json", "section"))
        for k, b in [
            ("title", self.title),
            ("type", self.kind),
            ("tags", self.tags),
            ("ignore", self.ignore),
        ]:
            layout.addRow(k, b)
        layout.addRow(
            label(
                tr(
                    "Separate tags and ignore patterns with commas",
                    "Теги и исключения разделяются запятыми",
                ),
                "sub",
            )
        )
        self.orig = QCheckBox(
            tr("Keep original indices (gaps possible)", "Сохранить исходные номера (возможны пропуски)")
        )
        self.orig.setChecked(p.original_indices)
        layout.addRow(self.orig)
        layout.addRow(okbar(self))

        def update_name(s):
            if not self.token.isModified():
                self.token.setText(token_for(s))
            if not self.title.isModified():
                self.title.setText(s + " FOR MAX-PUMP")

        self.name.textEdited.connect(update_name)

    def apply(self, p):
        p.name = self.name.text().strip()
        p.token = self.token.text().strip()

        def entries(b):
            return [s.strip() for s in b.text().split(",") if s.strip()]

        p.addon = {
            "title": self.title.text(),
            "type": self.kind.text(),
            "tags": entries(self.tags),
            "ignore": entries(self.ignore),
        }
        p.original_indices = self.orig.isChecked()


class Report(QDialog):
    def __init__(self, parent, issues, p, export=False, pending=""):
        super().__init__(parent)
        self.setWindowTitle(tr("Auto Port", "Авто-Порт") if pending else tr("Validate"))
        self.resize(760, 550)
        layout = QVBoxLayout(self)
        self.repairs = []
        if pending:
            note = label(
                tr("Proposed Auto Port changes", "Авто-Порт предлагает изменить") + " · " + pending, "brand"
            )
            note.setWordWrap(True)
            layout.addWidget(note)
        fixes = {} if export else proposals(p, issues)
        counts = [sum(i.level == level for i in issues) for level in ("Error", "Warning", "Info")]
        layout.addWidget(
            label(
                "     ".join(tr(k) + "   " + str(n) for k, n in zip(("Error", "Warning", "Info"), counts)),
                "brand",
            )
        )
        if fixes:
            hint = label(
                tr(
                    "Check the fixes you want. Fitting a portrait may change the composition.",
                    "Отметьте нужные исправления. Если вписать портрет целиком, композиция изменится.",
                ),
                "sub",
            )
            hint.setWordWrap(True)
            layout.addWidget(hint)
        tabs = QTabWidget()
        layout.addWidget(tabs)
        view = QListWidget()
        self.view = view
        view.setObjectName("issues")
        view.setWordWrap(True)
        view.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        tabs.addTab(view, tr("Validation", "Проверка"))
        for level, hue in zip(("Error", "Warning", "Info"), ("#ff8895", "#ffbd77", "#a1b3c5")):
            for index, issue in enumerate(issues):
                if issue.level != level:
                    continue
                title = "   ·   ".join(filter(None, (tr(level), issue.item, tr(issue.message))))
                item = QListWidgetItem()
                if fix := fixes.get(index):
                    title += "\n→ " + tr(fix.action) + ("   " + fix.value if fix.value else "")
                    item.setCheckState(Qt.Unchecked)
                    self.repairs.append((item, fix))
                item.setText(title)
                item.setToolTip(title)
                item.setForeground(QColor(hue))
                view.addItem(item)
        numbers = p.numbers()
        text = QPlainTextEdit()
        text.setReadOnly(True)
        text.setPlainText(
            "\n".join(
                f"{e.index}   {e.name}     →    {numbers.get(e.id, '—')}   ·   {p.sources.get(e.full.source, '—')}"
                for e in p.emotions
            )
        )
        tabs.addTab(text, tr("Numbering", "Нумерация"))
        if pending or fixes:
            self.apply_btn = button("", self.accept, style="primary")
            select = button(tr("Select all"), self.toggle_repairs)
            select.setVisible(bool(fixes))
            layout.addWidget(row(select, None, button(tr("Cancel"), self.reject), self.apply_btn))

            def update_selection():
                n = len(self.selected_repairs())
                select.setText(tr("Clear selection", "Снять выбор") if n else tr("Select all"))
                self.apply_btn.setEnabled(bool(n or pending))
                action = (
                    tr("Apply Auto Port", "Применить Авто-Порт")
                    if pending
                    else tr("Fix selected", "Исправить выбранные")
                )
                suffix = (f"  + {n}" if n else "") if pending else f"  ({n})"
                self.apply_btn.setText(action + suffix)

            view.itemChanged.connect(update_selection)
            self.update_selection = update_selection
            update_selection()
        elif export and not counts[0]:
            layout.addWidget(okbar(self, tr("Export")))
        else:
            layout.addWidget(button(tr("Close"), self.reject))

    def selected_repairs(self):
        return [fix for item, fix in self.repairs if item.checkState() == Qt.Checked]

    def toggle_repairs(self):
        state = Qt.Unchecked if self.selected_repairs() else Qt.Checked
        with QSignalBlocker(self.view):
            for item, _ in self.repairs:
                item.setCheckState(state)
        self.update_selection()


def voting_preview(p, bank):
    views = {key: Canvas() for key in MAX["groups"]["Voting"]}
    panels = []
    for key, view in views.items():
        w, h = MAX["sizes"][key]
        title = row(label(f"{key}.png", "section"), None, label(f"{w} × {h} px", "sub"))
        panels.append(col(title, view, gap=4))

    icons = (views["logo"], views["select"])
    preset = 2

    def scale_icons(value):
        nonlocal preset
        preset = value
        for icon in icons:
            icon.scale_icon(value)

    buttons = []
    for value, text in ((1, "1:1"), (2, "2×"), ("fit", tr("Fit"))):
        b = button(text, lambda value=value: scale_icons(value), style="part")
        b.setCheckable(True)
        b.setAutoExclusive(True)
        b.setChecked(value == preset)
        buttons.append(b)

    # Either icon can finish rendering after the user has changed the scale.
    for icon in icons:
        icon.ready.connect(lambda _, icon=icon: icon.scale_icon(preset))
    for key, view in views.items():
        view.request(p, bank, key)
    controls = row(label(tr("Scale logo and select", "Масштаб logo и select"), "sub"), *buttons, None)
    return col(6, controls, row(*panels))


class Preview(QDialog):
    def __init__(self, parent, p, bank, eid):
        super().__init__(parent)
        self.setWindowTitle(tr("Preview"))
        self.resize(940, 680)
        layout = QVBoxLayout(self)
        layout.addWidget(
            label(
                tr(
                    "The layout may differ in game",
                    "В игре расположение спрайтов может отличаться",
                ),
                "sub",
            )
        )
        tabs = QTabWidget()
        layout.addWidget(tabs)
        self.timer = QTimer(self)
        self.frame = 0
        emotions = [e for e in p.emotions if e.enabled]
        if emotions:
            numbers = p.numbers()
            self.pair_mode = button(tr("Sprite and icon", "Спрайт и иконка"), style="part")
            self.compare_mode = button(tr("Compare poses", "Сравнение поз"), style="part")
            for b in (self.pair_mode, self.compare_mode):
                b.setCheckable(True)
                b.setAutoExclusive(True)
            self.pair_mode.setChecked(True)
            if len(emotions) == 1:
                self.compare_mode.setEnabled(False)
                self.compare_mode.setToolTip(tr("Enable a second pose", "Включите ещё одну позу"))
            em = combo([f"{numbers[e.id]}   {e.name}" for e in emotions])
            em.setSizeAdjustPolicy(em.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
            em.setMinimumContentsLength(16)
            em.setCurrentIndex(next((i for i, e in enumerate(emotions) if e.id == eid), 0))
            self.compare_part = combo([tr("Full"), tr("Portrait")])
            onion = QCheckBox(tr("Onion skin"))
            self.emoji_views = (Canvas(), Canvas())
            titles = [label("", "section") for _ in self.emoji_views]
            files = [label("", "sub") for _ in self.emoji_views]
            panels = []
            for title, file, canvas in zip(titles, files, self.emoji_views):
                title.setMaximumWidth(260)
                panels.append(col(row(title, file, None), canvas, gap=2))

            def trial():
                n = em.currentIndex()
                compare = self.compare_mode.isChecked()
                self.compare_part.setVisible(compare)
                if compare:
                    k = ("full", "portrait")[self.compare_part.currentIndex()]
                    frames = ((emotions[n], k), (emotions[(n + 1) % len(emotions)], k))
                else:
                    frames = ((emotions[n], "full"), (emotions[n], "portrait"))
                for i, (emotion, key) in enumerate(frames):
                    caption = tr("Sprite", "Спрайт") if key == "full" else tr("Icon", "Иконка")
                    title = titles[i]
                    title.setText(
                        title.fontMetrics().elidedText(emotion.name, Qt.ElideRight, title.maximumWidth())
                        if compare
                        else caption
                    )
                    title.setToolTip(emotion.name)
                    files[i].setText(PARTS[key].format(n=numbers[emotion.id]))
                    self.emoji_views[i].request(
                        p, bank, key, emotion.id, p.main if onion.isChecked() else ""
                    )

            def move(delta):
                em.setCurrentIndex((em.currentIndex() + delta) % len(emotions))

            for s in (
                em.currentIndexChanged,
                self.compare_mode.toggled,
                self.compare_part.currentIndexChanged,
                onion.toggled,
            ):
                s.connect(trial)
            tabs.addTab(
                col(
                    6,
                    row(
                        self.pair_mode,
                        self.compare_mode,
                        8,
                        tool("prev", tr("Previous pose", "Предыдущая поза"), lambda: move(-1)),
                        em,
                        tool("next", tr("Next pose", "Следующая поза"), lambda: move(1)),
                        self.compare_part,
                        None,
                        onion,
                    ),
                    row(*panels),
                ),
                "Emoji · " + tr("Player && Court", "Игрок и Суд"),
            )
            trial()
        tabs.addTab(voting_preview(p, bank), tr("Voting"))
        keys = MAX["groups"]["Presentation"]
        select = combo(keys)
        v = Canvas()
        select.currentIndexChanged.connect(lambda i: v.request(p, bank, keys[i]))
        v.request(p, bank, keys[0])
        tabs.addTab(col(row(select, None), v), tr("Presentation"))
        vpx = Canvas()
        vpx.absolute = True
        vpx.zoom = 3
        mode = combo([tr("Static"), tr("Run"), "run_1", "run_2"])
        fps = spin(1, 60, 6)
        scale = spin(1, 16, 3)

        def tick():
            self.frame = 1 - self.frame
            vpx.request(p, bank, ["pixel", PIXEL[self.frame + 1], "run_1", "run_2"][mode.currentIndex()])
            if self.timer.isActive():
                vpx.timer.start(0)

        def play():
            self.timer.stop()
            if mode.currentIndex() == 1 and tabs.currentWidget() == pixel_tab:
                self.timer.start(1000 // fps.value())
            tick()

        def resize(value):
            vpx.zoom = value
            vpx.update()

        pixel_tab = col(row(mode, label("FPS"), fps, label("×"), scale, None), vpx)
        tabs.addTab(pixel_tab, tr("Pixel scenes"))
        mode.currentIndexChanged.connect(play)
        fps.valueChanged.connect(play)
        tabs.currentChanged.connect(play)
        scale.valueChanged.connect(resize)
        play()
        layout.addWidget(button(tr("Close"), self.accept))
