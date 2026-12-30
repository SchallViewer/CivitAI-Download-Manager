"""Styles shared by the model browser and its inspector."""
from PyQt5.QtCore import Qt

from constants import PRIMARY_COLOR, SECONDARY_COLOR
from window_parts.icons import asset_icon, light_icon

CONTROLS = """
QWidget#gallery, QWidget#inspector, QScrollArea { background: #121212; }
QLabel { color: #e0e0e0; font: 14px "Segoe UI"; }
QPushButton, QComboBox {
    background: #404044; color: #fafafa; border: 2px solid transparent;
    border-radius: 6px; padding: 0 10px; min-height: 32px;
    font: 600 13px "Segoe UI";
}
QPushButton:hover, QComboBox:hover { background: #54545b; }
QPushButton[role="primary"], QPushButton:checked { background: %s; color: white; }
QPushButton[role="primary"]:hover, QPushButton:checked:hover { background: #8963ce; }
QPushButton[role="danger"] { background: #9b2931; }
QPushButton[role="danger"]:hover { background: #be3842; }
QPushButton[role="icon"] { min-height: 24px; padding: 0; }
QPushButton:enabled:pressed { background: #553593; }
QPushButton:disabled, QComboBox:disabled { background: #303034; color: #a3a3ab; }
QPushButton:focus, QComboBox:focus { border-color: %s; }
QLineEdit, QTextEdit {
    background: #202022; color: #fafafa; border: 1px solid #646468;
    border-radius: 6px; padding: 7px 10px; font: 14px "Segoe UI";
}
QLineEdit:focus, QTextEdit:focus { border-color: %s; }
QAbstractItemView { background: #232326; color: #eee; selection-background-color: %s; selection-color: white; }
QGroupBox { color: #ccc; font: 600 13px "Segoe UI"; border: 1px solid #46464f;
    border-radius: 6px; margin-top: 12px; padding-top: 6px; }
QGroupBox::title { subcontrol-origin: margin; left: 9px; padding: 0 5px; }
QListWidget { border: none; border-radius: 5px; font: 13px "Segoe UI"; }
QListWidget::item { padding: 9px; }
QListWidget::item:hover:!selected { background: #414146; }
QScrollArea { border: none; }
QScrollBar:vertical { background: #191919; width: 10px; }
QScrollBar::handle:vertical { background: #626268; min-height: 24px; border-radius: 5px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
""" % (PRIMARY_COLOR.name(), SECONDARY_COLOR.name(), SECONDARY_COLOR.name(), PRIMARY_COLOR.name())


def style_button(button, role):
    button.setProperty('role', role)
    button.setCursor(Qt.PointingHandCursor)
    return button
