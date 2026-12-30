import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

from PyQt5.QtCore import QObject, QEvent
from PyQt5.QtWidgets import QApplication, QWidget

from new_style.components import ModelCard


def test_creating_card_never_shows_a_separate_window():
    app = QApplication.instance() or QApplication([])
    windows = []

    class WindowWatcher(QObject):
        def eventFilter(self, obj, event):
            if event.type() == QEvent.Show and isinstance(obj, QWidget) and obj.isWindow():
                windows.append(type(obj).__name__)
            return False

    watcher = WindowWatcher()
    app.installEventFilter(watcher)
    try:
        card = ModelCard({'baseModel': 'Anima', 'main_tag': 'style'})
        assert card.base_tag.text() == 'Anima'
        assert windows == []
    finally:
        app.removeEventFilter(watcher)
