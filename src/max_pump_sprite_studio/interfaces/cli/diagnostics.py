"""Exercise the actual frozen application using a local reference archive."""

import tempfile
import traceback
from pathlib import Path

from PySide6.QtCore import QEventLoop, Qt, QTimer

from max_pump_sprite_studio.features.exporting.exporter import export
from max_pump_sprite_studio.features.porting.importer import import_character, scan
from max_pump_sprite_studio.infrastructure.storage.project_manager import open_project, save
from max_pump_sprite_studio.interfaces.gui.dialogs import Choose, Preview
from max_pump_sprite_studio.interfaces.gui.main_window import Window


def verify(app, reference):
    with tempfile.TemporaryDirectory() as work:
        root = Path(work)
        window = Window(root / "settings")
        window.setAttribute(Qt.WA_DontShowOnScreen)
        window.resize(1360, 820)
        window.show()
        app.processEvents()
        try:
            assert not window.windowIcon().isNull()
            assert not window.cover.pixmap().isNull()
            assert window.cover.isVisible()
            window.akane_btn.click()
            assert window.p and window.path is None and not window.dirty
            assert len(window.p.emotions) == 27
            preview = Preview(window, window.p, window.bank, window.eid)
            left, right = preview.emoji_views
            assert preview.pair_mode.isChecked() and left.size_hint == (1300, 2048)
            assert right.size_hint == (400, 560)
            preview.compare_mode.click()
            assert left.size_hint == right.size_hint == (1300, 2048)
            preview.deleteLater()
            assert len(list(export(window.p, window.bank, root).rglob("*.png"))) == 66
            window.demo_btn.click()
            assert window.p and window.path is None and not window.dirty
            assert len(window.p.emotions) == 8
            demo_out = export(window.p, window.bank, root)
            assert len(list(demo_out.rglob("*.png"))) == 28
            candidates = scan(Path(reference), root)
            dialog = Choose(window, candidates)
            case = next(c for c in candidates if c.kind == "Shinri Trial")
            legacy = "VTF" in case.formats
            assert dialog.list.model().rowCount() == (len(candidates) if legacy else 3)
            bank = root / "bank"
            p = import_character(case, bank)
            if legacy:
                assert p.emotions and len(p.sources) == len(case.files)
                labels = {name.lower() for name in p.sources.values()}
                for emotion in p.emotions:
                    icon = f"ct_spriteico_{emotion.index}.vtf"
                    if icon in labels:
                        assert p.sources[emotion.portrait.source].lower() == icon
            window.install_project(p, bank)
            window.tree.setCurrentItem(window.nodes["portrait"])
            window.inspector.x.setValue(8)
            if not legacy:
                assert all(p.assets[k].placeholder for k in ("run_1", "run_2"))
            loop = QEventLoop()
            window.canvas.ready.connect(loop.quit)
            QTimer.singleShot(20000, loop.quit)
            loop.exec()
            assert window.canvas.image and window.canvas.image.width() == 400
            assert window.asset().t.x == 8
            save(p, bank, root / "test.mpsproject")
            q = open_project(root / "test.mpsproject", root / "copy")
            assert q.dump() == p.dump()
            folder = export(q, root / "copy", root)
            expected = len(list(p.outputs())) if legacy else 48
            assert len(list(folder.rglob("*.png"))) == expected
            return 0
        except Exception:  # noqa: BLE001 - verification must return a nonzero exit code
            traceback.print_exc()
            return 1
        finally:
            window.dirty = False
            window.close()


def smoke(app):
    """Check resources, draw a frame, then round-trip a layered project offline."""
    from max_pump_sprite_studio.core.models import Asset
    from max_pump_sprite_studio.features.rendering.layers import composite, load_layers, store_layers
    from max_pump_sprite_studio.features.rendering.render_engine import render
    from max_pump_sprite_studio.interfaces.gui.pixel import PixelEditor

    with tempfile.TemporaryDirectory() as work:
        root = Path(work)
        window = Window(root / "settings")
        try:
            assert window.open_demo()
            d = PixelEditor(window, window.p, window.bank, "run_1")
            d.show()
            app.processEvents()
            d.new_layer()
            d.apply_pixels(lambda im: im.paste((255, 10, 20, 255), (3, 2, 6, 9)) or im)
            sid = store_layers(window.p, window.bank, d.layers, "edit.png")
            window.p.assets["run_1"] = Asset(sid, edited=True)
            d.timer.stop()
            d.close()
            save(window.p, window.bank, root / "test.mpsproject")
            p = open_project(root / "test.mpsproject", root / "copy")
            stack = load_layers(p, root / "copy", "run_1")
            assert len(stack) == 2
            assert render(p, root / "copy", "run_1").image.tobytes() == composite(stack).tobytes()
            return 0
        finally:
            window.dirty = False
            window.close()
