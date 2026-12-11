import os
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import Qt

from ui_components import CheckableTreeFilter
from window_parts.model_filter_utils import ModelFilterUtils
from window_parts.search_manager import SearchManager


class FakeSignal:
    def connect(self, callback):
        pass


class FakeSearchWorker:
    def __init__(self, api, params):
        self.params = params
        self.search_completed = FakeSignal()
        self.search_error = FakeSignal()
        self.finished = FakeSignal()

    def isRunning(self):
        return False

    def start(self):
        pass


class CheckableTreeFilterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_selecting_children_updates_parent_and_preserves_multiple_values(self):
        filter_widget = CheckableTreeFilter("Model")
        filter_widget.set_items("All Models", [
            ("Checkpoints", "Checkpoint"),
            ("LoRAs", "LORA"),
        ])
        root = filter_widget._tree.topLevelItem(0)

        root.child(0).setCheckState(0, Qt.Unchecked)

        self.assertEqual(filter_widget.selected_values(), ["LORA"])
        self.assertEqual(root.checkState(0), Qt.PartiallyChecked)

        root.setCheckState(0, Qt.Checked)
        self.assertTrue(filter_widget.is_all_selected())
        self.assertEqual(filter_widget.selected_values(), ["Checkpoint", "LORA"])

    def test_selected_model_filters_reject_missing_metadata(self):
        self.assertFalse(ModelFilterUtils.matches_model_type("", "Checkpoint"))
        self.assertFalse(ModelFilterUtils.matches_base_model("", "SD 1.5"))

    def test_multiple_model_and_base_selections_are_sent_to_api(self):
        main = type("MainWindow", (), {})()
        main.api_key = "test"
        main.model_has_more = True
        main.model_page = 0
        main.search_cursor = None
        main._loading_models = False
        main.api = object()
        main.search_input = type("SearchInput", (), {"text": lambda self: ""})()
        main.model_type_combo = CheckableTreeFilter("Model")
        main.model_type_combo.set_items("All Models", [
            ("Checkpoints", "Checkpoint"),
            ("LoRAs", "LORA"),
            ("Textures", "Textures"),
        ], selected_values=["Checkpoint", "LORA"])
        main.model_type_combo._tree.topLevelItem(0).child(2).setCheckState(
            0, Qt.Unchecked
        )
        main.base_model_combo = CheckableTreeFilter("Base")
        main.base_model_combo.set_items("All Base Models", [
            ("SD 1.5", "SD 1.5"),
            ("SDXL", "SDXL 1.0"),
            ("Pony", "Pony"),
        ], selected_values=["SD 1.5", "SDXL 1.0"])
        main.base_model_combo._tree.topLevelItem(0).child(2).setCheckState(
            0, Qt.Unchecked
        )
        main.sort_combo = type(
            "Combo", (), {"currentText": lambda self: "Newest"}
        )()
        main.period_combo = type(
            "Combo", (), {"currentText": lambda self: "Week"}
        )()
        main.nsfw_checkbox = type(
            "CheckBox", (), {"isChecked": lambda self: False}
        )()
        main.status_bar = type(
            "StatusBar", (), {"showMessage": lambda self, message: None}
        )()

        manager = SearchManager(main)
        with patch("window_parts.search_manager.SearchWorker", FakeSearchWorker):
            manager.load_models()

        self.assertEqual(
            manager.search_worker.params["model_type"], ["Checkpoint", "LORA"]
        )
        self.assertEqual(
            manager.search_worker.params["base_model"], ["SD 1.5", "SDXL 1.0"]
        )
        self.assertNotIn("types", manager.search_worker.params)
        self.assertNotIn("baseModels", manager.search_worker.params)
