import os
import tempfile
import unittest

from model_recovery import RecoveryWorker
from model_recovery import RecoveryProgressDialog
from PyQt5.QtWidgets import QApplication


class RecoveryPathTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_find_model_files_across_folders_without_duplicates(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            checkpoint_folder = os.path.join(temp_dir, "checkpoints")
            lora_folder = os.path.join(temp_dir, "loras")
            nested_folder = os.path.join(checkpoint_folder, "nested")
            os.makedirs(nested_folder)
            os.makedirs(lora_folder)

            model_paths = [
                os.path.join(checkpoint_folder, "checkpoint.safetensors"),
                os.path.join(nested_folder, "nested.ckpt"),
                os.path.join(lora_folder, "lora.pt"),
            ]
            for path in model_paths:
                with open(path, "wb") as model_file:
                    model_file.write(b"model")
            with open(os.path.join(lora_folder, "notes.txt"), "wb") as other_file:
                other_file.write(b"not a model")

            worker = RecoveryWorker(
                [checkpoint_folder, nested_folder, lora_folder], None, ""
            )
            found_paths = {
                os.path.normcase(os.path.abspath(path))
                for path in worker.find_model_files()
            }
            expected_paths = {
                os.path.normcase(os.path.abspath(path))
                for path in model_paths
            }

            self.assertEqual(found_paths, expected_paths)

    def test_only_checked_folders_are_selected(self):
        folders = [
            {"path": "C:\\models\\checkpoints", "label": "Checkpoint"},
            {"path": "C:\\models\\loras", "label": "LORA"},
        ]
        dialog = RecoveryProgressDialog(folders, None, "")
        dialog.folder_checkboxes[1][1].setChecked(False)

        self.assertEqual(
            dialog.get_selected_download_folders(),
            ["C:\\models\\checkpoints"],
        )
        dialog.close()


if __name__ == "__main__":
    unittest.main()
