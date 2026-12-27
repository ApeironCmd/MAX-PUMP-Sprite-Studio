from PIL.ImageQt import ImageQt
from PySide6.QtCore import QEventLoop, QObject, QRunnable, QSize, Qt, QThread, QThreadPool, Signal
from PySide6.QtGui import QFont, QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QComboBox,
    QDialogButtonBox,
    QDoubleSpinBox,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QProgressDialog,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from max_pump_sprite_studio.config import ROOT as ROOT

LANG = "ru"
WORDS = dict(
    line.split("|", 1)
    for line in """Court|Суд
Voting|Голосование
Presentation|Представление
Core|Основные ресурсы
Pixel scenes|Пиксельные сцены
Emotions|Эмоции
Sources|Исходники
Preview|Просмотр
Save|Сохранить
Save as…|Сохранить как…
Open project|Открыть проект
New project|Новый проект
Recent projects|Недавние проекты
Import|Импорт
Export|Экспорт
Validate|Проверить
Cancel|Отмена
Close|Закрыть
Apply|Применить
Ready|Готово
Generated|Создано
Manually edited|Изменено вручную
Needs review|Проверить композицию
Missing|Нет исходника
Optional|Необязательно
Disabled|Отключено
Placeholder|Заглушка
Error|Ошибка
Warning|Предупреждение
Info|Информация
Invalid token|Недопустимый токен
Recommended token|Рекомендуются a–z, 0–9 и _
Empty title|Пустое название
Normalize token|Изменить токен
Set title|Задать название
Renumber enabled emotions from 1|Перенумеровать включённые эмоции с 1
Enable main emotion|Включить основную эмоцию
Include in export|Включить в экспорт
Create from main pose with a cross|Создать из основной позы с крестом
Copy pixel.png as a static placeholder|Скопировать pixel.png как статическую заглушку
Fit entire image and reset crop and position|Вписать целиком, сбросить обрезку и положение
Target exists|Назначение уже существует
No emotions|Нет включённых эмоций
Invalid or duplicate index|Некорректный или повторный номер
Index gaps|Есть пропуски в номерах
Incomplete pair|Неполная пара
Empty or invalid canvas|Пустой или некорректный холст
Empty pack|Нет файлов для экспорта
Invalid name|Неверное имя
No alpha channel|Нет альфа-канала
Clipped pixels|Обрезаны непрозрачные пиксели
Images|Изображений
Undo|Отменить
Redo|Повторить
Full|Рост
Portrait|Портрет
Folder|Папка
Source|Исходник
Scale|Масштаб
Rotation|Поворот
Enable|Включить
Disable|Отключить
Delete|Удалить
Select all|Выбрать всё
Duplicate|Дубликат
Reset|Сброс
Copy|Копировать
Paste|Вставить
Center|Центр
Fit|Вписать
Fill|Заполнить
Left|Слева
Right|Справа
Top|Сверху
Bottom|Снизу
Color|Цвет
Opacity|Непрозрачность
Thickness|Толщина
Frame|Кадр
Onion skin|Калька
Pixel editor|Пиксельный редактор
Add|Добавить
Rename|Переименовать
Run|Бег
Static|Статика
Character|Персонаж
Project|Проект
Settings|Настройки
Open|Открыть
Play|Старт
Pause|Пауза""".splitlines()
)


def tr(en, ru=None):
    return (ru or WORDS.get(en, en)) if LANG == "ru" else en


def auto_port_title():
    return tr("Auto Port to the MAX-PUMP sprite format", "Авто-Порт в формат спрайтов MAX-PUMP")


ICONS = {
    "settings": "M3 7h3m6 0h9M3 17h9m6 0h3M12 7a3 3 0 1 1-6 0 3 3 0 1 1 6 0M18 17a3 3 0 1 1-6 0 3 3 0 1 1 6 0",
    "emoji": "M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0 M8 9v1 M16 9v1 M7.5 14q4.5 6 9 0",
    "open": "M3 19V5h7l3 3h8v3 M3 19l3-8h16l-3 8Z",
    "save": "M4 3h13l4 4v14H4z M8 3v6h8V3 M8 21v-8h9v8",
    "export": "M12 16V3m-5 5 5-5 5 5 M4 14v6h16v-6",
    "port": "M3 7h17m-5-5 5 5-5 5M21 17H4l5 5M4 17l5-5",
    "court": "M3 9l9-6 9 6H3zM6 12v6M12 12v6M18 12v6M3 21h18",
    "vote": "M4 12l2-4h2M16 8h2l2 4v8H4v-8h6l1 2h2l1-2h6M8 4l3 3 6-5",
    "frame": "M4 9V4h5M15 4h5v5M20 15v5h-5M9 20H4v-5M8 12h8M12 8v8",
    "pixel": "M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z",
    "horizontal": "M3 12h18M8 7l-5 5 5 5M16 7l5 5-5 5",
    "vertical": "M12 3v18M7 8l5-5 5 5M7 16l5 5 5-5",
    "prev": "M15 5l-7 7 7 7",
    "next": "M9 5l7 7-7 7",
    "clock": "M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0M12 7v5l4 2",
    "play": "M6 4v16l14-8z",
    "check": "M3 12l6 6L21 5",
    "plus": "M12 4v16M4 12h16",
    "undo": "M9 5l-6 6 6 6M3 11h11q6 0 6 8",
    "redo": "M15 5l6 6-6 6m6-6H10q-6 0-6 8",
    "edit": "M3 21l5-1 13-13-4-4L4 16z M14 6l4 4",
    "layers": "M2 8l10-5 10 5-10 5z M2 12l10 5 10-5 M2 16l10 5 10-5",
}


def icon(name, color="#c5d2df"):
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path d="{ICONS[name]}" stroke="{color}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" fill="none"/></svg>'
    pix = QPixmap(48, 48)
    pix.fill(Qt.transparent)
    paint = QPainter(pix)
    QSvgRenderer(svg.encode()).render(paint)
    paint.end()
    return QIcon(pix)


def heading_weight(font, weight):
    # CoreText may approximate named weights. Pin the variable font axis as well.
    font.setWeight(weight)
    font.setVariableAxis(QFont.Tag("wght"), float(weight))
    return font


def button(text, callback=None, symbol="", style=""):
    b = QPushButton(text)
    if callback:
        b.clicked.connect(lambda _: callback())
    if symbol:
        b.setIcon(icon(symbol, "#061a26" if style in ("primary", "import") else "#c5d2df"))
        size = 20 if style in ("start", "import") else 16
        b.setIconSize(QSize(size, size))
    if style:
        b.setObjectName(style)
    if style == "brand":
        b.setFont(heading_weight(b.font(), QFont.Black))
    b.setAutoDefault(False)
    return b


def tool(symbol, title, callback):
    b = button("", callback, symbol)
    b.setToolTip(title)
    b.setAccessibleName(title)
    return b


def label(text, style=""):
    b = QLabel(text)
    if style in ("section", "subtitle", "brand"):
        b.setFont(heading_weight(b.font(), QFont.Black if style == "brand" else QFont.DemiBold))
    b.setTextFormat(Qt.PlainText)
    b.setObjectName(style)
    return b


def row(*items, vertical=False, pad=0, gap=8):
    w = QWidget()
    layout = (QVBoxLayout if vertical else QHBoxLayout)(w)
    layout.setContentsMargins(pad, pad, pad, pad)
    layout.setSpacing(gap)
    for it in items:
        if it is None:
            layout.addStretch(1)
        elif isinstance(it, int):
            layout.addSpacing(it)
        else:
            layout.addWidget(it)
    return w


def col(*items, **kwargs):
    return row(*items, vertical=True, **kwargs)


def combo(items):
    b = QComboBox()
    for item in items:
        b.addItem(item)
    return b


def spin(lo, hi, value=0, step=1, digits=0):
    b = QDoubleSpinBox() if digits else QSpinBox()
    if digits:
        b.setDecimals(digits)
    b.setRange(lo, hi)
    b.setSingleStep(step)
    b.setValue(value)
    b.setKeyboardTracking(False)
    return b


def okbar(d, text=None):
    bar = QDialogButtonBox()
    bar.addButton(text or tr("Apply"), QDialogButtonBox.AcceptRole).setObjectName("primary")
    bar.addButton(tr("Cancel"), QDialogButtonBox.RejectRole)
    bar.accepted.connect(d.accept)
    bar.rejected.connect(d.reject)
    return bar


def ask(parent, text):
    return (
        QMessageBox.question(parent, "MAX-PUMP", text, QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        == QMessageBox.Yes
    )


def warn(parent, text):
    QMessageBox.warning(parent, "MAX-PUMP", str(text)[:2500])


def qimage(im):
    return ImageQt(im.convert("RGBA")).copy()


class Worker(QThread):
    tick = Signal(int, int, str)

    def __init__(self, func):
        super().__init__()
        self.func = func
        self.value = None
        self.error = None

    def report(self, i, n, s):
        if self.isInterruptionRequested():
            raise InterruptedError
        self.tick.emit(i, n, s)

    def run(self):
        try:
            self.value = self.func(self.report)
        except Exception as e:  # noqa: BLE001 - forward failures to the GUI thread
            self.error = e


def task(parent, title, func):
    dialog = QProgressDialog(title, tr("Cancel"), 0, 0, parent)
    dialog.setWindowTitle("MAX-PUMP")
    dialog.setWindowModality(Qt.ApplicationModal)
    dialog.setMinimumWidth(370)
    dialog.setMinimumDuration(0)
    dialog.setAutoClose(False)
    dialog.setAutoReset(False)
    w = Worker(func)
    loop = QEventLoop()

    def update(i, n, s):
        if not dialog.wasCanceled():
            dialog.setMaximum(n)
            dialog.setValue(i)
            dialog.setLabelText(title + "   " + (f"{i}/{n}" if n else "") + "\n" + s[-60:])

    w.tick.connect(update)
    w.finished.connect(loop.quit)
    dialog.canceled.connect(w.requestInterruption)
    dialog.show()
    w.start()
    loop.exec()
    w.wait()
    dialog.close()
    dialog.deleteLater()
    if w.error:
        if not isinstance(w.error, InterruptedError):
            warn(parent, w.error)
        return None
    return w.value


class Signals(QObject):
    done = Signal(object, object)

    def __init__(self):
        super().__init__()
        self.done.connect(self.handle, Qt.QueuedConnection)

    def handle(self, callback, result):
        callback(result)


dispatcher = None


class Job(QRunnable):
    def __init__(self, func, callback):
        super().__init__()
        self.func = func
        self.callback = callback

    def run(self):
        try:
            result = self.func()
        except Exception as e:  # noqa: BLE001 - forward failures to the GUI thread
            result = e
        dispatcher.done.emit(self.callback, result)


def background(func, callback):
    global dispatcher
    if dispatcher is None:
        dispatcher = Signals()
    QThreadPool.globalInstance().start(Job(func, callback))
