from types import SimpleNamespace
from unittest.mock import Mock

from window_parts.downloaded_manager import DownloadedManager


def test_downloaded_load_finishing_after_view_switch_preserves_search():
    manager = DownloadedManager.__new__(DownloadedManager)
    manager.main_window = SimpleNamespace(current_left_view="search")
    manager._downloaded_db_change_token = Mock(return_value=(1, 1))
    manager._pending_configure_downloaded_filters = True
    manager._pending_apply_downloaded_filters = True
    manager.setup_downloaded_filters = Mock()
    manager.filter_downloaded_models = Mock()

    manager._on_downloaded_models_loaded((1, 1), {})

    manager.setup_downloaded_filters.assert_not_called()
    manager.filter_downloaded_models.assert_not_called()

    manager.main_window.current_left_view = "downloaded"
    manager._finish_downloaded_models_load()

    manager.setup_downloaded_filters.assert_called_once()
    manager.filter_downloaded_models.assert_called_once()


def test_stale_downloaded_load_does_not_restart_in_search():
    manager = DownloadedManager.__new__(DownloadedManager)
    manager.main_window = SimpleNamespace(current_left_view="search")
    manager._downloaded_db_change_token = Mock(return_value=(2, 1))
    manager._pending_apply_downloaded_filters = True
    manager._pending_configure_downloaded_filters = True
    manager.load_downloaded_models_left = Mock()

    manager._on_downloaded_models_loaded((1, 1), {})
    manager._on_downloaded_models_worker_finished()

    manager.load_downloaded_models_left.assert_not_called()
