"""The connection port needs explicit edits, even while the pointer is over it."""
from PyQt5.QtCore import Qt
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QPushButton
from unittest.mock import MagicMock

from testing_scripts.test_connection_wheel import wheel_down, explorer_window


def test_port_ignores_wheel_and_uses_single_integer_steps(explorer_window, monkeypatch):
    sync = explorer_window.connection_panel.sync
    monkeypatch.setattr(sync, "socket", MagicMock())
    sync.port.setFocus()
    wheel_down(sync.port)
    assert sync.port.value() == 8188
    buttons = {b.text(): b for b in sync.findChildren(QPushButton, "step")}
    buttons["+"].click()
    assert sync.port.value() == 8189
    buttons["−"].click()
    assert sync.port.value() == 8188
    sync.port.selectAll()
    QTest.keyClicks(sync.port, "18289")
    QTest.keyClick(sync.port, Qt.Key_Return)
    sync.toggle.click()
    assert sync.socket.open.call_args.args[0].port() == 18289
    assert not any(widget.isEnabled() for widget in (sync.port, *buttons.values()))
    sync.toggle.click()
    assert all(widget.isEnabled() for widget in (sync.port, *buttons.values()))
