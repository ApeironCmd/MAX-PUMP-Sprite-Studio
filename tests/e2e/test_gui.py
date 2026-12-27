import json

import pytest
from PIL import Image
from PySide6.QtCore import QEventLoop, QRectF, Qt, QTimer
from PySide6.QtGui import QFont, QFontInfo, QImage, QPainter, QRawFont
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QInputDialog,
    QLabel,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTabWidget,
)

from max_pump_sprite_studio.config import AKANE_PROJECT, DEMO_PROJECT
from max_pump_sprite_studio.core.models import Asset, Project
from max_pump_sprite_studio.features.porting.importer import ingest
from max_pump_sprite_studio.features.porting.sprite_mapper import add_pair, auto_port
from max_pump_sprite_studio.infrastructure.storage.project_manager import open_project
from max_pump_sprite_studio.interfaces.gui.canvas import Canvas
from max_pump_sprite_studio.interfaces.gui.common import qimage, task
from max_pump_sprite_studio.interfaces.gui.dialogs import Metadata, Preview, Report
from max_pump_sprite_studio.interfaces.gui.pixel import PixelEditor
from max_pump_sprite_studio.main import Window, application


def pause(ms=20):
    loop = QEventLoop()
    QTimer.singleShot(ms, loop.quit)
    loop.exec()


@pytest.fixture
def window(tmp_path):
    _app = application()
    w = Window(tmp_path / "local")
    w.show()
    bank = tmp_path / "bank"
    bank.mkdir()
    p = Project()
    for i in range(3):
        path = tmp_path / f"{i}.png"
        Image.new("RGBA", (64, 128), (100 + i * 40, 40, 120, 255)).save(path)
        add_pair(p, ingest(p, bank, path))
    auto_port(p, bank)
    p.assets["pixel"] = Asset(p.emotions[0].full.source)
    w.install_project(p, bank)
    yield w
    w.dirty = False
    w.close()
    pause()


def test_trial_server_export(window, tmp_path, monkeypatch):
    def select(parent, title, prompt, options, *args):
        return next(item for item in options if "Trial Tool" in item), True

    monkeypatch.setattr(QInputDialog, "getItem", select)
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *args: str(tmp_path))
    monkeypatch.setattr(Report, "exec", lambda self: 1)
    monkeypatch.setattr(QMessageBox, "information", lambda *args: None)
    window.export_menu()
    result = json.loads((tmp_path / "trial_profiles.json").read_text(encoding="utf8"))
    assert result[window.p.token] == [3, 0.106154, 0, 0.893846, 1]


def test_bundled_typography(window):
    for widget, family, weight in (
        (window, "Geologica", 400),
        (window.tree, "Geologica", 500),
        (window.akane_btn, "Geologica", 600),
        (window.findChild(QLabel, "section"), "Geologica", 600),
        (window.inspector.title, "Geologica", 600),
        (window.findChild(QLabel, "brand"), "Unbounded", 900),
        (window.logo, "Unbounded", 900),
    ):
        widget.ensurePolished()
        info = QFontInfo(widget.font())
        assert info.family() == family
        assert widget.font().weight() == weight
        if widget.objectName() in ("section", "subtitle", "brand"):
            # CoreText reports an approximate named weight for variable fonts.
            assert widget.font().variableAxisValue(QFont.Tag("wght")) == weight
        else:
            assert info.weight() == weight
        assert QRawFont.fromFont(widget.font()).supportsCharacter(ord("Я"))


def test_logo_preserves_session(window, monkeypatch):
    w = window
    w.p.name = "Draft"
    w.changed()
    w.view_scale.setValue(170)
    before = (w.p, w.eid, w.key, w.current, list(w.undo_stack), w.recovery)
    QTest.mouseClick(w.logo, Qt.LeftButton)
    pause()
    assert w.stack.currentWidget() == w.start and not w.toolbar.isVisible()
    assert w.resume_btn.isVisible() and w.autosave_timer.isActive()
    assert all(not s.isEnabled() for s in w.project_shortcuts)
    monkeypatch.setattr(QMessageBox, "question", lambda *args: QMessageBox.Cancel)
    assert not w.install_project(Project(), w.bank)
    assert w.stack.currentWidget() == w.start
    w.resume_btn.click()
    assert w.stack.currentWidget() == w.split and w.toolbar.isVisible()
    assert all(s.isEnabled() for s in w.project_shortcuts)
    assert w.dirty and w.view_scale.value() == 170
    assert (w.p, w.eid, w.key, w.current, w.undo_stack, w.recovery) == before


def test_studio_preferences(window, monkeypatch):
    w = window

    def change(dialog):
        language, background = dialog.findChildren(QComboBox)
        language.setCurrentIndex(1)
        background.setCurrentIndex(2)
        dialog.findChild(QCheckBox).setChecked(True)
        dialog.findChild(QSpinBox).setValue(90)
        return QDialog.Accepted

    monkeypatch.setattr(QDialog, "exec", lambda d: QDialog.Rejected)
    w.logo_settings.click()
    assert w.autosave_timer.interval() == 45000
    w.logo.click()
    monkeypatch.setattr(QDialog, "exec", change)
    w.activateWindow()
    pause()
    QTest.keyClick(w, Qt.Key_Comma, Qt.ControlModifier)
    pause()
    assert w.stack.currentWidget() == w.start and w.resume_btn.isVisible()
    assert w.autosave_timer.isActive() and w.autosave_timer.interval() == 90000
    w.resume_btn.click()
    assert w.canvas.bg == 2 and w.canvas.guides
    restored = Window(w.home)
    assert restored.settings["lang"] == "en"
    assert restored.canvas.bg == 2 and restored.canvas.guides
    assert restored.autosave_timer.interval() == 90000
    restored.close()


def test_start_page(tmp_path):
    app = application()
    w = Window(tmp_path / "home")
    try:
        w.show()
        assert not app.windowIcon().isNull()
        for width, height in ((1280, 720), (1024, 600), (1440, 900)):
            w.resize(width, height)
            pause()
            assert w.stack.currentWidget() == w.start and not w.toolbar.isVisible()
            assert not w.cover.pixmap().isNull()
            assert w.cover.width() == w.welcome.width()
            assert abs(w.cover.width() - 3 * w.cover.height()) <= 2
            bottom = w.cover.geometry().bottom()
            for b in w.welcome.findChildren(QPushButton):
                if b.isHidden():
                    continue
                position = b.mapTo(w.welcome, b.rect().topLeft())
                assert position.y() > bottom
                assert w.welcome.rect().contains(b.rect().translated(position))
            if width == 1280:
                w.recent(tmp_path / ("A&B" * 20 + ".mpsproject"))
                w.switch()
                assert w.recent_list.layout().count() == 1
    finally:
        w.close()


def test_demo_is_an_editable_copy(tmp_path, monkeypatch):
    _app = application()
    template = DEMO_PROJECT.read_bytes()
    w = Window(tmp_path / "home")
    try:
        w.show()
        pause()
        assert w.demo_btn.isVisible() and not w.demo_btn.icon().isNull()
        QTest.mouseClick(w.demo_btn, Qt.LeftButton)
        assert w.p and len(w.p.emotions) == 8 and w.p.kind == "Demo"
        assert not w.dirty and w.path is None and not w.settings.get("recent")
        initial = w.current
        bank = w.bank
        w.inspector.x.setValue(12)
        assert w.dirty
        copy = tmp_path / "edited.mpsproject"
        monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *args: (str(copy), ""))
        assert w.save_file() and w.path == copy
        assert open_project(copy, tmp_path / "copy").emotions[0].full.t.x == 12
        assert w.open_demo() and w.bank != bank and w.current == initial
        assert w.path is None and not w.dirty and w.settings["recent"] == [str(copy)]
        assert DEMO_PROJECT.read_bytes() == template
    finally:
        w.dirty = False
        w.close()
        pause()


def test_edit(window, tmp_path):
    w = window
    assert task(w, "Test", lambda cb: 42) == 42
    w.tree.setCurrentItem(w.nodes["portrait"])
    w.inspector.x.setValue(20)
    assert w.asset().t.x == 20 and w.p.emotions[0].full.t.x == 0
    w.history(False)
    assert w.asset().t.x == 0
    w.history(True)
    assert w.asset().t.x == 20
    assert not w.inspector.paste_btn.isEnabled()
    w.inspector.copy()
    assert w.inspector.paste_btn.isEnabled()
    w.inspector.x.setValue(8)
    w.inspector.paste_btn.click()
    assert w.asset().t.x == 20
    w.gallery.selectAll()
    w.inspector.apply(False)
    assert all(e.portrait.t.x == 20 and e.full.t.x == 0 for e in w.p.emotions)
    ids = [e.id for e in w.p.emotions]
    w.reorder(ids[-1:], ids[0])
    assert w.p.emotions[0].id == ids[2]
    w.edit_selection("Duplicate")
    assert len(w.p.emotions) > 3
    d = Metadata(w, w.p)
    d.token.setText("abc")
    d.apply(w.p)
    w.changed()
    w.autosave()
    for _ in range(100):
        if not w.saving:
            break
        pause()
    restored = open_project(w.recovery, tmp_path / "copy")
    assert restored.dump() == w.current and restored.token == "abc"
    w.path = tmp_path / "save.mpsproject"
    assert w.save_file()
    assert w.open(w.path)
    w.switch()
    assert w.inspector.title.text() == "Full"


def test_pixel(window):
    w = window
    w.use_placeholders()
    d = PixelEditor(w, w.p, w.bank, "run_2")
    d.show()
    pause()
    start = d.current().tobytes()
    QTest.mouseClick(d.grid, Qt.LeftButton, pos=d.grid.area.center())
    assert d.current().tobytes() != start
    d.history(d.past, d.future)
    assert d.current().tobytes() == start
    d.history(d.future, d.past)
    assert d.current().tobytes() != start
    d.close()
    d.timer.stop()
    pv = Preview(w, w.p, w.bank, w.eid)
    pv.show()
    pause()
    pv.close()


def test_empty(window):
    window.dirty = False
    bank = window.tmp / "empty"
    bank.mkdir()
    window.install_project(Project(), bank)
    assert window.key == "hud"
    window.tree.setCurrentItem(window.nodes["portrait"])
    assert window.asset() is None and not window.inspector.isEnabled()
    window.add_files([window.home.parent / "0.png"])
    assert len(window.p.emotions) == 1
    window.switch()


def test_preview_pair_and_comparison(window):
    p = window.p
    p.emotions[1].enabled = False
    p.original_indices = True
    d = Preview(window, p, window.bank, p.emotions[2].id)
    d.show()

    def frames():
        for _ in range(250):
            if all(not view.busy and not view.queue for view in d.emoji_views):
                break
            pause()
        result = []
        for view in d.emoji_views:
            assert not view.busy and not view.queue and view.image, view.message
            image = view.image
            result.append((image.width(), image.pixelColor(image.width() // 2, image.height() // 2).red()))
        return result

    try:
        assert d.pair_mode.isChecked() and not d.compare_part.isVisible()
        assert frames() == [(1300, 180), (400, 180)]
        assert {"3.png", "3_m.png"} <= {b.text() for b in d.findChildren(QLabel)}
        QTest.mouseClick(d.compare_mode, Qt.LeftButton)
        assert d.compare_part.isVisible()
        assert frames() == [(1300, 180), (1300, 100)]
        d.compare_part.setCurrentIndex(1)
        assert frames() == [(400, 180), (400, 100)]
        d.pair_mode.click()
        d.findChild(QTabWidget).currentWidget().findChild(QCheckBox).click()
        assert frames() == [(1300, 180), (400, 180)]
        assert all(v.ghost.size() == v.image.size() for v in d.emoji_views)
        next_pose = next(b for b in d.findChildren(QPushButton) if b.toolTip() == "Следующая поза")
        next_pose.click()
        assert frames() == [(1300, 100), (400, 100)]
        d.compare_mode.click()
        assert frames() == [(400, 100), (400, 180)]
    finally:
        d.close()


def test_preview_single_pose(window):
    for emotion in window.p.emotions[1:]:
        emotion.enabled = False
    d = Preview(window, window.p, window.bank, window.p.emotions[-1].id)
    assert d.pair_mode.isChecked() and not d.compare_mode.isEnabled()
    assert {"1.png", "1_m.png"} <= {b.text() for b in d.findChildren(QLabel)}
    d.deleteLater()


def wait_for_canvas(canvas):
    for _ in range(250):
        pause()
        if not canvas.busy and not canvas.queue:
            break
    assert not canvas.busy and not canvas.queue and canvas.image, canvas.message


def test_small_image_controls(window):
    w = window
    c = w.canvas
    before = w.p.dump()
    w.tree.setCurrentItem(w.nodes["logo"])
    wait_for_canvas(c)
    original = c.image.copy()
    assert w.icon_controls.isVisible() and c.small and w.view_scale.value() == 200
    assert c.area().width() * c.devicePixelRatioF() == pytest.approx(176)
    c.scale_buttons[1].click()
    assert w.view_scale.value() == 100
    assert c.area().width() * c.devicePixelRatioF() == pytest.approx(88)
    c.scale_buttons["fit"].click()
    assert c.area().width() == pytest.approx(min(c.width() - 44, c.height() - 36))
    w.view_scale.setValue(350)
    assert c.small_preset is None
    c.grab()
    assert c._scaled["sprite"][1].width() == 308
    assert c.image == original
    w.tree.setCurrentItem(w.nodes["select"])
    wait_for_canvas(c)
    assert w.icon_controls.isVisible() and c.image != original
    w.tree.setCurrentItem(w.nodes["pixel"])
    wait_for_canvas(c)
    assert not w.icon_controls.isVisible() and c.pixel and not c.small
    assert w.view_scale.value() == 100
    w.tree.setCurrentItem(w.nodes["full"])
    wait_for_canvas(c)
    assert not c.small and not w.icon_controls.isVisible()
    w.original.click()
    wait_for_canvas(c)
    assert c.size_hint == (64, 128) and w.icon_controls.isVisible()
    assert w.caption.toolTip() == w.p.sources[w.asset().source]
    w.drag_image(12, 4)
    assert w.p.dump() == before
    w.original.click()
    wait_for_canvas(c)
    assert not c.small and w.view_scale.value() == 100
    assert w.caption.toolTip() == w.caption.text()
    assert w.p.dump() == before


def test_pixel_preview_and_run(window):
    keys = ("pixel", "run_1", "run_2")
    for key, emotion in zip(keys, window.p.emotions):
        window.p.assets[key] = Asset(emotion.full.source)
    before = window.p.dump()
    d = Preview(window, window.p, window.bank, window.eid)
    d.show()
    try:
        tabs = d.findChild(QTabWidget)
        tabs.setCurrentIndex(tabs.count() - 1)
        page = tabs.currentWidget()
        assert tuple(page.views) == keys
        assert not page.player.isVisible() and not page.timer.isActive()
        for view in page.views.values():
            wait_for_canvas(view)
            assert view.pixel and view.isVisible() and view.size_hint == (128, 128)
        originals = [v.image.copy() for v in page.views.values()]
        assert originals[1] != originals[2]
        page.play.click()
        assert page.player.isVisible() and page.timer.isActive()
        assert page.animation.image == originals[1]
        page.fps.setValue(20)
        assert page.timer.interval() == 50
        loop = QEventLoop()
        page.timer.timeout.connect(loop.quit)
        QTimer.singleShot(1000, loop.quit)
        loop.exec()
        assert page.animation.image == originals[2]
        assert all(v.isVisible() for v in page.views.values())
        assert [v.image for v in page.views.values()] == originals
        page.scale.setValue(2)
        assert all(v.area().width() == 256 for v in page.findChildren(Canvas))
        page.scale.setValue(0)
        tabs.setCurrentIndex(0)
        assert not page.timer.isActive()
        tabs.setCurrentWidget(page)
        assert page.timer.isActive()
        page.play.click()
        assert not page.timer.isActive() and not page.player.isVisible()
        page.play.click()
        assert window.p.dump() == before
    finally:
        d.close()
    assert not page.timer.isActive()


def test_core_side_by_side(window):
    before = window.p.dump()
    d = Preview(window, window.p, window.bank, window.eid)
    d.show()
    try:
        tabs = d.findChild(QTabWidget)
        tabs.setCurrentIndex(3)
        page = tabs.currentWidget()
        titles = [item.text() for item in page.findChildren(QLabel)]
        assert [text for text in titles if text.endswith(".png")] == ["hud.png", "white.png"]
        hud, white = page.findChildren(Canvas)
        for view in (hud, white):
            wait_for_canvas(view)
            assert view.isVisible() and view.size_hint == (1300, 2048)
        assert hud.image != white.image
        assert hud.image.convertToFormat(QImage.Format_Alpha8) == white.image.convertToFormat(
            QImage.Format_Alpha8
        )
        for width, height in ((700, 460), (940, 680)):
            d.resize(width, height)
            pause()
            assert hud.area().size() == white.area().size()
        assert window.p.dump() == before
    finally:
        d.close()


def test_presentation_side_by_side(window):
    keys = ("greeting_new", "greeting_splash", "splash")
    for key, emotion in zip(keys, window.p.emotions):
        window.p.assets[key] = Asset(emotion.full.source)
    before = window.p.dump()
    d = Preview(window, window.p, window.bank, window.eid)
    d.show()
    try:
        tabs = d.findChild(QTabWidget)
        tabs.setCurrentIndex(2)
        page = tabs.currentWidget()
        assert not page.findChild(QComboBox)
        titles = [item.text() for item in page.findChildren(QLabel)]
        assert [text for text in titles if text.endswith(".png")] == [f"{key}.png" for key in keys]
        views = page.findChildren(Canvas)
        assert len(views) == 3
        for view in views:
            wait_for_canvas(view)
            assert view.isVisible()
        assert [v.size_hint for v in views] == [(128, 512), (864, 1080), (660, 660)]
        for width, height in ((700, 460), (940, 680)):
            d.resize(width, height)
            pause()
            for view in views:
                assert view.area().width() <= view.width()
                assert view.area().height() <= view.height()
        assert window.p.dump() == before
    finally:
        d.close()


def test_voting_side_by_side(window):
    window.p.assets["dead"] = Asset(window.p.emotions[1].full.source)
    before = window.p.dump()
    d = Preview(window, window.p, window.bank, window.eid)
    d.show()
    try:
        tabs = d.findChild(QTabWidget)
        tabs.setCurrentIndex(1)
        page = tabs.currentWidget()
        assert not page.findChild(QComboBox)
        logo, select, dead = page.findChildren(Canvas)
        buttons = page.findChildren(QPushButton)
        assert buttons[1].isChecked()
        for view in (logo, select, dead):
            wait_for_canvas(view)
            assert view.isVisible()
        assert logo.size_hint == select.size_hint == (88, 88)
        assert dead.size_hint == (512, 512) and not dead.small
        assert logo.image != select.image
        assert logo.zoom == select.zoom == 2
        buttons[0].click()
        assert logo.zoom == select.zoom == 1
        buttons[2].click()
        for icon in (logo, select):
            assert icon.area().width() == pytest.approx(icon.fit_scale() * 88)
        assert dead.zoom == 1
        assert window.p.dump() == before
    finally:
        d.close()


@pytest.mark.parametrize("dpr", [1.0, 1.5, 2.0])
def test_icon_native_and_enlarged(dpr):
    _app = application()
    c = Canvas()
    source = Image.new("RGBA", (88, 88), (0, 0, 255, 0))
    source.paste((255, 0, 0, 255), (0, 0, 44, 88))
    icon = qimage(source)
    for size in (88, 176, 88):
        target = QImage(size, size, QImage.Format_ARGB32_Premultiplied)
        target.setDevicePixelRatio(dpr)
        target.fill(Qt.transparent)
        with QPainter(target) as painter:
            painter.setRenderHint(QPainter.SmoothPixmapTransform)
            c._draw_layer(painter, QRectF(0, 0, size / dpr, size / dpr), icon, "sprite")
        if size == 88:
            assert target.pixelColor(43, 40).alpha() == 255
            assert target.pixelColor(44, 40).alpha() == 0
        else:
            edge = target.pixelColor(88, 40)
            assert 0 < edge.alpha() < 255 and edge.blue() == 0 and edge.red() == 255
    assert icon == qimage(source)
    c.deleteLater()


@pytest.mark.parametrize("dpr", [1.0, 1.5, 2.0])
def test_downsample_display_only(dpr):
    _app = application()
    canvas = Canvas()
    # One opaque red line per four columns on fully transparent blue.
    # A single bilinear sample can miss the line entirely.
    stripes = Image.new("RGBA", (384, 384), (0, 0, 255, 0))
    for x in range(0, stripes.width, 4):
        stripes.paste((255, 0, 0, 255), (x, 0, x + 1, stripes.height))
    sprite = qimage(stripes)
    original = sprite.copy()

    def paint(source, layer="sprite", size=96):
        target = QImage(size, size, QImage.Format_ARGB32_Premultiplied)
        target.setDevicePixelRatio(dpr)
        target.fill(Qt.transparent)
        with QPainter(target) as painter:
            painter.setRenderHint(QPainter.SmoothPixmapTransform, not canvas.pixel)
            canvas._draw_layer(painter, QRectF(0, 0, size / dpr, size / dpr), source, layer)
        return target

    reduced = paint(sprite)
    for x in range(reduced.width()):
        color = reduced.pixelColor(x, 42)
        assert 62 <= color.alpha() <= 65 and color.red() == 255 and color.blue() == 0
    assert paint(sprite, "ghost") == reduced
    assert sprite == original
    assert paint(sprite, size=384).pixelColor(0, 0).alpha() == 255
    # A different image at the same zoom must not reuse stale pixels.
    assert paint(sprite) == reduced
    solid = sprite.copy()
    solid.fill(Qt.green)
    assert paint(solid).pixelColor(0, 0).green() == 255
    canvas.pixel = True
    assert paint(sprite).pixelColor(0, 0).alpha() in (0, 255)
    canvas.deleteLater()


def test_akane_navigation_and_save_guard(tmp_path, monkeypatch):
    _app = application()
    w = Window(tmp_path / "home")
    try:
        w.show()
        assert "Стандартный" in w.akane_btn.text() and "Уникальный" in w.demo_btn.text()
        w.akane_btn.click()
        assert w.path is None and not w.dirty and not w.settings.get("recent")
        assert w.p.token == "akane" and len(w.p.emotions) == 27
        assert w.tree.topLevelItem(0) == w.nodes["full"].parent()
        wait_for_canvas(w.canvas)
        for width in (1024, 1152, 1440):
            w.resize(width, 720)
            pause()
            assert w.bg.width() >= w.bg.sizeHint().width()
            assert not w.caption.isVisible() or w.caption.width() >= w.caption.sizeHint().width()
            assert (
                w.search.width()
                >= w.search.fontMetrics().horizontalAdvance(w.search.placeholderText()) + 20
            )
            assert w.detail.width() >= w.detail.fontMetrics().horizontalAdvance(w.detail.text())
            assert w.add_btn.text() or (w.add_btn.toolTip() and not w.add_btn.icon().isNull())
        w.emoji_parts["portrait"].click()
        w.prev_pose.click()
        assert w.eid == w.p.emotions[-1].id
        assert w.caption.text() == "emoji/27_m.png"
        w.next_pose.click()
        assert w.key == "portrait" and w.eid == w.p.main
        w.search.setText("emoji/12_m.png")
        assert w.gallery.model().rowCount() == 1
        assert not w.duplicate_btn.isEnabled() and not w.inspector.apply_selected_btn.isEnabled()
        w.edit_selection("Select all")
        assert w.duplicate_btn.isEnabled() and w.inspector.apply_selected_btn.isEnabled()
        assert not w.main_btn.isEnabled()
        monkeypatch.setattr(QInputDialog, "getText", lambda *a, **kw: pytest.fail("Hidden rename target"))
        w.edit_selection("Rename")
        assert w.eid == w.p.main and not w.dirty
        w.search.setText("absent.png")
        assert not w.duplicate_btn.isEnabled() and not w.inspector.apply_selected_btn.isEnabled()
        w.search.setText("emoji/12_m.png")
        w.next_pose.click()
        assert w.eid == w.p.emotions[11].id
        assert w.main_btn.isEnabled()
        w.tree.setCurrentItem(w.nodes["hud"])
        w.tabs.setCurrentIndex(1)
        w.emoji_parts["full"].click()
        assert w.caption.text() == "emoji/12.png" and w.tabs.currentIndex() == 0
        w.inspector.x.setValue(8)
        seen = []

        def select(*args):
            seen.append(args[2])
            return str(AKANE_PROJECT), ""

        monkeypatch.setattr(QFileDialog, "getSaveFileName", select)
        monkeypatch.setattr(QMessageBox, "warning", lambda *args: None)
        assert not w.save_file() and seen == ["Akane.mpsproject"]
        assert w.dirty
        w.dirty = False
        w.switch()
        assert "Standard" in w.akane_btn.text() and "Unique" in w.demo_btn.text()
        w.demo_btn.click()
        assert w.p.token == "skelet_demo" and w.path is None
    finally:
        w.dirty = False
        w.close()
        pause()


@pytest.mark.parametrize(
    "caption,target", [("Авто-Порт", "формат спрайтов MAX-PUMP"), ("Auto Port", "MAX-PUMP sprite format")]
)
def test_auto_port_format_label(window, monkeypatch, caption, target):
    titles = []

    def confirm(parent, title, *args):
        titles.append(title)
        return QMessageBox.No

    def review(dialog):
        titles.append(dialog.windowTitle())
        return QDialog.Rejected

    monkeypatch.setattr(QMessageBox, "question", confirm)
    monkeypatch.setattr(Report, "exec", review)
    if caption == "Auto Port":
        window.switch()
    btn = next(b for b in window.toolbar.findChildren(QPushButton) if b.text() == caption)
    assert target in btn.toolTip()
    btn.click()
    assert titles == [btn.toolTip(), btn.toolTip()]
    window.check()
    assert "MAX-PUMP" not in titles[-1]


def test_port_consent_and_undo(window, monkeypatch):
    w = window
    w.p.token = "My Hero"
    w.p.addon["title"] = ""
    w.p.assets["white"] = Asset()
    w.changed()
    before = w.p.dump()
    calls = []

    def review(d):
        calls.append(d)
        assert not d.selected_repairs()
        if len(calls) != 2:
            return 0
        d.toggle_repairs()
        assert len(d.selected_repairs()) == len(d.repairs)
        d.toggle_repairs()
        item = next(item for item, fix in d.repairs if fix.action == "Normalize token")
        item.setCheckState(Qt.Checked)
        assert d.apply_btn.isEnabled() and len(d.selected_repairs()) == 1
        return 1

    monkeypatch.setattr(QMessageBox, "question", lambda *args: QMessageBox.No)
    monkeypatch.setattr(Report, "exec", review)
    w.port()
    assert w.p.dump() == before and not w.p.assets["white"].link
    w.port()
    assert len(calls) == 3
    assert w.p.token == "my_hero" and not w.p.addon["title"]
    assert w.p.assets["white"].link == "hud"
    assert all(w.p.assets[k].placeholder for k in ("run_1", "run_2"))
    w.history(False)
    assert w.p.dump() == before
    w.history(True)
    assert w.p.token == "my_hero"


def test_repair_recheck_cancelled(window, monkeypatch):
    from max_pump_sprite_studio.interfaces.gui import files

    w = window
    w.p.token = "My Hero"
    w.changed()
    before = w.p.dump()

    def review(d):
        d.toggle_repairs()
        monkeypatch.setattr(files, "task", lambda *args: None)
        return 1

    monkeypatch.setattr(Report, "exec", review)
    assert not w.check()
    assert w.p.dump() == before


def test_create_layered_character(window, monkeypatch, tmp_path):
    from max_pump_sprite_studio.features.exporting.exporter import export
    from max_pump_sprite_studio.features.rendering.layers import load_layers
    from max_pump_sprite_studio.features.rendering.render_engine import render
    from max_pump_sprite_studio.infrastructure.storage.project_manager import save

    w = window
    w.dirty = False
    bank = tmp_path / "empty"
    bank.mkdir()
    w.install_project(Project(), bank)
    before = w.p.dump()

    def paint(d):
        d.show()
        pause()
        d.new_layer()
        d.width_px.setValue(28)
        QTest.mouseClick(d.grid, Qt.LeftButton, pos=d.grid.area.center())
        assert d.flatten().getbbox()
        d.setting(opacity=80)
        return 1

    monkeypatch.setattr(PixelEditor, "exec", paint)
    w.edit_art("full", blank=True)
    assert w.p.version == 2 and len(w.p.emotions) == 1 and w.asset().edited
    pose = w.p.emotions[0]
    assert pose.full.source == pose.portrait.source
    first = w.p.dump()
    w.history(False)
    assert before == w.p.dump()
    w.history(True)
    assert first == w.p.dump()
    w.select_part("portrait")
    w.asset().t.x = 23
    w.edit_art()
    assert w.asset().source != pose.full.source and w.asset().t.x == 23
    save(w.p, bank, tmp_path / "edit.mpsproject")
    copy = tmp_path / "reload"
    p = open_project(tmp_path / "edit.mpsproject", copy)
    stack = load_layers(p, copy, "portrait", p.main)
    assert len(stack) == 3 and stack[-1].info.opacity == 80
    assert render(p, copy, "portrait").box
    assert len(list(export(p, copy, tmp_path).rglob("emoji/*.png"))) == 2


def test_art_tools(window, monkeypatch):
    from PySide6.QtGui import QFont
    from PySide6.QtWidgets import QFontDialog

    from max_pump_sprite_studio.interfaces.gui.pixel import TOOLS

    d = PixelEditor(window, window.p, window.bank, "pixel")
    d.resize(900, 600)
    d.show()
    pause()
    d.new_layer()

    def drag(kind):
        d.tools.button(next(i for i, t in enumerate(TOOLS) if t[0] == kind)).click()
        pt = d.grid.area.center()
        QTest.mousePress(d.grid, Qt.LeftButton, pos=pt)
        QTest.mouseRelease(d.grid, Qt.LeftButton, pos=pt + QPoint(36, 36))

    from PySide6.QtCore import QPoint

    d.filled.setChecked(True)
    drag("rectangle")
    assert d.current().getbbox()
    drag("select")
    d.copy()
    d.clear()
    assert not d.current().getbbox()
    d.paste()
    assert d.current().getbbox() and len(d.layers) == 3
    d.setting(locked=True)
    prev = d.current()
    d.clear()
    assert prev is d.current()
    d.setting(locked=False)
    d.width_px.setValue(8)
    drag("brush")
    d.outline()
    d.rotation.setValue(45)
    d.transform()
    monkeypatch.setattr(QInputDialog, "getText", lambda *a: ("Hi", True))
    monkeypatch.setattr(QFontDialog, "getFont", lambda *a: (True, QFont()))
    d.text_layer((3, 4))
    assert d.layer.info.name == "Hi"
    d.setting(clip=True)
    assert d.flatten().getbbox()
    d.replace_frames(1, [Image.new("RGBA", (20, 20), c) for c in ("red", "green")])
    assert d.modified == {0, 1, 2} and d.idx == 1
    d.history(d.past, d.future)
    assert d.modified == {0} and d.idx == 0
    d.history(d.future, d.past)
    assert d.flatten(1).getpixel((64, 64)) == (255, 0, 0, 255)
    d.close()
    d.timer.stop()
