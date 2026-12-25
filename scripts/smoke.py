import os
import sys
from pathlib import Path

os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from PySide6.QtCore import QEventLoop, Qt, QTimer
from PySide6.QtGui import QFontDatabase
from PySide6.QtTest import QTest

from max_pump_sprite_studio.features.porting.importer import import_character, scan
from max_pump_sprite_studio.interfaces.gui.common import task
from max_pump_sprite_studio.interfaces.gui.dialogs import Choose, Preview
from max_pump_sprite_studio.interfaces.gui.pixel import PixelEditor
from max_pump_sprite_studio.main import Window, application


def pause(ms):
    loop = QEventLoop()
    QTimer.singleShot(ms, loop.quit)
    loop.exec()


app = application()
# Qt's offscreen backend on Windows omits system symbol fonts.
if sys.platform == "win32":
    symbols = Path(os.environ["WINDIR"]) / "Fonts" / "seguisym.ttf"
    if symbols.exists():
        QFontDatabase.addApplicationFont(str(symbols))

out = Path("qa")
out.mkdir(exist_ok=True)
(out / "settings").mkdir(exist_ok=True)
(out / "settings" / "settings.json").write_text("{}")
w = Window(out / "settings")
w.resize(1360, 820)
w.show()
pause(130)
w.grab().save(str(out / "start.png"))
cases = scan(Path("references/pRoJJect"), w.tmp)
print("choose")
d = Choose(w, cases)
d.show()
pause(250)
d.close()
print("import")
bank = w.tmp / "bank"
p = task(w, "Test", lambda cb: import_character(cases[-1], bank, cb))
print("imported", len(p.emotions), flush=True)
w.install_project(p, bank)


def wait():
    for _ in range(150):
        pause(35)
        if not w.canvas.busy and not w.canvas.queue and w.canvas.image:
            break
    print(w.canvas.message, w.size(), w.canvas.size(), flush=True)
    assert w.canvas.image


wait()
pause(500)
w.grab().save(str(out / "window.png"))
w.tree.setCurrentItem(w.nodes["portrait"])
wait()
w.inspector.x.setValue(15)
wait()
assert w.asset().t.x == 15
w.history(False)
assert w.asset().t.x == 0
w.history(True)
assert w.asset().t.x == 15
w.grab().save(str(out / "portrait.png"))
w.tree.setCurrentItem(w.nodes["pixel"])
wait()
w.use_placeholders()
d = PixelEditor(w, w.p, bank, "run_1")
d.show()
pause(250)
QTest.mouseClick(d.grid, Qt.LeftButton, pos=d.grid.area.center())
assert d.modified == {1}
d.grab().save(str(out / "pixel.png"))
d.close()
d.timer.stop()
d = Preview(w, w.p, w.bank, w.eid)
d.show()
pause(1200)
d.grab().save(str(out / "preview.png"))
d.close()
w.switch()
w.resize(1160, 720)
wait()
w.grab().save(str(out / "english.png"))
w.dirty = False
w.close()
print("Done", flush=True)
