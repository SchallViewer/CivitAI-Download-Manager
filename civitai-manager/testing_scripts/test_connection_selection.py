"""Restoring explorer details must not modify the local workflow."""
from unittest.mock import Mock

from PyQt5.QtWidgets import QApplication

from testing_scripts.test_explorer_design import explorer_window


def test_restoring_explorer_selection_does_not_add_a_lora(explorer_window, monkeypatch):
    window = explorer_window
    manager = window.downloaded_manager
    monkeypatch.setattr(manager, "load_downloaded_models_left", Mock())
    card = manager._build_card(dict(id=101, name="Portrait", type="LORA",
                                    _downloaded_versions=[501]), {})
    window.model_cards.append(card)
    window.connection_action.trigger()
    manager.restore_downloaded_selection(101)
    assert not window.connection_panel.loras
    card.clicked.emit(card.model_data)
    assert window.connection_panel.is_active(card.model_data)


def test_connection_preserves_local_stack_and_gallery_selection(explorer_window, monkeypatch):
    window = explorer_window
    manager = window.downloaded_manager
    monkeypatch.setattr(manager, "load_downloaded_models_left", Mock())
    window.connection_action.trigger()
    panel = window.connection_panel
    card = window.model_cards[0]
    model = dict(card.model_data, _downloaded_versions=["11", 11])
    window.show_downloaded_model_details(model)
    window.show_downloaded_model_details(model)
    QApplication.processEvents()
    assert panel.isVisible() and not window.right_panel.isVisible()
    assert panel.mapTo(window, panel.rect().topLeft()).x() < window.model_list_container.mapTo(
        window, window.model_list_container.rect().topLeft()).x()
    assert len(panel.loras) == 1 and card.check.isVisible()
    row = panel.loras["1"]
    assert row.version.count() == 1 and row.version.currentText() == "v1"
    row.model.slider.setValue(73)
    assert row.clip.value.value() == 0.73
    row.separate.click()
    row.clip.value.setValue(-0.25)
    assert row.model.value.value() == 0.73
    row.enabled_button.click()
    assert not card.check.isVisible() and not row.model.isEnabled()
    window.show_downloaded_explorer()
    assert panel.isHidden() and not window.right_panel.isHidden()
    window.show_connection()
    assert row.clip.value.value() == -0.25 and not row.enabled_button.isChecked()
    row.remove.click()
    assert not panel.loras


def test_connection_swaps_one_checkpoint_without_clearing_loras(explorer_window, monkeypatch):
    window = explorer_window
    monkeypatch.setattr(window.downloaded_manager, "load_downloaded_models_left", Mock())
    window.show_connection()
    panel = window.connection_panel
    panel.select(dict(id=101, type="LORA", _downloaded_versions=[1]))
    for model_id in (102, 103):
        panel.select(dict(id=model_id, type="Checkpoint", _downloaded_versions=[2, 3]))
    panel.checkpoint.version.setCurrentIndex(1)
    assert panel.checkpoint.key == "103" and panel.checkpoint.version.currentData() == "3"
    assert len(panel.loras) == 1
    panel.checkpoint.remove.click()
    assert panel.checkpoint is None
