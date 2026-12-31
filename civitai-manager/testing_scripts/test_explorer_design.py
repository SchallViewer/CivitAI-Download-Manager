import os
from unittest.mock import MagicMock

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import pytest
from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import Qt
import main
import main_window
from new_style.window import NewStyleWindow
from settings import SettingsManager
from new_style.components import ModelCard
from ui_components import ModelCard as ClassicCard


class Settings(dict):
    resolve_main_tag = SettingsManager.resolve_main_tag
    select_main_tag = SettingsManager.select_main_tag


@pytest.fixture
def explorer_window(monkeypatch, request):
    app = QApplication.instance() or QApplication([])
    for name in ('DatabaseManager', 'DownloadManager', 'CivitaiAPI', 'DownloadNotificationHandler',
                 'QSystemTrayIcon', 'load_debug_options'):
        monkeypatch.setattr(main_window, name, MagicMock())
    settings = Settings(api_key='dummy', main_tag_aliases=[{'tag': 'character', 'alias': 'chr'}])
    args = main.parse_args(getattr(request, 'param', ['--new-style']))
    window = main.window_class(args.new_style)(settings)
    window.setAttribute(Qt.WA_DontShowOnScreen)
    window.resize(1220, 700)
    window.show()
    window.db_manager.get_downloaded_file_info.return_value = None
    window.db_manager.is_model_downloaded.return_value = True
    window.db_manager.has_download_record.return_value = True
    window.db_manager.get_version_images.return_value = []
    window.model_cards = [window.model_card_class(dict(
        id=i, name='Test', type='LORA', tags=['character'],
        modelVersions=[dict(id=10, name='v2', baseModel='Anima', trainedWords=['trigger']),
                       dict(id=11, name='v1', baseModel='Pony')],
    )) for i in range(1, 9)]
    window.relayout_model_cards()
    app.processEvents()
    yield window
    window.hide()
    window.deleteLater()
    app.processEvents()


def test_selected_version_badges_and_actions(explorer_window):
    w = explorer_window
    w.enter_downloaded_mode()
    card = w.model_cards[2]
    w.show_downloaded_model_details(card.model_data)
    assert card.check.isVisible()
    assert w.downloaded_badge.isVisible()
    assert w.version_list.currentRow() == 0
    assert w.copy_words_btn.isEnabled()
    assert card.main_tag_label.text() == 'chr'
    for grid, inspector in ((card.type_tag, w.model_type_label), (card.base_tag, w.model_base_tag),
                            (card.main_tag_label, w.model_primary_tag_label)):
        assert grid.styleSheet() == inspector.styleSheet()
    w.version_list.setCurrentRow(1)
    assert w.current_version['id'] == 11
    assert w.model_base_tag.text() == 'Pony'
    assert w.model_base_tag.styleSheet() != card.base_tag.styleSheet()
    assert not w.copy_words_btn.isEnabled()
    w._refresh_model_cards(main_tag='style')
    assert card.main_tag_label.styleSheet() != w.model_primary_tag_label.styleSheet()
    w.enter_search_mode()
    w.show_model_details(w.model_cards[0].model_data)
    assert w.version_list.currentRow() == -1
    assert not w.download_btn.isEnabled()
    assert not card.check.isVisible()
    assert not w.downloaded_badge.isVisible()


def test_minimum_window_fits_two_columns_and_switches_views(explorer_window):
    w = explorer_window
    assert w.compute_columns() >= 2
    assert w.model_cards[1].geometry().right() < w.scroll_area.viewport().width()
    w.list_button.click()
    assert w.compute_columns() == 1
    assert w.model_grid_layout.itemAtPosition(1, 0).widget() == w.model_cards[1]
    assert not w.thumbnail_size.isEnabled()
    w.grid_button.click()
    assert w.thumbnail_size.isEnabled()
    w.resize(1920, 1008)
    QApplication.processEvents()
    assert w.compute_columns() == 4
    assert w.model_grid_layout.itemAtPosition(0, 3).widget() == w.model_cards[3]
    w.thumbnail_size.setValue(340)
    assert w.compute_columns() == 3
    assert w.model_grid_layout.itemAtPosition(1, 0).widget() == w.model_cards[3]


def test_unsupported_version_warning_remains_visible_above_fixed_actions(explorer_window):
    w = explorer_window
    model = w.model_cards[0].model_data
    model['modelVersions'][0]['files'] = [dict(type='Model', name='unsafe.pt')]
    w.show_model_details(model)
    w.version_list.setCurrentRow(0)
    w.enter_downloaded_mode()
    w.enter_search_mode()
    QApplication.processEvents()
    assert w.security_warning_label.isVisible()
    assert not w.details_scroll.isAncestorOf(w.security_warning_label)
    assert not w.download_btn.isEnabled()


@pytest.mark.parametrize("explorer_window, expected_window, expected_card", [
    ([], main_window.MainWindow, ClassicCard),
    (["--new-style"], NewStyleWindow, ModelCard),
], indirect=["explorer_window"])
def test_style_selection_applies_to_search_and_library(explorer_window, expected_window, expected_card):
    w = explorer_window
    assert type(w) is expected_window
    assert hasattr(w, "thumbnail_size") == (expected_window is NewStyleWindow)
    model = w.model_cards[0].model_data
    assert w.downloaded_filename_group.isHidden()
    w.enter_downloaded_mode()
    w.db_manager.get_downloaded_file_info.return_value = {
        "file_path": os.path.join("models", "weights.safetensors"),
    }
    w.downloaded_manager.create_and_add_card(model, {})
    assert type(w.model_cards[-1]) is expected_card
    w.show_downloaded_model_details(model)
    assert w.version_list.currentRow() == 0
    assert w.downloaded_filename_edit.isVisible()
    assert w.downloaded_filename_edit.text() == "weights.safetensors"
    w.toggle_filename_edit()
    assert w.downloaded_filename_edit.text() == "weights"
    assert not w.downloaded_filename_edit.isReadOnly()
    w.enter_search_mode()
    assert w.downloaded_filename_group.isHidden()
    w.add_models_to_grid([model])
    assert type(w.model_cards[-1]) is expected_card
    w.show_model_details(model)
    assert w.model_name.text() == model["name"]
    assert w.version_list.currentRow() == -1
