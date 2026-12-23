import pytest
from PIL import Image
from PySide6.QtCore import QEventLoop, Qt, QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QFileDialog, QPushButton

from max_pump_sprite_studio.config import DEMO_PROJECT
from max_pump_sprite_studio.core.models import Asset, Project
from max_pump_sprite_studio.features.porting.importer import ingest
from max_pump_sprite_studio.features.porting.sprite_mapper import add_pair, auto_port
from max_pump_sprite_studio.infrastructure.storage.project_manager import open_project
from max_pump_sprite_studio.interfaces.gui.common import task
from max_pump_sprite_studio.interfaces.gui.dialogs import Metadata, Preview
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
