"""Scrolling through the stack must not edit or sync any row."""
from PyQt5.QtCore import QPoint, QPointF, Qt
from PyQt5.QtGui import QWheelEvent
from PyQt5.QtWidgets import QApplication

from testing_scripts.test_explorer_design import explorer_window


def wheel_down(widget):
    pos = widget.rect().center()
    event = QWheelEvent(QPointF(pos), QPointF(widget.mapToGlobal(pos)),
                        QPoint(), QPoint(0, -120), Qt.NoButton, Qt.NoModifier,
                        Qt.NoScrollPhase, False)
    QApplication.sendEvent(widget, event)
    assert not event.isAccepted()


def test_wheel_does_not_select_version_or_change_strengths(explorer_window):
    panel = explorer_window.connection_panel
    panel.select(dict(id=1, type="Checkpoint", _downloaded_versions=[10, 11]))
    panel.select(dict(id=2, type="LORA", _downloaded_versions=[12, 13]))
    row = panel.loras["2"]
    row.separate.click()
    panel.sync.dirty.clear()
    for widget in (row.version, panel.checkpoint.version, row.model.slider, row.clip.slider,
                   row.model.value, row.clip.value, row.model.value.lineEdit()):
        widget.setFocus()
        wheel_down(widget)
    assert not panel.sync.dirty
    assert row.version.currentData() == "12"
    assert panel.checkpoint.version.currentData() == "10"
    assert row.model.value.value() == row.clip.value.value() == 1
