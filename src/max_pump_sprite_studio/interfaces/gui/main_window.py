import json
import tempfile
from copy import deepcopy
from pathlib import Path
from zipfile import BadZipFile

from PySide6.QtCore import QSize, QStandardPaths, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QIcon, QKeySequence, QPixmap, QShortcut
from PySide6.QtWidgets import (
    QCheckBox,
    QInputDialog,
    QLineEdit,
    QMainWindow,
    QMenu,
    QSizePolicy,
    QSplitter,
    QStackedWidget,
    QTabWidget,
    QTreeWidget,
    QTreeWidgetItem,
)

from max_pump_sprite_studio.core.models import MAX, PARTS, PIXEL, Project, uid
from max_pump_sprite_studio.features.exporting.validator import structure
from max_pump_sprite_studio.features.porting.sprite_mapper import add_pair, choose_main
from max_pump_sprite_studio.infrastructure.storage.project_manager import demo_icon
from max_pump_sprite_studio.interfaces.gui.canvas import Canvas
from max_pump_sprite_studio.interfaces.gui.common import (
    ROOT,
    ask,
    button,
    col,
    combo,
    icon,
    label,
    row,
    spin,
    tool,
    tr,
    warn,
)
from max_pump_sprite_studio.interfaces.gui.dialogs import Preview
from max_pump_sprite_studio.interfaces.gui.files import Files
from max_pump_sprite_studio.interfaces.gui.gallery import Gallery
from max_pump_sprite_studio.interfaces.gui.inspector import Inspector

from . import common


class Window(Files, QMainWindow):
    def __init__(self, home=None):
        super().__init__()
        self.setWindowIcon(QIcon(str(ROOT / "assets/studio.svg")))
        self.setAcceptDrops(True)
        self.resize(1380, 870)
        self.banner = QPixmap(str(ROOT / "assets/skeletea.png"))
        self.session = tempfile.TemporaryDirectory(prefix="mps-", ignore_cleanup_errors=True)
        self.tmp = Path(self.session.name)
        self.home = home or Path(QStandardPaths.writableLocation(QStandardPaths.AppLocalDataLocation))
        self.home.mkdir(exist_ok=True, parents=True)
        try:
            self.settings = json.loads((self.home / "settings.json").read_text("utf8"))
        except (ValueError, OSError):
            self.settings = {}
        common.LANG = self.settings.get("lang", "ru")
        self.p = None
        self.saving = False
        self.dirty = False
        self.recovery = None
        self.last_auto = ""
        self.autosave_timer = QTimer(self, interval=45000)
        self.autosave_timer.timeout.connect(self.autosave)
        self.build()
        for seq, fn in [
            ("Ctrl+O", self.open),
            ("Ctrl+N", self.new),
            ("Ctrl+S", self.save_file),
            ("Ctrl+Shift+S", lambda: self.save_file(True)),
            ("Ctrl+Z", lambda: self.history(False)),
            ("Ctrl+Y", lambda: self.history(True)),
            ("Ctrl+E", self.export_menu),
            ("F5", self.preview),
        ]:
            shortcut = QShortcut(QKeySequence(seq), self)
            shortcut.activated.connect(fn)

    def build(self):
        from PySide6.QtCore import QLibraryInfo, QTranslator
        from PySide6.QtWidgets import QApplication

        if hasattr(self, "translator"):
            QApplication.removeTranslator(self.translator)
        self.translator = QTranslator(self)
        if common.LANG == "ru" and self.translator.load(
            "qtbase_ru", QLibraryInfo.path(QLibraryInfo.TranslationsPath)
        ):
            QApplication.installTranslator(self.translator)
        self.refreshing = True
        self.setWindowTitle("MAX-PUMP Sprite Studio")
        self.stack = QStackedWidget()
        self.start = self.start_page()
        self.stack.addWidget(self.start)
        self.toolbar = self.topbar()
        self.split = QSplitter(Qt.Horizontal)
        self.middle = QSplitter(Qt.Vertical)
        self.middle.addWidget(self.editor())
        self.middle.addWidget(self.galleries())
        self.middle.setStretchFactor(0, 1)
        self.middle.setSizes([544, 216])
        self.middle.setChildrenCollapsible(False)
        self.inspector = Inspector(self)
        self.split.addWidget(self.sidebar())
        self.split.addWidget(self.middle)
        self.split.addWidget(self.inspector)
        self.split.setSizes(self.settings.get("sizes", [224, 812, 344]))
        self.split.setStretchFactor(1, 1)
        self.split.setChildrenCollapsible(False)
        self.stack.addWidget(self.split)
        self.setCentralWidget(col(self.toolbar, self.stack, gap=0))
        self.toolbar.setVisible(bool(self.p))
        self.refreshing = False
        if self.p:
            self.stack.setCurrentIndex(1)
            self.refresh()
        self.rebuild_recent()

    def switch(self):
        common.LANG = "en" if common.LANG == "ru" else "ru"
        self.settings["lang"] = common.LANG
        self.write_settings()
        self.build()

    def lang_button(self):
        return button("EN" if common.LANG == "ru" else "RU", self.switch, style="ghost")

    def start_page(self):
        self.cover = label("")
        self.cover.setAccessibleName("MAX-PUMP Sprite Studio")
        self.cover.setAlignment(Qt.AlignCenter)
        self.cover.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.recent_list = col(gap=0)
        actions = col(
            label(tr("Project"), "brand"),
            button(
                tr("Import Shinri Trial", "Импорт Shinri Trial"),
                lambda: self.import_menu("Shinri Trial"),
                "port",
                "import",
            ),
            button(
                tr("Import MAX-PUMP", "Импорт MAX-PUMP"),
                lambda: self.import_menu("MAX-PUMP"),
                "layers",
                "start",
            ),
            button(tr("New project"), self.new, "plus", "start"),
            button(tr("Open project"), self.open, "open", "start"),
            None,
        )
        self.demo_btn = button(
            tr("Open Skeleton demo", "Открыть демо со Скелетом"), self.open_demo, "play", "demo"
        )
        self.demo_btn.setToolTip(
            tr(
                "Edit poses and pixel frames, then save your own copy",
                "Меняйте позы и пиксельные кадры, затем сохраните свою копию",
            )
        )
        preview = QPixmap()
        try:
            if preview.loadFromData(demo_icon(), "PNG"):
                self.demo_btn.setIcon(QIcon(preview))
                self.demo_btn.setIconSize(QSize(48, 48))
        except (OSError, BadZipFile, KeyError, ValueError):
            # Keep the editor usable if optional demo data is missing from an installation.
            self.demo_btn.setEnabled(False)
            self.demo_btn.setToolTip(tr("Demo unavailable", "Файл демо недоступен"))
        history = col(label(tr("Recent projects"), "brand"), self.recent_list, None, self.demo_btn)
        columns = row(actions, history, gap=40)
        columns.layout().setStretch(0, 5)
        columns.layout().setStretch(1, 6)
        self.welcome = col(
            self.cover,
            columns,
            row(
                label(
                    tr(
                        "Drop a folder, ZIP, RAR, PNG or .mpsproject here",
                        "Перетащите сюда папку, ZIP, RAR, PNG или .mpsproject",
                    ),
                    "sub",
                ),
                None,
                self.lang_button(),
            ),
            gap=20,
        )
        page = col(None, row(None, self.welcome, None), None, gap=0)
        page.setObjectName("home")
        self.size_cover()
        return page

    def size_cover(self):
        width = max(600, min(912, self.width() - 64, (self.height() - 340) * 3))
        if (
            self.welcome.width() == width
            and not self.cover.pixmap().isNull()
            and self.cover.pixmap().devicePixelRatio() == self.devicePixelRatioF()
        ):
            return
        self.welcome.setFixedWidth(width)
        self.cover.setFixedHeight(width // 3)
        if not self.banner.isNull():
            ratio = self.devicePixelRatioF()
            pix = self.banner.scaledToWidth(round(width * ratio), Qt.SmoothTransformation)
            pix.setDevicePixelRatio(ratio)
            self.cover.setPixmap(pix)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if not self.p and hasattr(self, "cover"):
            self.size_cover()

    def rebuild_recent(self):
        layout = self.recent_list.layout()
        while layout.count():
            layout.takeAt(0).widget().deleteLater()
        for path in self.settings.get("recent", [])[:5]:
            title = Path(path).name
            b = button("", lambda path=path: self.open(path), "clock", "recent")
            b.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
            b.setText(b.fontMetrics().elidedText(title, Qt.ElideMiddle, 244).replace("&", "&&"))
            b.setToolTip(path)
            layout.addWidget(b)
        if not layout.count():
            hint = label(tr("Saved projects will appear here", "Здесь появятся сохранённые проекты"), "sub")
            hint.setWordWrap(True)
            layout.addWidget(hint)

    def topbar(self):
        file = button(tr("Project"), style="ghost")
        m = QMenu(file)
        for text, fn in [
            (tr("New project"), self.new),
            (tr("Open project"), self.open),
            (tr("Open Skeleton demo", "Открыть демо со Скелетом"), self.open_demo),
            (tr("Import"), self.import_menu),
            (tr("Save as…"), lambda: self.save_file(True)),
            (tr("Settings"), self.metadata),
        ]:
            m.addAction(text, lambda checked=False, fn=fn: fn())
        file.setMenu(m)
        logo = label("")
        logo.setPixmap(self.windowIcon().pixmap(36, 36))
        self.undo_btn = tool("undo", tr("Undo"), lambda: self.history(False))
        self.undo_btn.setToolTip(tr("Undo") + "   Ctrl+Z")
        self.redo_btn = tool("redo", tr("Redo"), lambda: self.history(True))
        self.redo_btn.setToolTip(tr("Redo") + "   Ctrl+Y")
        for control in (self.undo_btn, self.redo_btn):
            control.setObjectName("ghost")
        bar = row(
            logo,
            label("MAX-PUMP", "brand"),
            8,
            file,
            self.undo_btn,
            self.redo_btn,
            None,
            button(tr("Save"), self.save_file, "save", "ghost"),
            button("Auto Port", self.port, "port", "ghost"),
            button(tr("Preview"), self.preview, "play", "ghost"),
            button(tr("Validate"), self.check, "check", "ghost"),
            button(tr("Export"), self.export_menu, "export", "primary"),
            self.lang_button(),
            pad=8,
            gap=4,
        )
        bar.setObjectName("toolbar")
        return bar

    def sidebar(self):
        self.name_btn = button("", self.metadata, "edit")
        self.name_btn.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.setIndentation(24)
        self.tree.setRootIsDecorated(False)
        self.tree.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.nodes = {}
        icons = {
            "Court": "court",
            "Voting": "vote",
            "Presentation": "frame",
            "Core": "layers",
            "Pixel scenes": "pixel",
        }
        for group, keys in MAX["groups"].items():
            parent = QTreeWidgetItem(self.tree, [tr(group)])
            parent.setForeground(0, QColor("#a1b3c5"))
            parent.setIcon(0, icon(icons[group], "#a1b3c5"))
            f = parent.font(0)
            f.setWeight(QFont.DemiBold)
            f.setPixelSize(13)
            parent.setFont(0, f)
            parent.setFlags(Qt.ItemIsEnabled)
            for k in (["full", "portrait"] if group == "Court" else []) + keys:
                item = QTreeWidgetItem(parent, [tr(k.title()) if k in PARTS else k + ".png"])
                item.setData(0, Qt.UserRole, k)
                self.nodes[k] = item
            parent.setExpanded(True)
        self.tree.currentItemChanged.connect(self.tree_change)
        side = col(self.name_btn, self.tree, button(tr("Pixel editor"), self.pixel_editor, "pixel"), pad=8)
        side.setMinimumWidth(200)
        return side

    def tree_change(self, item, previous):
        if self.refreshing or not item or not self.p:
            return
        key = item.data(0, Qt.UserRole)
        if not key:
            return
        self.key = key
        self.original.setChecked(False)
        self.canvas.reset_view()
        self.view_scale.setValue(100)
        self.refresh(False)

    def editor(self):
        self.canvas = Canvas()
        self.canvas.moved.connect(self.drag_image)
        self.canvas.ready.connect(self.render_info)
        self.view_scale = spin(10, 1600, 100, 10)
        self.view_scale.setSuffix("%")
        self.view_scale.valueChanged.connect(self.zoom)
        self.canvas.zoomed.connect(lambda z: self.view_scale.setValue(round(z * 100)))
        self.bg = combo(
            [tr("Checker", "Шахматы"), tr("White", "Белый"), tr("Black", "Чёрный"), tr("Grey", "Серый")]
        )
        self.guides = QCheckBox(tr("Guides", "Сетка"))
        self.onion = QCheckBox(tr("Onion skin"))
        self.guides.toggled.connect(self.overlay)
        self.bg.currentIndexChanged.connect(self.overlay)
        self.onion.toggled.connect(self.draw)
        self.caption = label("", "section")
        self.clip = label("", "alert")
        self.detail = label("", "sub")
        self.detail.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.original = button(tr("Original", "Оригинал"), self.draw)
        self.original.setCheckable(True)
        return col(
            row(
                self.caption, None, self.original, self.guides, self.onion, self.bg, self.view_scale, pad=8
            ),
            self.canvas,
            row(self.detail, self.clip, pad=4),
            gap=0,
        )

    def galleries(self):
        self.tabs = QTabWidget()
        self.gallery = Gallery(True)
        self.sources = Gallery()
        self.search = QLineEdit()
        self.search.setPlaceholderText(tr("Name or number", "Имя или номер"))
        self.search.setMaximumWidth(184)
        self.search.textChanged.connect(self.fill_gallery)
        self.gallery.selectionModel().currentChanged.connect(self.gallery_click)
        self.gallery.clicked.connect(self.gallery_click)
        self.gallery.moved.connect(self.reorder)
        self.gallery.setContextMenuPolicy(Qt.CustomContextMenu)
        self.gallery.customContextMenuRequested.connect(self.emo_menu)
        self.gallery.doubleClicked.connect(lambda i: self.edit_selection("Rename"))
        self.sources.doubleClicked.connect(lambda i: self.assign(self.sources.key(i)))
        self.sources.clicked.connect(lambda i: self.show_source(self.sources.key(i)))
        self.tabs.currentChanged.connect(self.draw)
        bar = row(
            self.search,
            button(tr("Add"), self.add_files, "plus"),
            button(tr("Main", "Основная"), self.make_main),
            button(tr("Duplicate"), lambda: self.edit_selection("Duplicate")),
            button(tr("Actions…", "Действия…"), self.emo_menu),
            None,
            pad=8,
        )
        self.tabs.addTab(col(bar, self.gallery, gap=0), tr("Emotions"))
        self.tabs.addTab(
            col(
                row(
                    button(tr("Import"), lambda: self.add_files(emotions=False), "plus"),
                    button(tr("Assign", "Назначить"), self.assign_selected),
                    button(tr("Add emotion", "Добавить эмоцию"), self.source_emotion),
                    None,
                    pad=8,
                ),
                self.sources,
                gap=0,
            ),
            tr("Sources"),
        )
        return self.tabs

    def asset(self):
        if not self.p or (self.key in PARTS and not self.p.emotion(self.eid)):
            return None
        return self.p.asset(self.key, self.eid)

    def title_update(self):
        self.setWindowTitle(("* " if self.dirty else "") + self.p.name + "   /   MAX-PUMP Sprite Studio")
        self.name_btn.setText(self.p.token[:21] or tr("Settings"))
        self.undo_btn.setEnabled(bool(self.undo_stack))
        self.redo_btn.setEnabled(bool(self.redo_stack))

    def refresh(self, reload=True):
        self.refreshing = True
        if not self.p.emotion(self.eid):
            self.eid = self.p.main
        self.title_update()
        self.tree.setCurrentItem(self.nodes[self.key])
        for k, it in self.nodes.items():
            a = None if k in PARTS and not self.eid else self.p.asset(k, self.eid)
            status = a.status(k) if a else "Missing"
            if k in PARTS and self.eid and not self.p.emotion(self.eid).enabled:
                status = "Disabled"
            it.setToolTip(0, tr(status))
            hue = {
                "Missing": "#eb9c89",
                "Placeholder": "#ecbf79",
                "Disabled": "#8b9bac",
                "Optional": "#a1b3c5",
                "Manually edited": "#7ed8ba",
                "Needs review": "#ebc48e",
            }.get(status, "#e5edf5")
            it.setForeground(0, QColor(hue))
        if reload:
            self.fill_gallery()
            self.sources.fill(
                [(sid, Path(name).stem, self.bank / sid, name) for sid, name in self.p.sources.items()]
            )
        self.inspector.fill()
        self.refreshing = False
        self.report_counts(structure(self.p), True)
        self.draw()

    def report_counts(self, issues, preliminary=False):
        count = len(self.p.numbers())
        msg = f"{self.p.kind}     /     {tr('Emotions')}  {count}/{len(self.p.emotions)}      "
        msg += tr("Structure", "Структура") if preliminary else tr("Validation", "Проверка")
        for level in ("Error", "Warning"):
            msg += f"    {tr(level)}   {sum(i.level == level for i in issues)}"
        errors = any(i.level == "Error" for i in issues)
        if not preliminary:
            msg += "      ·      " + (
                tr("Blocked", "Экспорт заблокирован")
                if errors
                else tr("Export available", "Экспорт доступен")
            )
        self.statusBar().showMessage(msg)

    def changed(self, reload=True):
        snapshot = self.p.dump()
        if snapshot != self.current:
            self.undo_stack.append(self.current)
            self.undo_stack = self.undo_stack[-60:]
            self.redo_stack = []
            self.current = snapshot
            self.dirty = self.saved != snapshot
        self.refresh(reload)

    def history(self, redo):
        if not self.p:
            return
        prev, next_ = (self.redo_stack, self.undo_stack) if redo else (self.undo_stack, self.redo_stack)
        if not prev:
            return
        next_.append(self.current)
        self.current = prev.pop()
        self.p = Project.load(self.current)
        self.dirty = self.saved != self.current
        self.refresh()

    def render_info(self, info):
        self.clip.setText(tr("Clipped pixels") if info and info.clipped else "")
        if info:
            x, y, w, h = info.rect
            self.detail.setText(
                f"{info.image.width} × {info.image.height} px    ·    X {x}   Y {y}    ·    {w} × {h}"
            )
        else:
            self.detail.setText("")

    def draw(self):
        if self.refreshing or not self.p:
            return
        a = self.asset()
        k = self.key
        if k in PARTS:
            n = self.p.numbers().get(self.eid, "—")
            text = MAX["parts"][k].format(n=n)
        else:
            text = k + ".png"
        self.caption.setText(text)
        self.onion.setEnabled(k in PARTS or k in PIXEL)
        self.original.setEnabled(bool(a and a.source))
        if self.original.isChecked() and a and a.source:
            return self.show_source(a.source)
        onion = ""
        if self.onion.isChecked():
            if k in PARTS:
                onion = self.p.main
            if k in PIXEL:
                onion = PIXEL[PIXEL.index(k) - 1]
        if a:
            self.canvas.request(self.p, self.bank, k, self.eid, onion)
        else:
            self.canvas.ticket += 1
            self.canvas.image = self.canvas.ghost = self.canvas.box = None
            self.canvas.message = tr("Add emotion", "Добавьте эмоцию")
            self.canvas.update()

    def show_source(self, sid):
        if not sid:
            return
        self.caption.setText(tr("Source"))
        self.canvas.request(self.p, self.bank, self.key, source=sid)

    def drag_image(self, x, y):
        if not self.asset() or self.caption.text() == tr("Source"):
            return
        a = self.asset()
        a.t.x += x
        a.t.y += y
        a.edited = True
        self.changed(False)

    def zoom(self, v):
        self.canvas.zoom = v / 100
        self.canvas.update()

    def overlay(self):
        self.canvas.bg = self.bg.currentIndex()
        self.canvas.guides = self.guides.isChecked()
        self.canvas.update()

    def fill_gallery(self):
        if not self.p:
            return
        was = self.refreshing
        self.refreshing = True
        match = self.search.text().lower().strip()
        numbers = self.p.numbers()
        selected = self.gallery.selected()
        if self.eid not in selected:
            selected = [self.eid]
        items = []
        for i, e in enumerate(self.p.emotions):
            n = numbers.get(e.id, "×")
            name = f"{'★ ' if self.p.main == e.id else ''}{n}  {e.name}"
            if match not in f"{name} {e.index}".lower():
                continue
            s = e.full.source or e.portrait.source
            items.append((e.id, name, self.bank / s if s else None, f"{e.index} → {n}   {e.name}"))
        self.gallery.fill(items, selected)
        self.tabs.setTabText(0, tr("Emotions") + "   " + str(len(items)))
        self.tabs.setTabText(1, tr("Sources") + "   " + str(len(self.p.sources)))
        self.refreshing = was

    def gallery_click(self, index, *args):
        if self.refreshing or not index.isValid():
            return
        self.eid = self.gallery.key(index)
        if self.key not in PARTS:
            self.key = "full"
        self.refresh(False)

    def reorder(self, ids, before):
        if before in ids or not ids:
            return
        moving = [e for e in self.p.emotions if e.id in ids]
        rest = [e for e in self.p.emotions if e.id not in ids]
        pos = next((i for i, e in enumerate(rest) if e.id == before), len(rest))
        self.p.emotions = rest[:pos] + moving + rest[pos:]
        self.changed()

    def emo_menu(self, *args):
        from PySide6.QtGui import QCursor

        menu = QMenu(self)
        for key in ["Rename", "Enable", "Disable", "Select all", "Delete"]:
            menu.addAction(tr(key), lambda checked=False, key=key: self.edit_selection(key))
        menu.exec(QCursor.pos())
        menu.deleteLater()

    def edit_selection(self, key):
        if key == "Select all":
            return self.gallery.selectAll()
        ids = self.gallery.selected()
        if not ids:
            return
        p = self.p
        if key == "Rename":
            e = p.emotion(self.eid)
            value, ok = QInputDialog.getText(self, tr("Rename"), tr("Emotions"), text=e.name)
            if not ok:
                return
            e.name = value
        if key == "Delete" and not ask(self, tr("Delete selected emotions?", "Удалить выделенные эмоции?")):
            return
        result = []
        n = max((e.index for e in p.emotions), default=0)
        for e in p.emotions:
            if e.id in ids:
                if key == "Delete":
                    continue
                if key == "Duplicate":
                    result.append(e)
                    e = deepcopy(e)
                    n += 1
                    e.id = uid()
                    e.index = n
                    e.name += " +"
                    self.eid = e.id
                if key in ("Enable", "Disable"):
                    e.enabled = key == "Enable"
            result.append(e)
        p.emotions = result
        if not p.emotion(p.main) or (not p.emotion(p.main).enabled and any(e.enabled for e in result)):
            choose_main(p, next((e.id for e in result if e.enabled), result[0].id if result else ""))
        self.changed()

    def make_main(self):
        e = self.p.emotion(self.eid)
        if e:
            e.enabled = True
            choose_main(self.p, self.eid)
            self.changed()

    def assign_selected(self):
        if self.sources.selected():
            self.assign(self.sources.selected()[0])
        else:
            warn(self, tr("Select an image", "Выберите изображение"))

    def source_emotion(self):
        ids = self.sources.selected()
        if not ids:
            return warn(self, tr("Select an image", "Выберите изображение"))
        for sid in ids:
            self.eid = add_pair(self.p, sid).id
        self.key = "full"
        self.search.clear()
        self.tabs.setCurrentIndex(0)
        self.changed()

    def preview(self):
        if not self.p:
            return
        d = Preview(self, self.p, self.bank, self.eid)
        d.exec()
        d.timer.stop()
        d.deleteLater()
