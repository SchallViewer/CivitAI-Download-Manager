import os
import unittest
from unittest.mock import Mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import QApplication, QComboBox

from window_parts.main_window_mixins.search_mixin import SearchMixin


class PopularModelSearchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_popular_models_use_explorer_search_without_filter_signal_duplicates(self):
        main = SearchMixin()
        main.show_search_panel = Mock()
        main.search_manager = Mock()
        main.right_panel = Mock()
        main.status_bar = Mock()
        main.sort_combo = QComboBox()
        main.sort_combo.addItem("Relevance", None)
        main.sort_combo.addItem("Most Downloaded", "Most Downloaded")
        main.period_combo = QComboBox()
        main.period_combo.addItem("Any", None)
        main.period_combo.addItem("Week", "Week")
        sort_changed = Mock()
        period_changed = Mock()
        main.sort_combo.currentIndexChanged.connect(sort_changed)
        main.period_combo.currentIndexChanged.connect(period_changed)

        main.load_popular_models()

        main.show_search_panel.assert_called_once_with()
        self.assertEqual(main.sort_combo.currentData(), "Most Downloaded")
        self.assertEqual(main.period_combo.currentData(), "Week")
        sort_changed.assert_not_called()
        period_changed.assert_not_called()
        main.search_manager.search_models.assert_called_once_with()
        main.right_panel.setCurrentIndex.assert_called_once_with(0)
