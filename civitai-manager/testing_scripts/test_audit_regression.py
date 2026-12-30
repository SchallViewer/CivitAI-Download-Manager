import os
import tempfile
import unittest
from unittest.mock import Mock, patch

from PyQt5.QtWidgets import QApplication

from download_manager import DownloadTask
from settings import SettingsManager
from window_parts.main_window_mixins.layout_mixin import LayoutMixin
from window_parts.main_window_mixins.cleanup_mixin import CleanupMixin
from window_parts.model_utils import ModelDataUtils


class DownloadIntegrityTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_download_writes_part_then_atomically_replaces_final(self):
        final_path = os.path.join(self.temp_dir.name, "model.safetensors")
        response = Mock()
        response.headers = {"content-length": "4"}
        response.raise_for_status.return_value = None
        response.iter_content.return_value = [b"ab", b"cd"]
        response.__enter__ = Mock(return_value=response)
        response.__exit__ = Mock(return_value=False)

        task = DownloadTask("model.safetensors", "https://example.test/file", final_path)

        with patch("download_manager.requests.get", return_value=response):
            task.run()

        self.assertTrue(os.path.isfile(final_path))
        with open(final_path, "rb") as stream:
            self.assertEqual(stream.read(), b"abcd")
        self.assertFalse(os.path.exists(final_path + ".part"))
        response.close.assert_called_once()

    def test_download_rejects_wrong_content_length(self):
        final_path = os.path.join(self.temp_dir.name, "model.safetensors")
        response = Mock()
        response.headers = {"content-length": "10"}
        response.raise_for_status.return_value = None
        response.iter_content.return_value = [b"ab"]
        response.__enter__ = Mock(return_value=response)
        response.__exit__ = Mock(return_value=False)

        task = DownloadTask("model.safetensors", "https://example.test/file", final_path)

        with patch("download_manager.requests.get", return_value=response):
            task.run()

        self.assertFalse(os.path.exists(final_path))
        self.assertFalse(os.path.exists(final_path + ".part"))

    def test_cancelled_download_leaves_no_final_or_part_file(self):
        final_path = os.path.join(self.temp_dir.name, "model.safetensors")
        response = Mock()
        response.headers = {"content-length": "4"}
        response.raise_for_status.return_value = None
        response.iter_content.return_value = [b"ab", b"cd"]
        response.__enter__ = Mock(return_value=response)
        response.__exit__ = Mock(return_value=False)

        task = DownloadTask("model.safetensors", "https://example.test/file", final_path)
        task.cancel()

        with patch("download_manager.requests.get", return_value=response):
            task.run()

        self.assertFalse(os.path.exists(final_path))
        self.assertFalse(os.path.exists(final_path + ".part"))


class SettingsRegressionTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.config_path = os.path.join(self.temp_dir.name, "config.json")
        self.manager = object.__new__(SettingsManager)
        self.manager.config_path = self.config_path
        self.manager.defaults = {
            "api_key": "",
            "download_dir": os.path.join(self.temp_dir.name, "downloads"),
            "model_download_paths": [{"model_type": "Checkpoint", "download_dir": ""}],
            "model_type_enabled": {"Checkpoint": True},
            "api_key_manager_version": 2,
            "max_concurrent": 3,
            "nsfw_filter": True,
            "auto_import": True,
            "auto_load_popular": False,
            "debug_options": {},
            "main_tag_aliases": [],
            "registry_path": r"HKCU\Software\CivitaiManager\DownloadManager",
        }
        os.makedirs(self.manager.defaults["download_dir"], exist_ok=True)
        self.manager._config_data = self.manager._build_default_config()

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_invalid_import_preserves_memory_and_config_file(self):
        with open(self.config_path, "w", encoding="utf-8") as stream:
            stream.write('{"download_folder":"old"}')
        before = dict(self.manager._config_data)

        import_path = os.path.join(self.temp_dir.name, "import.json")
        with open(import_path, "w", encoding="utf-8") as stream:
            stream.write('{"download_folder": 123, "max_concurrent": 4}')

        with self.assertRaises(Exception):
            self.manager.import_settings(import_path)

        self.assertEqual(self.manager._config_data, before)
        with open(self.config_path, "r", encoding="utf-8") as stream:
            self.assertEqual(stream.read(), '{"download_folder":"old"}')

    def test_clearing_checkpoint_syncs_legacy_to_default(self):
        self.manager.set_model_download_paths([
            {"model_type": "Checkpoint", "download_dir": ""},
        ])
        self.assertEqual(
            self.manager.get("download_dir"),
            self.manager.defaults["download_dir"],
        )


class FilenameRegressionTests(unittest.TestCase):
    def test_reserved_windows_name_is_not_used(self):
        filename = ModelDataUtils.build_download_filename(
            "CON", "Version", "model.safetensors"
        )
        stem = os.path.splitext(filename)[0].upper()
        self.assertNotIn(stem, {
            "CON", "PRN", "AUX", "NUL",
            *(f"COM{i}" for i in range(1, 10)),
            *(f"LPT{i}" for i in range(1, 10)),
        })

    def test_full_filename_is_bounded_and_preserves_extension(self):
        filename = ModelDataUtils.build_download_filename(
            "M" * 300,
            "V" * 300,
            "source.safetensors",
            ["T" * 300],
        )
        self.assertLessEqual(len(filename), 240)
        self.assertTrue(filename.endswith(".safetensors"))

    def test_deep_directory_reduces_filename_for_windows_path_limit(self):
        destination = os.path.join("C:\\", "x" * 220)
        filename = ModelDataUtils.build_download_filename(
            "M" * 100,
            "V" * 100,
            "source.safetensors",
            destination_dir=destination,
        )
        self.assertLessEqual(len(os.path.abspath(os.path.join(destination, filename))), 260)


class LayoutRegressionTests(unittest.TestCase):
    def test_resize_inside_same_column_range_does_not_relayout(self):
        main = type("MainWindow", (CleanupMixin,), {
            "_relayout_in_progress": False,
            "_details_panel_hidden": True,
            "_last_model_grid_columns": 2,
            "compute_columns": lambda self: 2,
            "relayout_model_cards": Mock(),
            "details_panel_reopen_button": Mock(),
            "position_details_panel_button": lambda self: None,
        })()
        main._position_details_panel_button = main.position_details_panel_button

        with patch("window_parts.main_window_mixins.layout_mixin.QMainWindow.resizeEvent"):
            LayoutMixin.resizeEvent(main, Mock())

        main.relayout_model_cards.assert_not_called()


class ShutdownRegressionTests(unittest.TestCase):
    def test_close_waits_for_workers_before_closing_database(self):
        download_manager = Mock()
        download_manager.get_active_downloads.return_value = []
        download_manager.has_active_workers.return_value = False
        db_manager = Mock()

        event = Mock()
        main = type("MainWindow", (CleanupMixin,), {
            "download_manager": download_manager,
            "db_manager": db_manager,
        })()

        CleanupMixin.closeEvent(main, event)

        download_manager.begin_shutdown.assert_called_once()
        db_manager.conn.close.assert_called_once()
        event.accept.assert_called_once()


if __name__ == "__main__":
    unittest.main()
