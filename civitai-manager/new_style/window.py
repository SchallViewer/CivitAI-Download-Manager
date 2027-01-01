"""Opt-in window. Core managers, event handling and storage are shared with MainWindow."""
from main_window import MainWindow
from constants import BACKGROUND_COLOR, SECONDARY_TEXT
from .components import ModelCard
from .connection_view import ConnectionViewMixin
from .details_panel import DetailsPanelBuilder
from .explorer_style import light_icon
from .left_panel_builder import LeftPanelBuilder
from .toolbar_builder import ToolbarBuilder
from .welcome_panel_builder import WelcomePanelBuilder


class NewStyleWindow(ConnectionViewMixin, MainWindow):
    model_card_class = ModelCard
    toolbar_builder = ToolbarBuilder
    left_panel_builder = LeftPanelBuilder
    details_panel_builder = DetailsPanelBuilder
    welcome_panel_builder = WelcomePanelBuilder
    details_width = 565
    divider_color = "#38383b"

    def init_ui(self):
        super().init_ui()
        self.right_panel.currentChanged.connect(self._sync_navigation)
        self.status_bar.setStyleSheet(
            f"""
            QStatusBar QLabel {{ color: #ddd; font: 13px "Segoe UI"; }}
            QSlider::groove:horizontal {{ background: #555; height: 5px; }}
            QSlider::sub-page:horizontal {{ background: #7e57c2; }}
            QSlider::handle:horizontal {{ background: #fafafa; width: 14px; margin: -5px 0; border-radius: 7px; }}
            QStatusBar {{
                background-color: {BACKGROUND_COLOR.name()};
                color: {SECONDARY_TEXT.name()};
                border-top: 1px solid #38383b;
            }}
            """
        )

    def compute_columns(self):
        if self.list_button.isChecked():
            return 1
        return super().compute_columns(self.thumbnail_size.value())

    def _sync_navigation(self, index):
        if self.connection_active:
            self.connection_action.setChecked(True)
            return
        browser = self.downloaded_explorer_action if self.is_downloaded_mode() else self.search_action
        {1: self.downloads_action, 2: self.history_action}.get(index, browser).setChecked(True)

    def _update_explorer_header(self, downloaded_detail):
        if self.connection_active:
            self.connection_action.setChecked(True)
        elif self.is_downloaded_mode():
            self.downloaded_explorer_action.setChecked(True)
        else:
            self.search_action.setChecked(True)
            self.library_count.clear()
        self.downloaded_badge.setVisible(downloaded_detail)

    def _reset_detail_view(self, model_data):
        self.details_scroll.verticalScrollBar().setValue(0)
        for card in self.model_cards:
            card.sync_selection(model_data)

    @staticmethod
    def _display_date(value):
        return str(value)[:10]

    def _set_model_name_display(self, name):
        self.model_name.setText(name)
        self.downloaded_badge.setVisible(self._is_downloaded_detail())

    def _set_filename_button_icon(self, icon_name, tooltip):
        self.filename_edit_btn.setIcon(light_icon(icon_name))
        self.filename_edit_btn.setToolTip(tooltip)
