# history_panel.py
from PyQt5.QtWidgets import QWidget, QVBoxLayout, QLabel, QTreeWidget, QPushButton, QHBoxLayout
from PyQt5.QtGui import QFont
from PyQt5.QtCore import Qt
from constants import PRIMARY_COLOR, SECONDARY_TEXT, BACKGROUND_COLOR
from theme import set_variant

class HistoryPanelBuilder:
    def __init__(self, host):
        self.host = host

    def build(self):
        host = self.host
        host.history_panel = QWidget()
        history_layout = QVBoxLayout(host.history_panel)
        history_layout.setContentsMargins(20, 20, 20, 20)
        history_layout.setSpacing(20)

        title = QLabel("Download History")
        title.setFont(QFont("Segoe UI", 20, QFont.Bold))
        title.setStyleSheet(f"color: {PRIMARY_COLOR.name()};")
        history_layout.addWidget(title)

        # Back to last details button
        top_btns = QHBoxLayout()
        self.host.back_to_details_from_history_btn = QPushButton("Back to Details")
        self.host.back_to_details_from_history_btn.setToolTip("Return to the last model details you viewed")
        set_variant(self.host.back_to_details_from_history_btn, "secondary")
        self.host.back_to_details_from_history_btn.clicked.connect(self.host.back_to_last_details)
        self.host.back_to_details_from_history_btn.setEnabled(False)
        top_btns.addWidget(self.host.back_to_details_from_history_btn)
        top_btns.addStretch(1)
        history_layout.addLayout(top_btns)

        host.history_tree = QTreeWidget()
        # Add Model ID column between Model and Version
        host.history_tree.setHeaderLabels(["Model", "Model ID", "Version", "Date Downloaded", "Size", "Status"])
        host.history_tree.setStyleSheet(f"""
            QTreeWidget {{
                background-color: {BACKGROUND_COLOR.name()};
                color: {SECONDARY_TEXT.name()};
                border: 1px solid {PRIMARY_COLOR.name()};
                border-radius: 6px;
            }}
            QHeaderView::section {{
                background-color: {PRIMARY_COLOR.name()};
                color: white;
                padding: 4px;
                border: none;
            }}
        """)
        host.history_tree.setColumnWidth(0, 220)
        host.history_tree.setColumnWidth(1, 100)
        host.history_tree.setColumnWidth(2, 100)
        host.history_tree.setColumnWidth(3, 150)
        host.history_tree.setColumnWidth(4, 80)
        host.history_tree.setColumnWidth(5, 100)
        host.history_tree.setUniformRowHeights(True)
        host.history_tree.setTextElideMode(Qt.ElideRight)
        host.history_tree.header().setStretchLastSection(False)
        host.history_tree.header().setSectionResizeMode(0, 2)
        host.history_tree.header().setSectionResizeMode(1, 2)
        host.history_tree.header().setSectionResizeMode(2, 2)
        host.history_tree.header().setSectionResizeMode(3, 2)
        host.history_tree.header().setSectionResizeMode(4, 2)
        host.history_tree.header().setSectionResizeMode(5, 2)
        history_layout.addWidget(host.history_tree)

        host.hide_failed_checkbox = QPushButton("Hide failed/deleted downloads")
        host.hide_failed_checkbox.setCheckable(True)
        host.hide_failed_checkbox.setChecked(True)
        host.hide_failed_checkbox.setStyleSheet(f"""
            QPushButton {{
                background-color: {BACKGROUND_COLOR.name()};
                color: {SECONDARY_TEXT.name()};
                border: 1px solid {PRIMARY_COLOR.name()};
                padding: 6px;
                border-radius: 4px;
            }}
            QPushButton:checked {{
                background-color: {PRIMARY_COLOR.name()};
                color: white;
            }}
        """)
        host.hide_failed_checkbox.toggled.connect(host.load_download_history)
        history_layout.addWidget(host.hide_failed_checkbox)

        btn_layout = QHBoxLayout()
        host.export_btn = QPushButton("Export History")
        set_variant(host.export_btn, "secondary")
        host.export_btn.clicked.connect(host.export_history)
        btn_layout.addWidget(host.export_btn)

        host.import_btn = QPushButton("Import History")
        set_variant(host.import_btn, "secondary")
        host.import_btn.clicked.connect(host.import_history)
        btn_layout.addWidget(host.import_btn)

        # Refresh button to re-scan file existence / status
        host.refresh_history_btn = QPushButton("Refresh")
        set_variant(host.refresh_history_btn, "secondary")
        host.refresh_history_btn.clicked.connect(host.refresh_download_history_status)
        btn_layout.addWidget(host.refresh_history_btn)

        history_layout.addLayout(btn_layout)
        host.right_panel.addWidget(host.history_panel)
