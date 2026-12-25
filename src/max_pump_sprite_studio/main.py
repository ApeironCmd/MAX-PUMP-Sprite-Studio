import sys
from pathlib import Path

from PySide6.QtCore import QThreadPool, QTimer
from PySide6.QtGui import QFont, QFontDatabase, QIcon
from PySide6.QtWidgets import QApplication, QMessageBox

from max_pump_sprite_studio.config import APP_NAME, ROOT
from max_pump_sprite_studio.core.logging import write_error
from max_pump_sprite_studio.interfaces.gui.main_window import Window


def application():
    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    QThreadPool.globalInstance().setMaxThreadCount(3)
    app.setStyle("Fusion")
    if not app.property("studioFontsLoaded"):
        for family in ("Geologica", "Unbounded"):
            font_id = QFontDatabase.addApplicationFont(str(ROOT / f"assets/fonts/{family}.ttf"))
            if family not in QFontDatabase.applicationFontFamilies(font_id):
                raise RuntimeError(f"Unable to load bundled font: {family}")
        app.setProperty("studioFontsLoaded", True)
    font = QFont("Geologica")
    font.setPixelSize(13)
    app.setFont(font)
    app.setWindowIcon(QIcon(str(ROOT / "assets/studio.svg")))
    app.setStyleSheet(
        (ROOT / "assets/dark.qss").read_text("utf8").replace("@assets@", (ROOT / "assets").as_posix())
    )
    return app


def main():
    app = application()
    if sys.argv[1:] == ["--self-test"]:
        from max_pump_sprite_studio.interfaces.cli.diagnostics import smoke

        return smoke(app)
    if len(sys.argv) == 3 and sys.argv[1] == "--verify-reference":
        from max_pump_sprite_studio.interfaces.cli.diagnostics import verify

        return verify(app, sys.argv[2])
    w = Window()

    def error(kind, value, tb):
        write_error(w.home, kind, value, tb)
        QMessageBox.warning(w, "MAX-PUMP", str(value))

    sys.excepthook = error
    if app.primaryScreen().availableGeometry().width() <= 1400:
        w.showMaximized()
    else:
        w.show()

    def start():
        if len(sys.argv) > 1 and Path(sys.argv[1]).exists():
            path = Path(sys.argv[1])
            if path.suffix.lower() == ".mpsproject":
                w.open(path)
            else:
                w.import_path(path)
        else:
            w.recover()

    QTimer.singleShot(0, start)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
