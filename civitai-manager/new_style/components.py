from functools import lru_cache

from PyQt5.QtCore import Qt, QSize, QTimer
from PyQt5.QtGui import QIcon, QPainter, QRegion
from PyQt5.QtWidgets import QComboBox, QToolButton, QLabel, QHBoxLayout, QVBoxLayout, QSizePolicy

from ui_components import (
    CheckableTreeFilter as ClassicFilter, ModelCard as ClassicCard,
    SHOWCASE_SIZE, fit_showcase,
)
from .badge_colors import Badge
from .connection_catalog import connection_kind
from .explorer_style import light_icon
from window_parts.model_labels import base_model, model_type


def draw_dropdown_arrow(widget):
    painter = QPainter(widget)
    light_icon("head_arrow_down.svg").paint(painter, widget.width() - 33, (widget.height() - 24) // 2, 24, 24)
    painter.end()


class SortCombo(QComboBox):
    def minimumSizeHint(self):
        return QSize(125, 44)

    def sizeHint(self):
        return QSize(180, 44)

    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        light_icon("sort_order.svg").paint(painter, 12, (self.height() - 18) // 2, 18, 18)
        painter.end()
        draw_dropdown_arrow(self)


class CheckableTreeFilter(ClassicFilter):
    def __init__(self, title, parent=None):
        super().__init__(title, parent)
        self.setStyleSheet("")
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumWidth(78)
        self.setFixedHeight(44)
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)

    def sizeHint(self):
        return QSize(168, 44)

    def paintEvent(self, event):
        super().paintEvent(event)
        draw_dropdown_arrow(self)

    def set_items(self, parent_label, items, selected_values=None):
        super().set_items(parent_label, items, selected_values)
        category = {"Model": "type", "Base": "base", "Tag": "tag"}.get(self.title)
        if category:
            Badge.wheels[category].register(value for _, value in self._items)

    def _refresh_text(self):
        super()._refresh_text()
        self._caption = self.text()
        self._fit_caption()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._fit_caption()

    def _fit_caption(self):
        text = self.fontMetrics().elidedText(getattr(self, '_caption', ''), Qt.ElideRight, self.width() - 49)
        self.setText(text)


@lru_cache(maxsize=1)
def square_icon():
    # The supplied drawing sits inside a page-sized SVG viewBox.
    pixmap = light_icon("square_hollow.svg").pixmap(48, 48)
    return QIcon(pixmap.copy(QRegion(pixmap.mask()).boundingRect()))


class ModelCard(ClassicCard):
    def init_ui(self):
        self.setStyleSheet("""
            ModelCard { border: 2px solid #38383b; border-radius: 9px; background: #242426; }
            ModelCard:hover { background: #313135; border-color: #85858b; }
            ModelCard[selected="true"] { border: 2px solid #03dac5; background: #203633; }
            ModelCard[unsupported="true"] { border: 2px solid #ff686f; background: #66252e; }
        """)
        self._thumbnail = None
        self._unselect = None
        self._preview = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(8)
        self.image_label = QLabel("Loading image...")
        self.image_label.setAlignment(Qt.AlignCenter)
        self.image_label.setStyleSheet("background: #171719; border-radius: 5px; color: #b4b4ba;")
        layout.addWidget(self.image_label, 0, Qt.AlignCenter)
        self.check = QLabel(self.image_label)
        self.check.setPixmap(light_icon("check.svg", "#101010").pixmap(16, 16))
        self.check.setAccessibleName("Selected")
        self.check.setAlignment(Qt.AlignCenter)
        self.check.setFixedSize(24, 24)
        self.check.setStyleSheet("background: #03dac5; border-radius: 5px;")
        self.check.hide()
        self.square = QToolButton(self.image_label)
        self.square.setFixedSize(24, 24)
        self.square.setIcon(square_icon())
        self.square.setIconSize(QSize(21, 21))
        self.square.setCursor(Qt.PointingHandCursor)
        self.square.setAccessibleName("Add to active models")
        self.square.setToolTip("Add to active models")
        self.square.setStyleSheet("""
            QToolButton { background: rgba(18, 18, 22, 210); border: none; border-radius: 5px; }
            QToolButton:hover { background: #534073; }
        """)
        self.square.clicked.connect(lambda: self.clicked.emit(self.model_data))
        self.square.hide()
        self._flash_timer = QTimer(self, singleShot=True, interval=500)
        self._flash_timer.timeout.connect(self._clear_flash)

        info = QVBoxLayout()
        info.setSpacing(6)
        self.name_label = QLabel()
        self.name_label.setTextFormat(Qt.PlainText)
        self.name_label.setStyleSheet("font: 600 15px 'Segoe UI'; color: #fafafa;")
        self.name_label.setWordWrap(True)
        self.name_label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Expanding)
        self.name_label.setText(self.model_data.get('name') or 'Untitled')
        self.name_label.setToolTip(self.name_label.text())
        info.addWidget(self.name_label)
        layout.addLayout(info, 1)

        tags_layout = QHBoxLayout()
        tags_layout.setSpacing(4)

        self.type_tag = Badge('type', model_type(self.model_data))
        tags_layout.addWidget(self.type_tag)
        self.base_tag = Badge('base', base_model(self.model_data))
        if not self.base_tag.text():
            self.base_tag.hide()
        tags_layout.addWidget(self.base_tag)
        self.main_tag_label = Badge('tag', self.model_data.get('main_tag') or 'General')
        tags_layout.addWidget(self.main_tag_label)
        tags_layout.addStretch()
        info.addLayout(tags_layout)
        self.set_display(240, False)

    def mousePressEvent(self, event):
        if not self._unselect:
            return super().mousePressEvent(event)
        event.accept()
        if event.button() != Qt.LeftButton:
            return
        if not self._supported:
            self.setProperty("unsupported", True)
            self._refresh_style()
            self._flash_timer.start()
            self.clicked.emit(self.model_data)
        elif self.check.isVisible() and self.check.rect().contains(self.check.mapFrom(self, event.pos())):
            self._unselect(self.model_data)
            return
        if self._preview:
            self._preview(self.model_data)

    def _clear_flash(self):
        self.setProperty("unsupported", False)
        self._refresh_style()

    def sync_selection(self, current, unselect=None, preview=None):
        self._unselect = unselect
        self._preview = preview
        self._supported = connection_kind(model_type(self.model_data)) is not None
        if not unselect and self._flash_timer.isActive():
            self._flash_timer.stop()
            self._clear_flash()
        self.check.setToolTip("Remove from active models" if unselect else "")
        self.check.setCursor(Qt.PointingHandCursor if unselect else Qt.ArrowCursor)

        def model_id(model):
            return model.get('id') or model.get('model_id') or model.get('_db_id')
        key = model_id(current)
        selected = bool(key and str(key) == str(model_id(self.model_data)))
        self.square.setVisible(bool(unselect) and self._supported and not selected)
        if bool(self.property('selected')) == selected:
            return
        self.setProperty('selected', selected)
        self.check.setVisible(selected)
        self._refresh_style()

    def _refresh_style(self):
        self.style().unpolish(self)
        self.style().polish(self)
        self.update()

    def set_display(self, width, compact):
        if getattr(self, '_display', None) == (width, compact):
            return
        self._display = (width, compact)
        self.layout().setDirection(QVBoxLayout.LeftToRight if compact else QVBoxLayout.TopToBottom)
        self.setMinimumWidth(200 if compact else width)
        self.setMaximumWidth(16777215 if compact else round(width * 1.5))
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        image_width = min(width - 20, SHOWCASE_SIZE.width())
        slot = QSize(66, 88) if compact else QSize(image_width, round(image_width * 4 / 3))
        self.setFixedHeight(slot.height() + (20 if compact else 104))
        self.image_label.setFixedSize(slot)
        self.check.move(slot.width() - 30, 6)
        self.square.move(self.check.pos())
        if self._thumbnail is not None:
            self._draw_thumbnail()

    def set_model_name(self, name):
        self.model_data['name'] = name
        self.name_label.setText(name)
        self.name_label.setToolTip(name)

    def set_image(self, pixmap):
        if pixmap and not pixmap.isNull():
            self._thumbnail = fit_showcase(pixmap, SHOWCASE_SIZE)
            self._draw_thumbnail()

    def _draw_thumbnail(self):
        self.image_label.setPixmap(fit_showcase(self._thumbnail, self.image_label.size()))
