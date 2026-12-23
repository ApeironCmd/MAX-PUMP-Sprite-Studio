from PySide6.QtCore import QSize, QTimer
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

from max_pump_sprite_studio.core.models import MAX, PIXEL, token_for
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
    def __init__(self, parent, issues, p, export=False):
        super().__init__(parent)
        self.setWindowTitle(tr("Validate"))
        self.resize(650, 480)
        layout = QVBoxLayout(self)
        counts = [sum(i.level == level for i in issues) for level in ("Error", "Warning", "Info")]
        layout.addWidget(
            label(
                "     ".join(tr(k) + "   " + str(n) for k, n in zip(("Error", "Warning", "Info"), counts)),
                "brand",
            )
        )
        tabs = QTabWidget()
        layout.addWidget(tabs)
        view = QListWidget()
        tabs.addTab(view, tr("Validation", "Проверка"))
        for level, hue in zip(("Error", "Warning", "Info"), ("#ff8895", "#ffbd77", "#a1b3c5")):
            for i in issues:
                if i.level == level:
                    item = QListWidgetItem(f"{tr(level)}    {i.item}    {tr(i.message)}")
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
        if export and not counts[0]:
            layout.addWidget(okbar(self, tr("Export")))
        else:
            layout.addWidget(button(tr("Close"), self.reject))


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
            c = Canvas()
            other = Canvas()
            em = combo([f"{i + 1}   {e.name}" for i, e in enumerate(emotions)])
            em.setCurrentIndex(next((i for i, e in enumerate(emotions) if e.id == eid), 0))
            part = combo([tr("Full"), tr("Portrait")])
            onion = QCheckBox(tr("Onion skin"))

            def trial():
                n = em.currentIndex()
                k = ("full", "portrait")[part.currentIndex()]
                for view, num in [(c, n), (other, (n + 1) % len(emotions))]:
                    view.request(p, bank, k, emotions[num].id, p.main if onion.isChecked() else "")

            def move(delta):
                em.setCurrentIndex((em.currentIndex() + delta) % len(emotions))

            for s in (em.currentIndexChanged, part.currentIndexChanged, onion.toggled):
                s.connect(trial)
            tabs.addTab(
                col(
                    row(
                        tool("prev", tr("Previous pose", "Предыдущая поза"), lambda: move(-1)),
                        em,
                        tool("next", tr("Next pose", "Следующая поза"), lambda: move(1)),
                        part,
                        onion,
                        None,
                    ),
                    row(c, other),
                ),
                tr("Court"),
            )
            trial()
        for name in ("Voting", "Presentation"):
            keys = MAX["groups"][name]
            select = combo(keys)
            v = Canvas()
            select.currentIndexChanged.connect(lambda i, v=v, keys=keys: v.request(p, bank, keys[i]))
            v.request(p, bank, keys[0])
            tabs.addTab(col(row(select, None), v), tr(name))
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
