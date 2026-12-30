import os

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

from PyQt5.QtWidgets import QApplication, QScrollArea, QWidget
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QColor, QPalette
from new_style.explorer_style import CONTROLS


def test_scroll_content_stays_dark_with_light_system_palette():
    app = QApplication.instance() or QApplication([])
    for name in ('gallery', 'inspector'):
        scroll = QScrollArea()
        palette = scroll.palette()
        palette.setColor(QPalette.Window, QColor('white'))
        scroll.setPalette(palette)
        scroll.setStyleSheet(CONTROLS)
        content = QWidget()
        content.setObjectName(name)
        scroll.setWidget(content)
        scroll.setAttribute(Qt.WA_DontShowOnScreen)
        scroll.show()
        app.processEvents()
        assert scroll.grab().toImage().pixelColor(3, 3).name() == '#121212'
