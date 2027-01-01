import pytest
from PyQt5.QtWidgets import QApplication

from testing_scripts.test_explorer_design import explorer_window


@pytest.mark.parametrize("destination", ["downloaded_explorer_action", "search_action"])
def test_leaving_connection_keeps_cards_inside_gallery(explorer_window, monkeypatch, destination):
    window = explorer_window
    manager = window.downloaded_manager
    monkeypatch.setattr(manager, "_downloaded_db_change_token", lambda: 1)
    window._left_agg_downloaded_revision = 1
    window._left_agg_downloaded = {
        1: dict(id=1, name="Sample", type="LORA", _downloaded_versions=[1])
    }

    window.connection_action.trigger()
    QApplication.processEvents()
    # Keep the card alive until Qt processes any queued show events.
    old_card = window.model_cards[0]
    assert window.connection_active and old_card.isVisible()

    getattr(window, destination).trigger()
    QApplication.processEvents()

    assert not window.connection_active
    assert window.model_cards
    assert all(card.isVisible() and card.window() is window for card in window.model_cards)
    assert old_card not in [w for w in QApplication.topLevelWidgets() if w.isVisible()]
