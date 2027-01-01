from unittest.mock import Mock

import pytest
from PyQt5.QtCore import Qt
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication

from testing_scripts.test_explorer_design import explorer_window


@pytest.fixture
def gallery(explorer_window, monkeypatch):
    w = explorer_window
    manager = w.downloaded_manager
    monkeypatch.setattr(manager, "load_downloaded_models_left", Mock())
    monkeypatch.setattr(manager, "_missing_status", lambda: {})
    monkeypatch.setattr(manager.filter_utils, "sort_downloaded_models", lambda items, sort: items)
    w.show_connection()
    w._left_agg_downloaded = {
        i: dict(id=i, name=f"Sample {i}", type=kind, _downloaded_versions=[i])
        for i, kind in enumerate(["LORA", "Checkpoint", "LORA", "Controlnet"], 1)
    }
    manager.filter_downloaded_models()
    QApplication.processEvents()
    return w


def test_only_corner_selects_and_unselect_restores_order(gallery):
    w = gallery
    first, checkpoint, lora, other = w.model_cards
    for card in (checkpoint, lora):
        QTest.mouseClick(card.image_label, Qt.LeftButton)
        QTest.mouseClick(card.name_label, Qt.LeftButton)
        assert not w.connection_panel.is_active(card.model_data)
        assert card.square.isVisible() and not card.square.icon().isNull()
        QTest.mouseClick(card.square, Qt.LeftButton)
        assert card.check.isVisible() and not card.square.isVisible()
        assert card.check.pos() == card.square.pos()
    assert w.model_cards == [checkpoint, lora, first, other]
    assert w.model_grid_layout.itemAtPosition(0, 0).widget() is checkpoint
    QTest.mouseClick(checkpoint.check, Qt.LeftButton)
    assert w.model_cards == [lora, first, checkpoint, other]
    w.list_button.click()
    QTest.mouseClick(lora.check, Qt.LeftButton)
    assert w.model_cards == [first, checkpoint, lora, other]
    assert lora.square.isVisible()


def test_unsupported_card_flashes_then_recovers(gallery):
    card = gallery.model_cards[-1]
    assert card.square.isHidden()
    QTest.mouseClick(card.image_label, Qt.LeftButton)
    assert card.property("unsupported")
    assert "supports checkpoints and LoRAs" in gallery.status_bar.currentMessage()
    QTest.qWait(570)
    assert not card.property("unsupported")
    assert not gallery.connection_panel.loras


def test_pin_survives_window_changes_and_filtering(gallery):
    w = gallery
    manager = w.downloaded_manager
    w._left_agg_downloaded = {
        i: dict(id=i, name=f"Sample {i}", type="LORA", _downloaded_versions=[i])
        for i in range(1, 131)
    }
    manager.filter_downloaded_models()

    def finish_batch():
        for _ in range(30):
            if not w.progressive_render_timer.isActive():
                return
            manager.render_next_batch()
        pytest.fail("Card window did not settle")

    finish_batch()
    manager._shift_card_window(28)
    finish_batch()
    selected = w.model_cards[8]
    w.connection_panel.select(selected.model_data)
    assert manager._window_models[0][0] == 37
    assert [c.model_data["id"] for c in w.model_cards] == [
        key for key, _ in manager._window_models[28:84]
    ]
    manager._shift_card_window(0)
    finish_batch()
    assert w.model_cards[0].model_data["id"] == 37
    assert w.model_cards[0].property("selected")
    w.search_input.setText("Sample 3")
    manager.filter_downloaded_models()
    finish_batch()
    assert w.model_cards[0].model_data["id"] == 37
    assert all("Sample 3" in card.model_data["name"] for card in w.model_cards)
