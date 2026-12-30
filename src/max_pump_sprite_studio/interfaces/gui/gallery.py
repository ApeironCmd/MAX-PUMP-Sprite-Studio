from collections import OrderedDict
from copy import deepcopy
from dataclasses import dataclass, field
from pathlib import Path

from PIL import Image
from PySide6.QtCore import QAbstractListModel, QMimeData, QSize, Qt, Signal
from PySide6.QtGui import QIcon, QImage, QPainter, QPixmap
from PySide6.QtWidgets import QAbstractItemView, QListView

from max_pump_sprite_studio.core.models import Emotion, Project
from max_pump_sprite_studio.features.rendering.render_engine import render
from max_pump_sprite_studio.infrastructure.storage.vtf import open_vtf
from max_pump_sprite_studio.interfaces.gui.common import background, qimage


@dataclass(frozen=True)
class PairPreview:
    bank: Path
    signature: str
    emotion: Emotion = field(compare=False)
    groups: dict = field(compare=False)

    @classmethod
    def snapshot(cls, bank, emotion, groups):
        # A port can use the same source twice with very different framing.
        signature = repr((emotion.full, emotion.portrait, groups))
        return cls(bank, signature, deepcopy(emotion), deepcopy(groups))

    def image(self):
        e = self.emotion
        project = Project(emotions=[e], main=e.id, groups=self.groups)
        project.sources = {a.source: "" for a in (e.full, e.portrait) if a.source}
        pair = QImage(122, 84, QImage.Format_ARGB32_Premultiplied)
        pair.fill(Qt.transparent)
        with QPainter(pair) as painter:
            for i, part in enumerate(("full", "portrait")):
                if not getattr(e, part).source:
                    continue
                try:
                    im = render(project, self.bank, part).image
                except (OSError, ValueError, OverflowError):
                    continue
                im.thumbnail((60, 84))
                painter.drawImage(i * 62 + (60 - im.width) // 2, (84 - im.height) // 2, qimage(im))
        return pair


def thumbnail(path):
    if isinstance(path, PairPreview):
        return path.image()
    path = Path(path)
    with open_vtf(path) if path.suffix.lower() == ".vtf" else Image.open(path) as im:
        im.thumbnail((88, 84))
        return qimage(im)


class Thumbs(QAbstractListModel):
    def __init__(self, parent):
        super().__init__(parent)
        self.items = []
        self.cache = OrderedDict()
        self.waiting = set()

    def rowCount(self, parent=None):
        return len(self.items) if parent is None or not parent.isValid() else 0

    def reset_items(self, items):
        self.beginResetModel()
        self.items = items
        self.endResetModel()

    def flags(self, index):
        return super().flags(index) | Qt.ItemIsDragEnabled | Qt.ItemIsDropEnabled

    def mimeTypes(self):
        return ["application/x-mps-sprites"]

    def mimeData(self, indexes):
        data = QMimeData()
        data.setData(self.mimeTypes()[0], b"move")
        return data

    def supportedDropActions(self):
        return Qt.MoveAction

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid() or index.row() >= len(self.items):
            return None
        _key, text, path, tip = self.items[index.row()]
        if role == Qt.SizeHintRole:
            return self.parent().gridSize() if isinstance(self.parent(), Gallery) else QSize(695, 90)
        if role == Qt.DisplayRole:
            return text
        if role == Qt.ToolTipRole:
            return tip
        if role != Qt.DecorationRole or not path:
            return None
        if path in self.cache:
            self.cache.move_to_end(path)
            return self.cache[path]
        if path not in self.waiting and len(self.waiting) < 8:
            self.waiting.add(path)

            def got(result):
                self.waiting.discard(path)
                icon = QIcon()
                if not isinstance(result, Exception):
                    pixmap = QPixmap.fromImage(result)
                    icon.addPixmap(pixmap)
                    # Keep sprite colors intact when Qt highlights the selected item.
                    icon.addPixmap(pixmap, QIcon.Selected)
                self.cache[path] = icon
                if len(self.cache) > 220:
                    self.cache.popitem(last=False)
                try:
                    self.parent().viewport().update()
                except RuntimeError:
                    pass

            background(lambda: thumbnail(path), got)
        return QIcon()


class Gallery(QListView):
    moved = Signal(list, str)

    def __init__(self, drag=False):
        super().__init__()
        self.data_model = Thumbs(self)
        self.setModel(self.data_model)
        self.setViewMode(QListView.IconMode)
        self.setFlow(QListView.LeftToRight)
        self.setMovement(QListView.Static)
        self.setWrapping(False)
        self.setIconSize(QSize(122 if drag else 88, 84))
        self.setGridSize(QSize(138 if drag else 108, 116))
        self.setUniformItemSizes(True)
        self.setMinimumHeight(130)
        self.setHorizontalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.setTextElideMode(Qt.ElideRight)
        self.setDragEnabled(drag)
        self.setAcceptDrops(drag)
        if drag:
            self.setDragDropMode(QAbstractItemView.InternalMove)
            self.setDefaultDropAction(Qt.MoveAction)

    def wheelEvent(self, event):
        bar = self.horizontalScrollBar()
        bar.setValue(bar.value() - event.angleDelta().y() - event.angleDelta().x())
        event.accept()

    def key(self, index):
        return (
            self.data_model.items[index.row()][0]
            if index.isValid() and index.row() < len(self.data_model.items)
            else ""
        )

    def selected(self):
        return [self.key(i) for i in sorted(self.selectedIndexes(), key=lambda i: i.row())]

    def fill(self, items, selected=()):
        pos = self.horizontalScrollBar().value()
        self.data_model.reset_items(items)
        sm = self.selectionModel()
        for i, item in enumerate(items):
            if item[0] in selected:
                sm.select(self.model().index(i), sm.SelectionFlag.Select)
        self.horizontalScrollBar().setValue(pos)

    def dropEvent(self, event):
        if event.source() != self:
            return event.ignore()
        pos = event.position().toPoint()
        index = self.indexAt(pos)
        if index.isValid() and pos.x() > self.visualRect(index).center().x():
            index = self.model().index(index.row() + 1)
        self.moved.emit(self.selected(), self.key(index))
        event.setDropAction(Qt.MoveAction)
        event.accept()
