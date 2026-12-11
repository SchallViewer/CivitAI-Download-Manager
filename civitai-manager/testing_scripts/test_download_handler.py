import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from PyQt5.QtWidgets import QApplication, QDialog

from ui_helpers import FileSelectionDialog
from window_parts.download_handler import DownloadHandler


class DownloadHandlerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.temp_dir.cleanup()

    def make_main(self, files):
        settings = Mock()
        settings.is_model_type_enabled.return_value = True
        settings.get_download_dir_for_model_type.return_value = self.temp_dir.name

        database = Mock()
        database.is_model_downloaded.return_value = False
        database.rename_model.return_value = (True, None)

        return SimpleNamespace(
            current_model={"id": 10, "name": "Model", "type": "LORA"},
            current_version={"id": 20, "name": "Version", "files": files},
            current_left_view="search",
            settings_manager=settings,
            db_manager=database,
            download_manager=SimpleNamespace(add_download=Mock()),
            status_bar=SimpleNamespace(showMessage=Mock()),
            api_key="",
        )

    def test_file_dialog_never_offers_pickle_tensor_without_safetensors(self):
        files = [
            {"type": "Model", "name": "weights.pt"},
            {"type": "Model", "name": "weights.pth"},
        ]

        dialog = FileSelectionDialog(None, files)
        try:
            self.assertEqual(dialog.get_selected_files(), [])
        finally:
            dialog.close()

    def test_handler_blocks_version_that_only_has_pickle_tensor_files(self):
        main = self.make_main([
            {"type": "Model", "name": "weights.pt"},
            {"type": "Model", "name": "weights.pth"},
        ])

        with patch("window_parts.download_handler.QMessageBox.warning") as warning:
            with patch("window_parts.download_handler.FileSelectionDialog") as dialog:
                DownloadHandler(main).download_selected_version()

        warning.assert_called_once()
        dialog.assert_not_called()
        main.download_manager.add_download.assert_not_called()

    def test_handler_rejects_pickle_returned_by_dialog(self):
        pickle_file = {"type": "Model", "name": "weights.pt"}
        main = self.make_main([
            pickle_file,
            {"type": "Model", "name": "weights.ckpt"},
        ])

        class AcceptedDialog:
            def __init__(self, *_args):
                pass

            def exec_(self):
                return QDialog.Accepted

            def get_selected_files(self):
                return [pickle_file]

        with patch(
            "window_parts.download_handler.FileSelectionDialog", AcceptedDialog
        ):
            DownloadHandler(main).download_selected_version()

        main.download_manager.add_download.assert_not_called()

    def test_multi_download_uses_original_file_extension(self):
        selected_file = {
            "type": "Model",
            "name": "weights.ckpt",
            "downloadUrl": "https://example.test/weights",
        }
        main = self.make_main([
            selected_file,
            {"type": "Model", "name": "weights.bin"},
        ])

        class AcceptedDialog:
            def __init__(self, *_args):
                pass

            def exec_(self):
                return QDialog.Accepted

            def get_selected_files(self):
                return [selected_file]

        with patch(
            "window_parts.download_handler.FileSelectionDialog", AcceptedDialog
        ):
            DownloadHandler(main).download_selected_version()

        task = main.download_manager.add_download.call_args.args[0]
        self.assertTrue(task.file_name.endswith(".ckpt"))
        self.assertTrue(task.save_path.endswith(".ckpt"))


if __name__ == "__main__":
    unittest.main()
