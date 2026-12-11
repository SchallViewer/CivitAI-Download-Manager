import os
import tempfile
import unittest

from window_parts.downloaded_manager import DownloadedManager
from window_parts.main_window_mixins.details_mixin import DetailsMixin


class FakeButton:
    def __init__(self):
        self.enabled = False
        self.visible = False

    def setEnabled(self, enabled):
        self.enabled = enabled

    def setVisible(self, visible):
        self.visible = visible


class FakeVersionItem:
    def __init__(self, version):
        self.version = version

    def data(self, _role):
        return self.version


class FakeVersionList:
    def __init__(self, item, on_select):
        self.item_value = item
        self.on_select = on_select

    def count(self):
        return 1

    def item(self, _index):
        return self.item_value

    def setCurrentRow(self, _index):
        self.on_select(self.item_value)


class DownloadedShowInFolderTests(unittest.TestCase):
    def test_single_version_remains_enabled_after_model_details_load(self):
        with tempfile.NamedTemporaryFile(delete=False) as downloaded_file:
            file_path = downloaded_file.name
        self.addCleanup(lambda: os.path.exists(file_path) and os.remove(file_path))

        model = {"id": 10, "_downloaded_versions": [20]}
        version = {"id": 20}
        main = type("MainWindow", (DetailsMixin,), {})()
        main.current_left_view = "downloaded"
        main.show_in_folder_btn = FakeButton()
        main.download_btn = FakeButton()
        main.db_manager = type(
            "Database",
            (),
            {"get_downloaded_file_info": lambda _self, _model_id, _version_id: {
                "file_path": file_path
            }},
        )()
        main._normalize_version_payload = lambda payload: payload
        main.version_list = FakeVersionList(
            FakeVersionItem(version),
            lambda _item: (
                setattr(main, "_last_downloaded_file_path", file_path),
                main._update_show_in_folder_state(),
            ),
        )
        main.show_model_details = lambda data: (
            setattr(main, "current_model", data),
            setattr(main, "_last_downloaded_file_path", None),
        )

        manager = DownloadedManager.__new__(DownloadedManager)
        manager.main_window = main
        manager.show_downloaded_model_details(model)

        self.assertIsNone(main._last_downloaded_file_path)
        self.assertFalse(main.show_in_folder_btn.enabled)

        main.version_item_clicked(FakeVersionItem(version))

        self.assertEqual(main._last_downloaded_file_path, file_path)
        self.assertTrue(main.show_in_folder_btn.enabled)

    def test_reclicking_selected_version_refreshes_path_state(self):
        with tempfile.NamedTemporaryFile(delete=False) as downloaded_file:
            file_path = downloaded_file.name
        self.addCleanup(lambda: os.path.exists(file_path) and os.remove(file_path))

        details = DetailsMixin()
        details.current_left_view = "downloaded"
        details.current_model = {"id": 10}
        details.current_version = {"id": 20}
        details.show_in_folder_btn = FakeButton()
        details.db_manager = type(
            "Database",
            (),
            {"get_downloaded_file_info": lambda _self, _model_id, _version_id: {
                "file_path": file_path
            }},
        )()
        details._normalize_version_payload = lambda payload: payload

        details.version_item_clicked(FakeVersionItem({"id": 20}))

        self.assertEqual(details._last_downloaded_file_path, file_path)
        self.assertTrue(details.show_in_folder_btn.enabled)

    def test_refreshing_downloaded_panel_clears_selected_path(self):
        main = type("MainWindow", (), {})()
        main.current_left_view = "downloaded"
        main._last_downloaded_file_path = "stale-path"
        main.show_in_folder_btn = FakeButton()
        main.show_in_folder_btn.setEnabled(True)
        main._update_show_in_folder_state = lambda: DetailsMixin._update_show_in_folder_state(main)
        main._downloaded_lazy_scroll_connected = True
        main.model_grid_layout = type(
            "GridLayout", (), {"count": lambda _self: 0}
        )()
        main.model_cards = []
        main.db_manager = type("Database", (), {"get_downloaded_models": lambda _self: []})()

        manager = DownloadedManager.__new__(DownloadedManager)
        manager.main_window = main
        main._left_agg_downloaded = {}
        main._left_agg_downloaded_revision = None
        manager._downloaded_db_change_token = lambda: None
        manager.load_downloaded_models_left(apply_filters=False)

        self.assertIsNone(main._last_downloaded_file_path)
        self.assertFalse(main.show_in_folder_btn.enabled)


if __name__ == "__main__":
    unittest.main()
