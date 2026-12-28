import unittest

from window_parts.main_window_mixins.layout_mixin import LayoutMixin


class FakeSplitter:
    def __init__(self, sizes, width=1220):
        self._sizes = sizes
        self._width = width

    def sizes(self):
        return self._sizes

    def size(self):
        return type("Size", (), {"width": lambda self: 1220})()

    def setSizes(self, sizes):
        self._sizes = sizes


class FakeButton:
    def __init__(self):
        self.visible = False
        self.position = None

    def show(self):
        self.visible = True

    def hide(self):
        self.visible = False

    def width(self):
        return 40

    def height(self):
        return 40

    def move(self, x, y):
        self.position = (x, y)

    def raise_(self):
        pass


class FakeTimer:
    def __init__(self):
        self.started = False

    def start(self):
        self.started = True


class FakePanel:
    def minimumWidth(self):
        return 660

    def maximumWidth(self):
        return 660


class DetailPanelReopenTests(unittest.TestCase):
    def setUp(self):
        self.window = type("MainWindow", (), {})()
        self.window.splitter = FakeSplitter([1220, 0])
        self.window.right_panel = FakePanel()
        self.window.model_list_container = type(
            "ModelList", (), {"minimumWidth": lambda self: 320}
        )()
        self.window.details_panel_reopen_button = FakeButton()
        self.window._splitter_relayout_timer = FakeTimer()
        self.window._right_panel_restore_width = 660
        self.window._details_panel_hidden = False
        self.window._on_splitter_moved = lambda position, index: (
            LayoutMixin._on_splitter_moved(self.window, position, index)
        )
        self.window._position_details_panel_button = lambda: (
            LayoutMixin._position_details_panel_button(self.window)
        )
        self.window.centralWidget = lambda: type(
            "CentralWidget",
            (),
            {
                "width": lambda self: 1220,
                "height": lambda self: 800,
            },
        )()

    def test_collapsed_panel_shows_bubble_and_button_restores_panel(self):
        LayoutMixin._on_splitter_moved(self.window, 1220, 1)

        self.assertTrue(self.window._details_panel_hidden)
        self.assertTrue(self.window.details_panel_reopen_button.visible)
        self.assertTrue(self.window._splitter_relayout_timer.started)
        self.assertEqual(self.window.details_panel_reopen_button.position, (1172, 380))

        LayoutMixin._restore_details_panel(self.window)

        self.assertFalse(self.window._details_panel_hidden)
        self.assertFalse(self.window.details_panel_reopen_button.visible)
        self.assertEqual(self.window.splitter.sizes(), [560, 660])

    def test_column_change_from_splitter_waits_for_deferred_relayout(self):
        calls = []
        self.window.compute_columns = lambda: 7
        self.window._last_model_grid_columns = 4
        self.window.relayout_model_cards = lambda: calls.append("relayout")
        self.window._splitter_relayout_timer = FakeTimer()
        self.window._relayout_in_progress = False

        LayoutMixin._on_splitter_moved(self.window, 560, 1)

        self.assertEqual(calls, [])
        self.assertTrue(self.window._splitter_relayout_timer.started)

        LayoutMixin._relayout_after_splitter_move(self.window)

        self.assertEqual(calls, ["relayout"])


if __name__ == "__main__":
    unittest.main()
