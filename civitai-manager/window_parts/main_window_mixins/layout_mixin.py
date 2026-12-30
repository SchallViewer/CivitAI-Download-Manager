# layout_mixin.py
from PyQt5.QtWidgets import QMainWindow


class LayoutMixin:
    def compute_columns(self, card_width=240):
        try:
            viewport = self.scroll_area.viewport()
            available_width = (
                viewport.width()
                - self.model_grid_layout.contentsMargins().left()
                - self.model_grid_layout.contentsMargins().right()
            )
            spacing = self.model_grid_layout.horizontalSpacing()
            card_total = card_width + spacing
            if card_total <= 0:
                return 1
            cols = max(1, (available_width + spacing) // card_total)
            return int(cols)
        except Exception:
            return 1

    def relayout_model_cards(self):
        was_relaying = getattr(self, '_relayout_in_progress', False)
        self._relayout_in_progress = True
        try:
            self.search_manager.relayout_model_cards()
            self._last_model_grid_columns = self.compute_columns()
        except Exception as e:
            print(f"Error relaying model cards: {e}")
        finally:
            self._relayout_in_progress = was_relaying

    def _ensure_model_grid_layout(self):
        columns = self.compute_columns()
        last_columns = getattr(self, '_last_model_grid_columns', None)
        if last_columns is None:
            self._last_model_grid_columns = columns
        elif columns != last_columns:
            self.relayout_model_cards()
        return columns

    def _on_splitter_moved(self, position, index):
        sizes = self.splitter.sizes()
        if len(sizes) < 2 or sizes[1] == 0:
            self._details_panel_hidden = True
            self.details_panel_reopen_button.show()
            self._position_details_panel_button()
        else:
            self._details_panel_hidden = False
            self._right_panel_restore_width = sizes[1]
            self.details_panel_reopen_button.hide()

        self._splitter_relayout_timer.start()

    def _relayout_after_splitter_move(self):
        columns = self.compute_columns()
        if columns != getattr(self, '_last_model_grid_columns', None):
            self.relayout_model_cards()

    def _position_details_panel_button(self):
        if not hasattr(self, 'details_panel_reopen_button'):
            return

        central_widget = self.centralWidget()
        button = self.details_panel_reopen_button
        button.move(
            max(0, central_widget.width() - button.width() - 8),
            max(0, (central_widget.height() - button.height()) // 2),
        )
        button.raise_()

    def _restore_details_panel(self):
        total_width = self.splitter.size().width()
        left_minimum = self.model_list_container.minimumWidth()
        panel_width = min(
            self._right_panel_restore_width,
            self.right_panel.maximumWidth(),
            total_width - left_minimum,
        )
        if panel_width <= 0:
            return

        self._details_panel_hidden = False
        self.splitter.setSizes([total_width - panel_width, panel_width])
        self.details_panel_reopen_button.hide()
        self._on_splitter_moved(0, 1)

    def resizeEvent(self, event):
        if getattr(self, '_relayout_in_progress', False):
            QMainWindow.resizeEvent(self, event)
            return

        self._relayout_in_progress = True
        try:
            if (
                not getattr(self, '_details_panel_hidden', False)
                and hasattr(self, 'splitter')
                and hasattr(self, 'right_panel')
            ):
                fixed_width = self.right_panel.maximumWidth()
                if fixed_width > 0:
                    total = self.splitter.size().width()
                    left_width = max(self.model_list_container.minimumWidth(), total - fixed_width)
                    self._enforcing_splitter = True
                    self.splitter.setSizes([left_width, fixed_width])
                    self._enforcing_splitter = False
        except Exception:
            self._enforcing_splitter = False
        try:
            QMainWindow.resizeEvent(self, event)
            self._position_details_panel_button()
            columns = self.compute_columns()
            if columns != getattr(self, '_last_model_grid_columns', None):
                self.relayout_model_cards()
        finally:
            self._relayout_in_progress = False
