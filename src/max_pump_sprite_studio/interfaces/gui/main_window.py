import json
import tempfile
from copy import deepcopy
from pathlib import Path
from zipfile import BadZipFile

from PySide6.QtCore import QSize, QStandardPaths, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QIcon, QKeySequence, QPixmap, QShortcut
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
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
    QVBoxLayout,
)

from max_pump_sprite_studio.config import AKANE_PROJECT, DEMO_PROJECT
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
    okbar,
    row,
    spin,
    tool,
    tr,
    warn,
)
from max_pump_sprite_studio.interfaces.gui.dialogs import Preview
from max_pump_sprite_studio.interfaces.gui.files import Files
from max_pump_sprite_studio.interfaces.gui.gallery import Gallery, PairPreview
from max_pump_sprite_studio.interfaces.gui.inspector import Inspector

from . import common

SAVE_KEY = "Ctrl+S"
PREVIEW_KEY = "F5"
EXPORT_KEY = "Ctrl+E"
UNDO_KEY = "Ctrl+Z"
REDO_KEY = "Ctrl+Y"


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
        if not isinstance(self.settings, dict):
            self.settings = {}
        for key, low, high in (("autosave_seconds", 15, 600), ("background", 0, 3)):
            if key in self.settings and (
                type(self.settings[key]) is not int or not low <= self.settings[key] <= high
            ):
                del self.settings[key]
        common.LANG = self.settings.get("lang", "ru")
        self.project_shortcuts = []
        self.p = None
        self.saving = False
        self.dirty = False
        self.recovery = None
        self.last_auto = ""
        self.autosave_timer = QTimer(self, interval=self.settings.get("autosave_seconds", 45) * 1000)
        self.autosave_timer.timeout.connect(self.autosave)
        self.preview_timer = QTimer(self, singleShot=True, interval=200)
        self.preview_timer.timeout.connect(self.update_pair_preview)
        self.build()
        for seq, fn in [
            ("Ctrl+,", self.preferences),
            ("Ctrl+O", self.open),
            ("Ctrl+N", self.new),
            (SAVE_KEY, self.save_file),
            ("Ctrl+Shift+S", lambda: self.save_file(True)),
            (UNDO_KEY, lambda: self.history(False)),
            (REDO_KEY, lambda: self.history(True)),
            (EXPORT_KEY, self.export_menu),
            (PREVIEW_KEY, self.preview),
            ("Ctrl+Shift+E", self.edit_art),
        ]:
            shortcut = QShortcut(QKeySequence(seq), self)
            shortcut.activated.connect(fn)
            if seq not in ("Ctrl+,", "Ctrl+O", "Ctrl+N"):
                self.project_shortcuts.append(shortcut)
                shortcut.setEnabled(False)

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
        # The hidden cover should not set the editor minimum height.
        self.start.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)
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
        self.refreshing = False
        if self.p:
            self.show_editor()
            self.refresh()
        else:
            self.show_home()
        self.rebuild_recent()

    def show_home(self):
        self.stack.setCurrentWidget(self.start)
        self.toolbar.hide()
        self.statusBar().hide()
        for shortcut in self.project_shortcuts:
            shortcut.setEnabled(False)
        self.resume_btn.setVisible(bool(self.p))
        if self.p:
            self.rebuild_recent()
            name = self.path.name if self.path else self.p.token or tr("Untitled", "Без имени")
            self.resume_btn.setText(
                tr("Resume", "Продолжить")
                + "  ·  "
                + self.resume_btn.fontMetrics().elidedText(name, Qt.ElideMiddle, 150).replace("&", "&&")
                + (" *" if self.dirty else "")
            )
            self.resume_btn.setFocus()
        self.size_cover()

    def show_editor(self):
        self.stack.setCurrentWidget(self.split)
        self.toolbar.show()
        self.statusBar().show()
        for shortcut in self.project_shortcuts:
            shortcut.setEnabled(True)

    def switch(self):
        at_home = self.stack.currentWidget() == self.start
        self.settings["sizes"] = self.split.sizes()
        common.LANG = "en" if common.LANG == "ru" else "ru"
        self.settings["lang"] = common.LANG
        self.write_settings()
        self.build()
        if at_home and self.p:
            self.show_home()

    def settings_button(self):
        b = tool("settings", tr("Studio settings", "Настройки студии"), self.preferences)
        b.setObjectName("ghost")
        b.setToolTip(b.accessibleName() + "   Ctrl+,")
        return b

    def preferences(self):
        dialog = QDialog(self)
        dialog.setWindowTitle(tr("Studio settings", "Настройки студии"))
        layout = QVBoxLayout(dialog)
        layout.setContentsMargins(22, 18, 22, 18)
        layout.setSpacing(12)
        language = combo(["Русский", "English"])
        language.setCurrentIndex(int(common.LANG == "en"))
        interval = spin(15, 600, self.autosave_timer.interval() // 1000, 15)
        interval.setSuffix(tr(" sec", " сек"))
        background = combo([self.bg.itemText(i) for i in range(self.bg.count())])
        background.setCurrentIndex(self.bg.currentIndex())
        grid = QCheckBox(tr("Show guides", "Показывать сетку"))
        grid.setChecked(self.guides.isChecked())
        layout.addWidget(label(dialog.windowTitle(), "brand"))
        layout.addWidget(row(label(tr("Language", "Язык интерфейса")), None, language))
        layout.addWidget(
            row(label(tr("Recovery copy every", "Копия для восстановления каждые")), None, interval)
        )
        hint = label(
            tr(
                "Recovery copies do not replace saving your project.",
                "Копия для восстановления не заменяет сохранение проекта.",
            ),
            "sub",
        )
        hint.setWordWrap(True)
        layout.addWidget(hint)
        layout.addWidget(label(tr("Canvas", "Холст"), "section"))
        layout.addWidget(row(label(tr("Background", "Фон")), None, background))
        layout.addWidget(grid)
        layout.addSpacing(6)
        layout.addWidget(okbar(dialog))
        dialog.setMinimumWidth(440)
        if dialog.exec():
            self.settings.update(
                autosave_seconds=interval.value(),
                background=background.currentIndex(),
                guides=grid.isChecked(),
            )
            self.autosave_timer.setInterval(interval.value() * 1000)
            if language.currentIndex() != int(common.LANG == "en"):
                self.switch()
            else:
                self.bg.setCurrentIndex(background.currentIndex())
                self.guides.setChecked(grid.isChecked())
                self.write_settings()
        dialog.deleteLater()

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
        self.akane_btn = self.demo_button(
            AKANE_PROJECT, tr("Standard character", "Стандартный персонаж"), "Akane", 27
        )
        self.demo_btn = self.demo_button(
            DEMO_PROJECT, tr("Unique character", "Уникальный персонаж"), tr("Skeleton", "Скелет"), 8
        )
        self.resume_btn = button("", self.show_editor, "play", "part")
        self.resume_btn.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        history = col(self.resume_btn, label(tr("Recent projects"), "brand"), self.recent_list, None)
        columns = row(actions, history, gap=40)
        columns.layout().setStretch(0, 5)
        columns.layout().setStretch(1, 6)
        self.welcome = col(
            self.cover,
            columns,
            col(label(tr("Demos", "Демо"), "brand"), row(self.akane_btn, self.demo_btn, gap=16)),
            row(
                label(
                    tr(
                        "Drop a folder, ZIP, RAR, PNG, VTF or .mpsproject here",
                        "Перетащите сюда папку, ZIP, RAR, PNG, VTF или .mpsproject",
                    ),
                    "sub",
                ),
                None,
                button(tr("Updates", "Обновления"), self.check_updates, style="ghost"),
                self.settings_button(),
                self.lang_button(),
            ),
            gap=12,
        )
        page = col(None, row(None, self.welcome, None), None, gap=0)
        page.setObjectName("home")
        self.size_cover()
        return page

    def demo_button(self, path, category, name, count):
        title = f"{category}  ·  {name}"
        b = button(title + f"\n{count} emoji", lambda: self.open_demo(path), style="demo")
        b.setToolTip(tr("Open an editable copy", "Открыть копию для редактирования"))
        preview = QPixmap()
        try:
            if not preview.loadFromData(demo_icon(path), "PNG"):
                raise ValueError("Invalid preview")
            b.setIcon(QIcon(preview))
            b.setIconSize(QSize(48, 48))
        except (OSError, BadZipFile, KeyError, ValueError):
            b.setEnabled(False)
            b.setToolTip(tr("Demo unavailable", "Файл демо недоступен"))
        return b

    def size_cover(self):
        width = max(660, min(912, self.width() - 64, (self.height() - 400) * 3))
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
        if hasattr(self, "start") and self.stack.currentWidget() == self.start:
            self.size_cover()

    def rebuild_recent(self):
        layout = self.recent_list.layout()
        while layout.count():
            old = layout.takeAt(0).widget()
            old.hide()
            old.deleteLater()
        for path in self.settings.get("recent", [])[: 4 if self.p else 5]:
            title = Path(path).name
            action = (
                self.show_editor
                if self.p and self.path == Path(path)
                else lambda path=path: self.open(path)
            )
            b = button("", action, "clock", "recent")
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
            (tr("Standard character", "Стандартный персонаж") + " · Akane", self.akane_btn.click),
            (tr("Unique character · Skeleton", "Уникальный персонаж · Скелет"), self.demo_btn.click),
            (tr("Import"), self.import_menu),
            (tr("Save as…"), lambda: self.save_file(True)),
            (tr("Character settings", "Настройки персонажа"), self.metadata),
            (tr("Check for updates", "Проверить обновления"), self.check_updates),
        ]:
            m.addAction(text, lambda checked=False, fn=fn: fn())
        file.setMenu(m)
        self.logo = button("MAX-PUMP", self.show_home, style="brand")
        self.logo.setIcon(self.windowIcon())
        self.logo.setIconSize(QSize(36, 36))
        self.logo.setAccessibleName(tr("MAX-PUMP home", "MAX-PUMP · На главную"))
        self.logo.setToolTip(tr("Home · Right-click for settings", "На главную · ПКМ для настроек"))
        self.logo.setCursor(Qt.PointingHandCursor)
        self.logo.setContextMenuPolicy(Qt.CustomContextMenu)
        self.logo.customContextMenuRequested.connect(lambda _: self.preferences())
        self.logo_settings = self.settings_button()
        self.undo_btn = tool("undo", tr("Undo"), lambda: self.history(False))
        self.redo_btn = tool("redo", tr("Redo"), lambda: self.history(True))
        for control in (self.undo_btn, self.redo_btn):
            control.setObjectName("ghost")
        save = button(tr("Save"), self.save_file, "save", "ghost")
        port = button(tr("Auto Port", "Авто-Порт"), self.port, "port", "ghost")
        port.setToolTip(common.auto_port_title())
        preview = button(tr("Preview"), self.preview, "play", "ghost")
        export = button(tr("Export"), self.export_menu, "export", "primary")
        for control, key in (
            (self.undo_btn, UNDO_KEY),
            (self.redo_btn, REDO_KEY),
            (save, SAVE_KEY),
            (preview, PREVIEW_KEY),
            (export, EXPORT_KEY),
        ):
            control.setToolTip((control.text() or control.accessibleName()) + "   " + key)
        bar = row(
            self.logo,
            self.logo_settings,
            8,
            file,
            self.undo_btn,
            self.redo_btn,
            None,
            save,
            port,
            preview,
            button(tr("Validate"), self.check, "check", "ghost"),
            export,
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
            "Emoji": "emoji",
            "Court": "court",
            "Voting": "vote",
            "Presentation": "frame",
            "Core": "layers",
            "Pixel scenes": "pixel",
        }
        heading = common.heading_weight(self.tree.font(), QFont.DemiBold)
        for group, keys in {"Emoji": list(PARTS), **MAX["groups"]}.items():
            title = tr("Emoji · Player & Court", "Emoji · Игрок и Суд") if group == "Emoji" else tr(group)
            parent = QTreeWidgetItem(self.tree, [title])
            parent.setForeground(0, QColor("#a1b3c5"))
            parent.setIcon(0, icon(icons[group], "#a1b3c5"))
            parent.setFont(0, heading)
            parent.setFlags(Qt.ItemIsEnabled)
            for k in keys:
                item = QTreeWidgetItem(parent, [tr(k.title()) if k in PARTS else k + ".png"])
                item.setData(0, Qt.UserRole, k)
                self.nodes[k] = item
            parent.setExpanded(True)
        self.tree.currentItemChanged.connect(self.tree_change)
        side = col(
            self.name_btn,
            self.tree,
            button(
                tr("Draw a new pose", "Нарисовать позу"), lambda: self.edit_art("full", blank=True), "plus"
            ),
            button(tr("Pixel editor"), self.pixel_editor, "pixel"),
            pad=8,
        )
        side.setMinimumWidth(200)
        return side

    def tree_change(self, item, previous):
        if self.refreshing or not item or not self.p:
            return
        key = item.data(0, Qt.UserRole)
        if not key:
            return
        self.key = key
        if key in PARTS:
            self.tabs.setCurrentIndex(0)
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
        self.view_scale.setFixedWidth(80)
        self.view_scale.setAlignment(Qt.AlignRight)
        self.view_scale.valueChanged.connect(self.zoom)
        self.canvas.zoomed.connect(lambda z: self.view_scale.setValue(round(z * 100)))
        self.bg = combo(
            [tr("Checker", "Шахматы"), tr("White", "Белый"), tr("Black", "Чёрный"), tr("Grey", "Серый")]
        )
        self.guides = QCheckBox(tr("Guides", "Сетка"))
        self.onion = QCheckBox(tr("Onion skin"))
        self.bg.setCurrentIndex(self.settings.get("background", 0))
        self.guides.setChecked(self.settings.get("guides") is True)
        self.overlay()
        self.guides.toggled.connect(self.overlay)
        self.bg.currentIndexChanged.connect(self.overlay)
        self.onion.toggled.connect(self.draw)
        self.caption = label("", "section")
        policy = QSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        policy.setRetainSizeWhenHidden(True)
        self.caption.setSizePolicy(policy)
        self.clip = label("", "alert")
        self.detail = label("", "sub")
        self.detail.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.detail.setWordWrap(True)
        self.icon_controls = self.canvas.small_controls()
        self.original = tool("layers", tr("Original", "Оригинал"), self.draw)
        self.original.setCheckable(True)
        top = row(self.caption, self.original, self.guides, self.onion, self.bg, self.view_scale, pad=8)
        top.layout().setStretch(0, 1)
        top.installEventFilter(self)
        bottom = row(self.detail, self.clip, self.icon_controls, pad=4)
        bottom.layout().setStretch(0, 1)
        return col(top, self.canvas, bottom, gap=0)

    def galleries(self):
        self.tabs = QTabWidget()
        self.gallery = Gallery(True)
        self.sources = Gallery()
        self.search = QLineEdit()
        self.search.setPlaceholderText(tr("Search", "Поиск"))
        self.search.setToolTip(tr("Search by name, number or filename", "Поиск по имени, номеру или файлу"))
        self.search.setMaximumWidth(184)
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self.fill_gallery)
        self.gallery.selectionModel().currentChanged.connect(self.gallery_click)
        self.gallery.selectionModel().selectionChanged.connect(self.update_selection_actions)
        self.gallery.clicked.connect(self.gallery_click)
        self.gallery.moved.connect(self.reorder)
        self.gallery.setContextMenuPolicy(Qt.CustomContextMenu)
        self.gallery.customContextMenuRequested.connect(self.emo_menu)
        self.gallery.doubleClicked.connect(lambda i: self.edit_selection("Rename"))
        self.sources.doubleClicked.connect(lambda i: self.assign(self.sources.key(i)))
        self.sources.clicked.connect(lambda i: self.show_source(self.sources.key(i)))
        self.tabs.currentChanged.connect(self.draw)
        self.add_btn = tool("plus", tr("Add"), self.add_files)
        self.main_btn = button(tr("Main", "Основная"), self.make_main)
        self.duplicate_btn = button(tr("Duplicate"), lambda: self.edit_selection("Duplicate"))
        self.actions_btn = button(tr("Actions…", "Действия…"), self.emo_menu)
        bar = row(
            self.search,
            self.add_btn,
            self.main_btn,
            self.duplicate_btn,
            self.actions_btn,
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
        self.emoji_parts = {}
        for key in PARTS:
            b = button(tr(key.title()), lambda key=key: self.select_part(key), style="part")
            b.setCheckable(True)
            self.emoji_parts[key] = b
        self.prev_pose = tool("prev", tr("Previous pose", "Предыдущая поза"), lambda: self.step_pose(-1))
        self.next_pose = tool("next", tr("Next pose", "Следующая поза"), lambda: self.step_pose(1))
        self.tabs.setCornerWidget(row(*self.emoji_parts.values(), self.prev_pose, self.next_pose, gap=4))
        self.middle.installEventFilter(self)
        return self.tabs

    def eventFilter(self, watched, event):
        if watched is getattr(self, "middle", None) and event.type() == event.Type.Resize:
            compact = event.size().width() < 640
            for control in (self.original, self.add_btn):
                control.setText("" if compact else control.accessibleName())
            for b in self.emoji_parts.values():
                b.setMinimumWidth(0 if compact else 80)
            self.tabs.setTabIcon(0, QIcon() if compact else icon("emoji", "#5ad7ff"))
        elif (
            event.type() in (event.Type.Resize, event.Type.LayoutRequest)
            and watched is self.caption.parentWidget()
        ):
            available = watched.width() - watched.layout().minimumSize().width()
            self.caption.setVisible(available >= self.caption.sizeHint().width())
        return super().eventFilter(watched, event)

    def select_part(self, key):
        self.tabs.setCurrentIndex(0)
        if self.key == key:
            self.original.setChecked(False)
            self.draw()
        else:
            self.tree.setCurrentItem(self.nodes[key])
        self.emoji_parts[key].setChecked(True)

    def step_pose(self, delta):
        model = self.gallery.data_model
        if not model.items:
            return
        self.tabs.setCurrentIndex(0)
        current = next((i for i, item in enumerate(model.items) if item[0] == self.eid), None)
        pos = (current + delta) % len(model.items) if current is not None else (0 if delta > 0 else -1)
        index = model.index(pos % len(model.items))
        self.gallery.setCurrentIndex(index)
        self.gallery.scrollTo(index)
        if self.key not in PARTS:
            self.gallery_click(index)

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
        number = self.p.numbers().get(self.eid, "—")
        for k, b in self.emoji_parts.items():
            b.setChecked(k == self.key)
            b.setEnabled(bool(self.eid))
            self.nodes[k].setText(0, tr(k.title()) + "  ·  " + PARTS[k].format(n=number))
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
        if not reload and self.key in PARTS:
            self.preview_timer.start()

    def update_pair_preview(self):
        model = self.gallery.data_model
        emotions = {e.id: e for e in self.p.emotions}
        for i, (eid, title, preview, tip) in enumerate(model.items):
            e = emotions.get(eid)
            if e and (preview.emotion != e or preview.groups != self.p.groups):
                model.items[i] = (eid, title, PairPreview.snapshot(self.bank, e, self.p.groups), tip)
                model.dataChanged.emit(model.index(i), model.index(i), [Qt.DecorationRole])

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
            text = MAX["emoji"] + "/" + PARTS[k].format(n=n)
        else:
            text = k + ".png"
        self.caption.setText(text)
        self.caption.setToolTip(text)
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
            self.icon_controls.hide()
            self.canvas.image = self.canvas.ghost = self.canvas.box = None
            self.canvas.message = tr("Add emotion", "Добавьте эмоцию")
            self.canvas.update()

    def show_source(self, sid):
        if not sid:
            return
        self.caption.setText(tr("Source"))
        self.caption.setToolTip(self.p.sources.get(sid, ""))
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
        if self.canvas.small:
            if v == round(self.canvas.zoom * 100):
                return
            self.canvas.set_scale_preset(v // 100 if v in (100, 200) else None)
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
        for e in self.p.emotions:
            n = numbers.get(e.id, "×")
            name = f"{'★ ' if self.p.main == e.id else ''}{n}  {e.name}"
            files = "  ·  ".join(MAX["emoji"] + "/" + pattern.format(n=n) for pattern in PARTS.values())
            if match not in f"{name} {e.index} {files}".lower():
                continue
            preview = PairPreview.snapshot(self.bank, e, self.p.groups)
            items.append((e.id, name, preview, f"{e.index} → {n}   {e.name}\n{files}"))
        for b in (self.prev_pose, self.next_pose, self.actions_btn):
            b.setEnabled(bool(items))
        self.gallery.fill(items, selected)
        self.update_selection_actions()
        self.tabs.setTabText(0, f"Emoji   {len(items)}")
        self.tabs.setTabText(1, tr("Sources") + "   " + str(len(self.p.sources)))
        self.refreshing = was

    def update_selection_actions(self, *changes):
        # Gallery.fill restores selected rows one at a time. Read them once after the reset.
        if changes and self.refreshing:
            return
        selected = self.gallery.selected()
        self.main_btn.setEnabled(self.eid in selected)
        self.duplicate_btn.setEnabled(bool(selected))
        self.inspector.apply_selected_btn.setEnabled(bool(selected))

    def gallery_click(self, index, *args):
        if self.refreshing or not index.isValid():
            return
        self.original.setChecked(False)
        self.eid = self.gallery.key(index)
        self.update_selection_actions()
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

        if not self.actions_btn.isEnabled():
            return
        menu = QMenu(self)
        for key in ["Rename", "Enable", "Disable", "Select all", "Delete"]:
            action = menu.addAction(tr(key), lambda checked=False, key=key: self.edit_selection(key))
            if key != "Select all":
                action.setEnabled((self.main_btn if key == "Rename" else self.duplicate_btn).isEnabled())
        menu.exec(QCursor.pos())
        menu.deleteLater()

    def edit_selection(self, key):
        if key == "Select all":
            return self.gallery.selectAll()
        ids = self.gallery.selected()
        if not ids or (key == "Rename" and self.eid not in ids):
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
        if e and self.eid in self.gallery.selected():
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
