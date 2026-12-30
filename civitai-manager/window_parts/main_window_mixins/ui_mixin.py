# ui_mixin.py
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QSplitter, QStackedWidget, QStatusBar, QToolButton
)
from PyQt5.QtCore import Qt, QTimer
from ui_components import ModelCard
from constants import PRIMARY_COLOR, BACKGROUND_COLOR, SECONDARY_TEXT
from window_parts.toolbar_builder import ToolbarBuilder
from window_parts.left_panel_builder import LeftPanelBuilder
from window_parts.welcome_panel_builder import WelcomePanelBuilder
from window_parts.details_panel import DetailsPanelBuilder
from window_parts.downloads_panel import DownloadsPanelBuilder
from window_parts.history_panel import HistoryPanelBuilder
from window_parts.downloaded_explorer_panel import DownloadedExplorerBuilder


class UiMixin:
    model_card_class = ModelCard
    toolbar_builder = ToolbarBuilder
    left_panel_builder = LeftPanelBuilder
    details_panel_builder = DetailsPanelBuilder
    welcome_panel_builder = WelcomePanelBuilder
    details_width = 660
    divider_color = PRIMARY_COLOR.name()

    def init_ui(self):
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        self.toolbar_builder(self).build()

        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_bar.setStyleSheet(
            f"""
            QStatusBar {{
                background-color: {BACKGROUND_COLOR.name()};
                color: {SECONDARY_TEXT.name()};
                border-top: 1px solid {self.divider_color};
            }}
            """
        )

        splitter = QSplitter(Qt.Horizontal)
        splitter.setStyleSheet(f"QSplitter::handle {{ background-color: {self.divider_color}; }}")
        self.splitter = splitter
        main_layout.addWidget(splitter)

        self.left_panel_builder(self).build(splitter)

        self.right_panel = QStackedWidget()
        self.right_panel.setStyleSheet(
            f"""
            QStackedWidget {{
                background-color: {BACKGROUND_COLOR.name()};
                border-left: 1px solid {self.divider_color};
            }}
            """
        )
        splitter.addWidget(self.right_panel)

        self.create_model_details_panel()
        self.create_download_manager_panel()
        self.create_history_panel()
        self.create_downloaded_explorer_panel()
        self.welcome_panel_builder(self).build()

        splitter.setSizes([400, 800])
        try:
            fixed_width = self.details_width
            self._right_panel_restore_width = fixed_width
            self._details_panel_hidden = False
            self.right_panel.setMinimumWidth(fixed_width)
            self.right_panel.setMaximumWidth(fixed_width)
            self.model_list_container.setMinimumWidth(320)
            splitter.setCollapsible(0, False)
            splitter.setCollapsible(1, True)
            splitter.setStretchFactor(0, 1)
            splitter.setStretchFactor(1, 0)
            try:
                splitter.splitterMoved.disconnect()
            except Exception:
                pass
        except Exception:
            pass

        self._splitter_relayout_timer = QTimer(self)
        self._splitter_relayout_timer.setSingleShot(True)
        self._splitter_relayout_timer.setInterval(50)
        self._splitter_relayout_timer.timeout.connect(
            self._relayout_after_splitter_move
        )
        splitter.splitterMoved.connect(self._on_splitter_moved)
        self.details_panel_reopen_button = QToolButton(central_widget)
        self.details_panel_reopen_button.setText("‹")
        self.details_panel_reopen_button.setToolTip("Show details panel")
        self.details_panel_reopen_button.setAccessibleName("Show details panel")
        self.details_panel_reopen_button.setFixedSize(40, 40)
        self.details_panel_reopen_button.setStyleSheet(
            f"""
            QToolButton {{
                background-color: {self.divider_color};
                color: white;
                border: 1px solid {BACKGROUND_COLOR.name()};
                border-radius: 20px;
                font-size: 20px;
                font-weight: bold;
            }}
            QToolButton:hover {{
                border-color: white;
            }}
            """
        )
        self.details_panel_reopen_button.clicked.connect(
            self._restore_details_panel
        )
        self.details_panel_reopen_button.hide()

        try:
            self.right_panel.setCurrentIndex(self.right_panel.count() - 1)
        except Exception:
            self.right_panel.setCurrentIndex(0)

    def create_model_details_panel(self):
        self.details_panel_builder(self).build()

    def create_download_manager_panel(self):
        DownloadsPanelBuilder(self).build()

    def create_history_panel(self):
        HistoryPanelBuilder(self).build()

    def create_downloaded_explorer_panel(self):
        DownloadedExplorerBuilder(self).build()
