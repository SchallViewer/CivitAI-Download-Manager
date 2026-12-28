from dataclasses import dataclass

from PyQt5.QtCore import QObject, QEvent, Qt
from PyQt5.QtGui import QColor, QPalette
from PyQt5.QtWidgets import QPushButton, QToolButton


@dataclass(frozen=True)
class Tokens:
    bg: str = "#121212"
    surface: str = "#1e1e1e"
    surface_2: str = "#2a2a2a"
    border: str = "#333333"
    border_control: str = "#757575"
    text: str = "#e0e0e0"
    text_secondary: str = "#9e9e9e"
    text_disabled: str = "#757575"
    primary: str = "#7e57c2"
    primary_pressed: str = "#6a45b0"
    primary_text: str = "#b39ddb"
    success_bg: str = "#2e7d32"
    warning_bg: str = "#8a5a00"
    danger_bg: str = "#8b0000"
    icon: str = "#e0e0e0"
    icon_disabled: str = "#616161"
    surface_3: str = "#34343a"
    surface_3_hover: str = "#43434b"
    border_strong: str = "#6b6b75"
    primary_hover: str = "#8560c8"
    danger_tonal_bg: str = "#3a1c1f"
    danger_tonal_fg: str = "#ff9c9c"
    danger_border: str = "#c0505a"
    disabled_fg: str = "#6b6b6b"
    disabled_border: str = "#4a4a4a"
    radius_control: int = 6
    radius_card: int = 8
    font_family: str = '"Segoe UI Variable", "Segoe UI", "Inter", "Roboto", "Helvetica Neue", Arial, sans-serif'
    font_mono: str = '"Cascadia Mono", "Consolas", "DejaVu Sans Mono", monospace'


TOKENS = Tokens()


def _color_group(palette, role, color):
    palette.setColor(QPalette.Active, role, color)
    palette.setColor(QPalette.Inactive, role, color)
    palette.setColor(QPalette.Disabled, role, color)


def build_palette(t=TOKENS):
    palette = QPalette()
    palette.setColor(QPalette.Window, QColor(t.bg))
    palette.setColor(QPalette.WindowText, QColor(t.text))
    palette.setColor(QPalette.Base, QColor(t.surface))
    palette.setColor(QPalette.AlternateBase, QColor(t.surface_2))
    palette.setColor(QPalette.Text, QColor(t.text))
    palette.setColor(QPalette.Button, QColor(t.surface_3))
    palette.setColor(QPalette.ButtonText, QColor(t.text))
    palette.setColor(QPalette.ToolTipBase, QColor(t.surface_2))
    palette.setColor(QPalette.ToolTipText, QColor(t.text))
    palette.setColor(QPalette.Highlight, QColor(t.primary))
    palette.setColor(QPalette.HighlightedText, QColor("#ffffff"))
    palette.setColor(QPalette.PlaceholderText, QColor(t.text_secondary))
    palette.setColor(QPalette.Disabled, QPalette.WindowText, QColor(t.text_disabled))
    palette.setColor(QPalette.Disabled, QPalette.Text, QColor(t.text_disabled))
    palette.setColor(QPalette.Disabled, QPalette.ButtonText, QColor(t.text_disabled))
    return palette


def build_qss(t=TOKENS):
    return f"""
    * {{ font-family: {t.font_family}; font-size: 14px; color: {t.text}; }}
    QMainWindow, QDialog, QWidget#root {{ background: {t.bg}; }}
    QToolTip {{ background: {t.surface_2}; color: {t.text}; border: 1px solid {t.border}; padding: 4px 8px; }}

    QPushButton {{ min-height: 36px; padding: 0 14px; border-radius: {t.radius_control}px; font-weight: 500; }}
    QPushButton[variant="secondary"] {{ background: {t.surface_3}; color: #f0f0f0; border: 1px solid {t.border_strong}; }}
    QPushButton[variant="secondary"]:hover {{ background: {t.surface_3_hover}; color: #ffffff; border: 1px solid {t.primary_text}; }}
    QPushButton[variant="secondary"]:pressed {{ background: #2c2c32; }}
    QPushButton[variant="secondary"]:focus {{ border: 2px solid {t.primary_text}; }}
    QPushButton[variant="primary"] {{ background: {t.primary}; color: #ffffff; border: 1px solid {t.primary}; font-weight: 600; }}
    QPushButton[variant="primary"]:hover {{ background: {t.primary_hover}; border: 1px solid {t.primary_text}; }}
    QPushButton[variant="primary"]:pressed {{ background: {t.primary_pressed}; border: 1px solid {t.primary_pressed}; }}
    QPushButton[variant="primary"]:focus {{ border: 2px solid #d1c4e9; }}
    QPushButton[variant="danger"] {{ background: {t.danger_tonal_bg}; color: {t.danger_tonal_fg}; border: 1px solid {t.danger_border}; }}
    QPushButton[variant="danger"]:hover {{ background: #4d2327; color: #ffb3b3; border: 1px solid #ff8a8a; }}
    QPushButton[variant="danger"]:pressed {{ background: #2e1517; }}
    QPushButton[variant="confirm-danger"] {{ background: {t.danger_bg}; color: #ffffff; border: 1px solid {t.danger_bg}; }}
    QPushButton:disabled {{ background: transparent; color: {t.disabled_fg}; border: 1px dashed {t.disabled_border}; font-weight: 400; }}
    QPushButton:checked {{ background: {t.primary}; color: #ffffff; border: 1px solid {t.primary}; }}

    QLineEdit, QComboBox, QSpinBox, QPlainTextEdit, QTextEdit {{
        background: {t.surface_2}; border: 1px solid {t.border_control}; border-radius: {t.radius_control}px; padding: 6px 8px;
        selection-background-color: {t.primary}; selection-color: #ffffff; }}
    QLineEdit:focus, QComboBox:focus, QPlainTextEdit:focus, QTextEdit:focus {{ border: 2px solid {t.primary_text}; }}

    QListWidget, QTreeWidget, QTableWidget, QTableView {{
        background: {t.surface_2}; color: {t.text}; border: 1px solid {t.border}; border-radius: {t.radius_control}px; }}
    QListWidget::item:selected, QTreeWidget::item:selected, QTableWidget::item:selected {{
        background: {t.primary}; color: #ffffff; }}
    QHeaderView::section {{ background: {t.surface}; color: {t.text_secondary}; border: none; padding: 6px 8px; }}

    QScrollBar:vertical {{ background: transparent; width: 10px; margin: 0; }}
    QScrollBar::handle:vertical {{ background: {t.border_control}; border-radius: 5px; min-height: 24px; }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; width: 0; }}
    QScrollBar:horizontal {{ background: transparent; height: 10px; }}
    QScrollBar::handle:horizontal {{ background: {t.border_control}; border-radius: 5px; min-width: 24px; }}
    QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ height: 0; width: 0; }}

    QSplitter::handle {{ background: {t.border}; width: 1px; }}
    QSplitter::handle:hover {{ background: {t.primary_text}; }}
    QCheckBox::indicator {{ width: 16px; height: 16px; border: 1px solid {t.border_control}; border-radius: 4px; background: {t.surface_2}; }}
    QCheckBox::indicator:checked {{ background: {t.primary}; border: 1px solid {t.primary}; }}
    """


def set_variant(button, variant):
    button.setProperty("variant", variant)
    button.style().unpolish(button)
    button.style().polish(button)


class ButtonCursorFilter(QObject):
    def eventFilter(self, obj, event):
        if isinstance(obj, (QPushButton, QToolButton)) and event.type() in (QEvent.Enter, QEvent.EnabledChange):
            obj.setCursor(Qt.PointingHandCursor if obj.isEnabled() else Qt.ArrowCursor)
        return False