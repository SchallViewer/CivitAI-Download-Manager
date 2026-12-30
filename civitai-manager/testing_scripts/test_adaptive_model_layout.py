import unittest
from unittest.mock import Mock, patch

from window_parts.main_window_mixins.layout_mixin import LayoutMixin
from window_parts.search_manager import SearchManager
from window_parts.downloaded_manager import DownloadedManager


class FakeMargins:
    def __init__(self, left=5, right=5):
        self._left = left
        self._right = right

    def left(self):
        return self._left

    def right(self):
        return self._right


class FakeLayout:
    def __init__(self, spacing=15):
        self.spacing = spacing
        self.positions = []

    def count(self):
        return len(self.positions)

    def contentsMargins(self):
        return FakeMargins()

    def horizontalSpacing(self):
        return self.spacing

    def addWidget(self, card, row, column):
        self.positions.append((card, row, column))


class FakeCardSignal:
    def connect(self, callback):
        pass


class FakeCard:
    def __init__(self, model_data):
        self.model_data = model_data
        self.clicked = FakeCardSignal()


class AdaptiveModelLayoutTests(unittest.TestCase):
    def test_column_count_uses_viewport_width_and_real_inter_card_spacing(self):
        layout = FakeLayout()
        main = type("MainWindow", (), {
            "scroll_area": type(
                "ScrollArea",
                (),
                {"viewport": lambda self: type("Viewport", (), {"width": lambda self: 505})()},
            )(),
            "model_grid_layout": layout,
        })()

        self.assertEqual(LayoutMixin.compute_columns(main), 2)

        main.scroll_area.viewport = lambda: type(
            "Viewport", (), {"width": lambda self: 780}
        )()
        self.assertEqual(LayoutMixin.compute_columns(main), 3)

    def test_relayout_preserves_card_order_across_adaptive_rows(self):
        cards = [object() for _ in range(5)]
        layout = FakeLayout()
        main = type("MainWindow", (), {
            "model_cards": cards,
            "model_grid_layout": layout,
            "compute_columns": lambda self: 2,
        })()
        manager = SearchManager.__new__(SearchManager)
        manager.main_window = main

        manager.relayout_model_cards()

        self.assertEqual(
            [(row, column) for _, row, column in layout.positions],
            [(0, 0), (0, 1), (1, 0), (1, 1), (2, 0)],
        )
        self.assertEqual([card for card, _, _ in layout.positions], cards)

    def test_downloaded_progressive_rendering_uses_adaptive_columns(self):
        layout = FakeLayout()
        old_cards = [FakeCard({"id": index}) for index in range(5)]
        main = type("MainWindow", (), {
            "model_cards": old_cards,
            "model_grid_layout": layout,
            "compute_columns": lambda self: 2,
            "_last_model_grid_columns": 4,
            "db_manager": type(
                "Database", (), {"get_missing_status_map": lambda self: {}}
            )(),
            "show_downloaded_model_details": lambda self, model: None,
            "filtered_models_queue": [
                (str(index), {"id": index}) for index in range(3)
            ],
            "render_batch_size": 2,
            "rendered_count": 0,
            "lazy_downloaded_rendering": False,
            "progressive_render_timer": type(
                "Timer", (), {"stop": lambda self: None}
            )(),
            "status_bar": type("StatusBar", (), {"showMessage": lambda self, text: None})(),
        })()
        layout.positions = [
            (card, index // 4, index % 4)
            for index, card in enumerate(old_cards)
        ]

        def relayout_existing_cards():
            layout.positions = []
            columns = main.compute_columns()
            for index, card in enumerate(main.model_cards):
                layout.addWidget(card, index // columns, index % columns)
            main._last_model_grid_columns = columns

        main.relayout_model_cards = relayout_existing_cards
        main._ensure_model_grid_layout = lambda: (
            LayoutMixin._ensure_model_grid_layout(main)
        )
        manager = DownloadedManager.__new__(DownloadedManager)
        manager.main_window = main

        with patch("window_parts.downloaded_manager.ModelCard", FakeCard):
            manager.render_next_batch()

        self.assertEqual(
            [(row, column) for _, row, column in layout.positions],
            [(0, 0), (0, 1), (1, 0), (1, 1), (2, 0), (2, 1), (3, 0)],
        )

    def test_resize_relayout_does_not_trigger_lazy_loading(self):
        main = type("MainWindow", (), {
            "_relayout_in_progress": True,
            "scroll_area": Mock(),
            "current_left_view": "downloaded",
        })()

        search_manager = SearchManager.__new__(SearchManager)
        search_manager.main_window = main
        downloaded_manager = DownloadedManager.__new__(DownloadedManager)
        downloaded_manager.main_window = main

        search_manager.load_more_models_if_needed()
        downloaded_manager.load_more_downloaded_models_if_needed()

        main.scroll_area.verticalScrollBar.assert_not_called()


if __name__ == "__main__":
    unittest.main()
