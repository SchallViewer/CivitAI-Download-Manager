import unittest
from unittest.mock import Mock, patch

from window_parts.downloaded_manager import DownloadedManager
from window_parts.model_filter_utils import ModelFilterUtils


class FakeTimer:
    def __init__(self):
        self.active = False

    def start(self, interval):
        self.active = True

    def stop(self):
        self.active = False

    def isActive(self):
        return self.active


class FakeScrollBar:
    def __init__(self):
        self._maximum = 1000
        self._value = 0

    def maximum(self):
        return self._maximum

    def value(self):
        return self._value

    def setValue(self, value):
        self._value = value


class FakeCardSignal:
    def connect(self, callback):
        pass


class FakeCard:
    def __init__(self, model_data):
        self.model_data = model_data
        self.clicked = FakeCardSignal()

    def styleSheet(self):
        return ""


class FakeFilters:
    def __init__(self):
        self.utils = ModelFilterUtils()

    def sort_downloaded_models(self, models, selected_sort):
        return models

    def get_model_type(self, model_data):
        return self.utils.get_model_type(model_data)

    def matches_model_type(self, model_type, filter_type):
        return self.utils.matches_model_type(model_type, filter_type)

    def has_tag(self, model_data, target_tag):
        return self.utils.has_tag(model_data, target_tag)

    def get_base_model(self, model_data):
        return self.utils.get_base_model(model_data)

    def matches_base_model(self, model_base, filter_base):
        return self.utils.matches_base_model(model_base, filter_base)


class FakeFilterSelection:
    def __init__(self, values=None, all_selected=True):
        self.values = values or []
        self.all_selected = all_selected

    def selected_values(self):
        return self.values

    def selected_labels(self):
        return self.values

    def is_all_selected(self):
        return self.all_selected


class FakeCombo:
    def currentData(self):
        return "newest"


class DownloadedManagerLazyRenderingTests(unittest.TestCase):
    def test_thumbnail_decode_allows_gui_events_before_delivery(self):
        import tempfile
        from pathlib import Path
        from threading import Event, get_ident

        from PyQt5.QtCore import QEventLoop, Qt, QTimer
        from PyQt5.QtGui import QImage, QImageReader
        from PyQt5.QtWidgets import QApplication, QLabel
        from window_parts.downloaded_manager import ThumbnailLoader

        app = QApplication.instance() or QApplication([])
        loader = ThumbnailLoader()
        card = QLabel()
        card.set_image = card.setPixmap
        gui_thread = get_ident()
        threads = []
        entered = Event()
        release = Event()
        loop = QEventLoop()
        loader.finished.connect(loop.quit, Qt.QueuedConnection)

        def slow_reader(path):
            threads.append(get_ident())
            entered.set()
            release.wait(2)
            return QImageReader(path)

        heartbeat = QTimer()
        heartbeat.timeout.connect(lambda: release.set() if entered.is_set() else None)
        with tempfile.TemporaryDirectory() as directory:
            path = str(Path(directory) / "large.png")
            image = QImage(1200, 600, QImage.Format_RGB32)
            image.fill(Qt.red)
            self.assertTrue(image.save(path))
            timeout = QTimer()
            timeout.setSingleShot(True)
            timeout.timeout.connect(loop.quit)
            with patch("window_parts.downloaded_manager.QImageReader", slow_reader):
                heartbeat.start(5)
                timeout.start(4000)
                loader.request(card, path)
                loop.exec_()
            heartbeat.stop()
            timeout.stop()
        self.assertTrue(release.is_set())
        self.assertNotEqual(threads, [gui_thread])
        self.assertEqual(card.pixmap().size().width(), 300)
        self.assertEqual(card.pixmap().size().height(), 150)

    def test_oldest_sort_orders_by_creation_date_and_keeps_missing_dates_last(self):
        models = [
            ("newer", {"createdAt": "2024-02-01"}),
            ("missing", {}),
            ("older", {"created_at": "2024-01-01"}),
        ]

        sorted_models = ModelFilterUtils.sort_downloaded_models(models, "oldest")

        self.assertEqual([key for key, _ in sorted_models], ["older", "newer", "missing"])

    def setUp(self):
        self.scrollbar = FakeScrollBar()
        self.main = type("MainWindow", (), {})()
        self.main.current_left_view = "downloaded"
        self.main.search_input = type("SearchInput", (), {"text": lambda self: ""})()
        self.main.model_type_combo = FakeFilterSelection()
        self.main.base_model_combo = FakeFilterSelection()
        self.main.tag_filter = FakeFilterSelection()
        self.main.sort_combo = FakeCombo()
        self.main.status_bar = type("StatusBar", (), {"showMessage": lambda self, text: None})()
        self.main.progressive_render_timer = FakeTimer()
        self.main.scroll_area = type(
            "ScrollArea", (), {"verticalScrollBar": lambda self: self.scrollbar}
        )()
        self.main.scroll_area.scrollbar = self.scrollbar
        self.main.model_grid_layout = type(
            "GridLayout",
            (),
            {
                "count": lambda self: 0,
                "addWidget": lambda self, *args: None,
            },
        )()
        self.main.model_cards = []
        self.main.compute_columns = lambda: 4
        self.main._ensure_model_grid_layout = lambda: 4
        self.main.db_manager = type(
            "Database", (), {"get_missing_status_map": lambda self: {}}
        )()
        self.main.show_downloaded_model_details = lambda *args: None
        self.main.relayout_model_cards = lambda: None
        self.main._left_agg_downloaded = {
            f"model_{index}": {"id": index, "name": f"Model {index}"}
            for index in range(101)
        }

        self.manager = DownloadedManager.__new__(DownloadedManager)
        self.manager.main_window = self.main
        self.manager.filter_utils = FakeFilters()

    def render_until_paused(self):
        while self.main.progressive_render_timer.isActive():
            self.manager.render_next_batch()

    def test_large_library_renders_28_then_continues_near_scroll_bottom(self):
        self.manager.filter_downloaded_models()
        self.assertTrue(self.main.lazy_downloaded_rendering)
        self.assertEqual(self.main.lazy_render_target, 28)

        with patch("window_parts.downloaded_manager.ModelCard", FakeCard):
            self.render_until_paused()
            self.assertEqual(len(self.main.model_cards), 28)
            self.assertEqual(len(self.main.filtered_models_queue), 73)

            self.scrollbar._value = self.scrollbar._maximum
            self.manager.load_more_downloaded_models_if_needed()
            self.assertEqual(self.main.lazy_render_target, 56)
            self.scrollbar._value = 0
            self.render_until_paused()

        self.assertEqual(len(self.main.model_cards), 56)
        self.assertEqual(len(self.main.filtered_models_queue), 45)

    def test_scroll_windows_reuse_then_evict_cards_and_recover_the_first_page(self):
        from PyQt5.QtCore import QMargins

        self.main.model_grid_layout = Mock()
        self.main.model_grid_layout.count.return_value = 0
        self.main.model_grid_layout.contentsMargins.return_value = QMargins(5, 5, 5, 5)
        self.main.model_grid_layout.verticalSpacing.return_value = 15
        self.main.scroll_area.viewport = lambda: Mock(height=lambda: 600)

        def make_card(data):
            return Mock(model_data=data, height=lambda: 300)

        self.manager.filter_downloaded_models()
        with patch("window_parts.downloaded_manager.ModelCard", side_effect=make_card):
            self.render_until_paused()
            self.scrollbar.setValue(self.scrollbar.maximum())
            self.manager.load_more_downloaded_models_if_needed()
            self.scrollbar.setValue(0)
            self.render_until_paused()
            first = self.main.model_cards[0]
            for start in (28, 56):
                self.scrollbar.setValue(((start + 28) // 4) * 315 - 600)
                self.manager.load_more_downloaded_models_if_needed()
                self.render_until_paused()
                self.assertEqual(self.manager._window_start, start)
                self.assertLessEqual(len(self.main.model_cards), 56)
                self.assertEqual(len(self.manager._card_cache), 28)
            first.deleteLater.assert_called_once()
            cached = self.manager._card_cache[28]
            self.scrollbar.setValue(56 // 4 * 315)
            self.manager.load_more_downloaded_models_if_needed()
            self.render_until_paused()
            self.assertIs(self.main.model_cards[0], cached)
            self.scrollbar.setValue(0)
            self.manager.load_more_downloaded_models_if_needed()
            self.render_until_paused()
            self.assertEqual(self.main.model_cards[0].model_data, first.model_data)
            self.assertIsNot(self.main.model_cards[0], first)

    def test_libraries_of_100_models_keep_existing_full_rendering(self):
        self.main._left_agg_downloaded.pop("model_100")
        self.manager.filter_downloaded_models()
        self.assertFalse(self.main.lazy_downloaded_rendering)

        with patch("window_parts.downloaded_manager.ModelCard", FakeCard):
            self.render_until_paused()

        self.assertEqual(len(self.main.model_cards), 100)
        self.assertFalse(hasattr(self.main, "filtered_models_queue"))

    def test_multiple_model_types_and_base_models_match_as_alternatives(self):
        self.main._left_agg_downloaded = {
            "checkpoint": {
                "id": 1, "name": "Checkpoint", "type": "Checkpoint",
                "baseModel": "SD 1.5",
            },
            "lora": {
                "id": 2, "name": "LoRA", "type": "LORA",
                "baseModel": "SDXL",
            },
            "hypernetwork": {
                "id": 3, "name": "Hypernetwork", "type": "Hypernetwork",
                "baseModel": "NoobAI",
            },
        }
        self.main.model_type_combo = FakeFilterSelection(
            ["Checkpoint", "LORA"], all_selected=False
        )
        self.main.base_model_combo = FakeFilterSelection(
            ["SD 1.5", "SDXL 1.0"], all_selected=False
        )

        with patch("window_parts.downloaded_manager.ModelCard", FakeCard):
            self.manager.filter_downloaded_models()

        self.assertEqual(
            {card.model_data["id"] for card in self.main.model_cards},
            {1, 2},
        )

    def test_multiple_tags_match_as_alternatives(self):
        self.main._left_agg_downloaded = {
            "character": {"id": 1, "name": "Character", "main_tag": "character"},
            "style": {"id": 2, "name": "Style", "main_tag": "style"},
            "concept": {"id": 3, "name": "Concept", "main_tag": "concept"},
        }
        self.main.tag_filter = FakeFilterSelection(
            ["character", "style"], all_selected=False
        )

        with patch("window_parts.downloaded_manager.ModelCard", FakeCard):
            self.manager.filter_downloaded_models()

        self.assertEqual(
            {card.model_data["id"] for card in self.main.model_cards},
            {1, 2},
        )

    def test_no_checked_model_types_match_no_models(self):
        self.main.model_type_combo = FakeFilterSelection(
            [], all_selected=False
        )

        self.manager.filter_downloaded_models()

        self.assertEqual(self.main.model_cards, [])
        self.assertEqual(self.main.filtered_models_queue, [])

    def test_opening_downloaded_list_does_not_load_full_right_panel(self):
        main = type("MainWindow", (), {})()
        main.current_left_view = "search"
        main.current_model = None
        main.current_version = None
        main.model_cards = []
        main.status_bar = Mock()
        main.right_panel = Mock()
        main.downloaded_explorer_panel = object()
        main.enter_downloaded_mode = Mock(
            side_effect=lambda: setattr(main, "current_left_view", "downloaded")
        )

        manager = DownloadedManager.__new__(DownloadedManager)
        manager.main_window = main
        manager.load_downloaded_models_left = Mock()
        manager.setup_downloaded_filters = Mock()
        manager.filter_downloaded_models = Mock()
        manager.restore_downloaded_selection = Mock()
        manager.load_downloaded_models = Mock()

        manager.show_downloaded_explorer()

        manager.load_downloaded_models_left.assert_called_once_with(
            apply_filters=True, configure_filters=True
        )
        manager.filter_downloaded_models.assert_not_called()
        manager.setup_downloaded_filters.assert_not_called()
        manager.load_downloaded_models.assert_not_called()
        main.right_panel.setCurrentWidget.assert_not_called()

    def test_available_tags_reuses_loaded_models_without_querying_database(self):
        manager = DownloadedManager.__new__(DownloadedManager)
        manager.main_window = type(
            "MainWindow",
            (),
            {
                "db_manager": type(
                    "Database",
                    (),
                    {"get_downloaded_models": Mock(side_effect=AssertionError)},
                )(),
            },
        )()

        tags = manager.get_available_tags([
            {"main_tag": "character"},
            {"main_tag": "style"},
            {"main_tag": "character"},
        ])

        self.assertEqual(tags, ["character", "style"])


if __name__ == "__main__":
    unittest.main()
