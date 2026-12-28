# layout_mixin.py
from PyQt5.QtWidgets import QMainWindow


class LayoutMixin:
    def compute_columns(self):
        try:
            scroll_area = (
                self.downloaded_scroll
                if getattr(self, 'current_left_view', 'search') == 'downloaded'
                and hasattr(self, 'downloaded_scroll')
                else self.scroll_area
            )
            viewport = scroll_area.viewport()
            available_width = (
                viewport.width()
                - self.model_grid_layout.contentsMargins().left()
                - self.model_grid_layout.contentsMargins().right()
            )
            spacing = self.model_grid_layout.horizontalSpacing()
            minimum_card_width = 200
            cols = max(1, (available_width + spacing) // (minimum_card_width + spacing))
            return int(cols)
        except Exception:
            return 1

    def relayout_model_cards(self):
        try:
            if getattr(self, 'current_left_view', 'search') == 'downloaded' and hasattr(self, 'downloaded_grid_layout'):
                layout = self.downloaded_grid_layout
                cards = [layout.itemAt(i).widget() for i in range(layout.count())]
                while layout.count():
                    layout.takeAt(0)
                columns = self.compute_columns()
                for index, card in enumerate(card for card in cards if card is not None):
                    layout.addWidget(card, index // columns, index % columns)
            else:
                self.search_manager.relayout_model_cards()
        except Exception as e:
            print(f"Error relaying model cards: {e}")

    def resizeEvent(self, event):
        try:
            if getattr(self, '_enforcing_splitter', False):
                QMainWindow.resizeEvent(self, event)
                return
            if hasattr(self, 'splitter') and hasattr(self, 'right_panel'):
                fixed_width = self.right_panel.maximumWidth()
                if fixed_width > 0:
                    total = self.splitter.size().width()
                    left_width = max(self.model_list_container.minimumWidth(), total - fixed_width)
                    self._enforcing_splitter = True
                    self.splitter.setSizes([left_width, fixed_width])
                    self._enforcing_splitter = False
        except Exception:
            self._enforcing_splitter = False
        QMainWindow.resizeEvent(self, event)
