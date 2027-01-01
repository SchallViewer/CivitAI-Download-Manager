"""Connection fields change on explicit input and leave scrolling to the stack."""

from PyQt5.QtCore import QLocale, Qt
from PyQt5.QtWidgets import QHBoxLayout, QPushButton, QSpinBox, QWidget


class IgnoreWheel:
    def wheelEvent(self, event):
        event.ignore()


class PortValue(IgnoreWheel, QSpinBox):
    def __init__(self):
        super().__init__()
        self.setRange(1, 65535)
        self.setValue(8188)
        self.setAccessibleName("Local ComfyUI port")


class NumberEditor(QWidget):
    def __init__(self, field, title):
        super().__init__()
        locale = QLocale.c()
        locale.setNumberOptions(QLocale.RejectGroupSeparator | QLocale.OmitGroupSeparator)
        field.setLocale(locale)
        field.setButtonSymbols(field.NoButtons)
        field.setAlignment(Qt.AlignCenter)
        field.setKeyboardTracking(False)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        layout.addWidget(self._button("−", "Decrease " + title, field.stepDown))
        layout.addWidget(field)
        layout.addWidget(self._button("+", "Increase " + title, field.stepUp))

    @staticmethod
    def _button(symbol, label, step):
        button = QPushButton(symbol, objectName="step")
        button.setFixedWidth(25)
        button.setAccessibleName(label)
        button.setToolTip(label)
        button.clicked.connect(step)
        return button
