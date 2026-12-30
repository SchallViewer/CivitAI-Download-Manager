"""Icons shared by the classic and optional interfaces."""
from functools import lru_cache
from pathlib import Path

from PyQt5.QtGui import QColor, QIcon, QPainter


def asset_icon(filename):
    return QIcon(str(Path(__file__).resolve().parents[1] / 'icons' / filename))


@lru_cache(maxsize=32)
def light_icon(filename, color='#fafafa'):
    pixmap = asset_icon(filename).pixmap(48, 48)
    if pixmap.isNull():
        return QIcon()
    painter = QPainter(pixmap)
    painter.setCompositionMode(QPainter.CompositionMode_SourceIn)
    painter.fillRect(pixmap.rect(), QColor(color))
    painter.end()
    return QIcon(pixmap)
