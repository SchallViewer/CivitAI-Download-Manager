from unittest.mock import Mock

import pytest
from PyQt5.QtCore import Qt
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication

from testing_scripts.test_explorer_design import explorer_window


@pytest.fixture
def connection(explorer_window, monkeypatch):
    window = explorer_window
    monkeypatch.setattr(window.downloaded_manager, "load_downloaded_models_left", Mock())
    window.connection_action.trigger()
    QApplication.processEvents()
    return window


@pytest.mark.parametrize("kind", ["Checkpoint", "LORA"])
def test_check_removes_only_the_clicked_assignment(connection, kind):
    card = connection.model_cards[0]
    card.model_data.update(type=kind, _downloaded_versions=[10])
    panel = connection.connection_panel
    panel.select(dict(id=99, type="LORA", _downloaded_versions=[13]))
    panel.select(card.model_data)
    QApplication.processEvents()
    assert card.check.isVisible()
    QTest.mouseClick(card.check, Qt.LeftButton)
    assert not card.check.isVisible()
    assert panel.checkpoint is None
    assert list(panel.loras) == ["99"]


def test_collapsing_preserves_settings_and_frees_gallery_space(connection):
    w = connection
    panel = w.connection_panel
    panel.select(dict(id=123, type="LORA", _downloaded_versions=[10, 11]))
    row = panel.loras["123"]
    row.version.setCurrentIndex(1)
    row.model.slider.setValue(42)
    width = w.scroll_area.width()
    w.connection_toggle.click()
    QApplication.processEvents()
    assert w.scroll_area.width() > width + 300
    assert w.connection_toggle.isVisible()
    w.show_downloaded_explorer()
    assert w.connection_toggle.isHidden()
    w.show_connection()
    QApplication.processEvents()
    assert w.connection_splitter.sizes()[0] == 0
    w.connection_toggle.click()
    QApplication.processEvents()
    assert w.connection_splitter.sizes()[0] == 350
    assert row.version.currentData() == "11"
    assert row.model.value.value() == 0.42
