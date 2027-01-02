"""Progress and results dialogs for model recovery."""
import os
import webbrowser

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QProgressBar,
    QTableWidget, QTableWidgetItem, QComboBox, QMessageBox, QHeaderView,
    QFrame, QCheckBox, QScrollArea, QWidget, QTextEdit,
)
from PyQt5.QtGui import QFont, QColor

from constants import PRIMARY_COLOR, TEXT_COLOR, BACKGROUND_COLOR
from .worker import RecoveryWorker

class RecoveryProgressDialog(QDialog):
    """Progress dialog for model recovery"""
    
    def __init__(self, download_folders, db_manager, api_key=None, settings_manager=None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Model Recovery")
        self.setModal(True)
        self.setMinimumSize(520, 320)
        self.worker = None
        self.final_results = None  # Store the final results from worker
        self.db_manager = db_manager
        self.api_key = api_key
        self.settings_manager = settings_manager
        self.folder_checkboxes = []
        
        self.setStyleSheet(f"""
            QDialog {{
                background-color: {BACKGROUND_COLOR.name()};
                color: {TEXT_COLOR.name()};
            }}
        """)
        
        layout = QVBoxLayout(self)
        layout.setSpacing(15)

        self.folder_selection_label = QLabel("Select the folders to scan:")
        layout.addWidget(self.folder_selection_label)

        self.folder_scroll = QScrollArea()
        self.folder_scroll.setWidgetResizable(True)
        folder_list = QWidget()
        folder_list_layout = QVBoxLayout(folder_list)
        folder_list_layout.setContentsMargins(4, 4, 4, 4)
        for folder in download_folders:
            checkbox = QCheckBox(folder["label"])
            checkbox.setToolTip(folder["path"])
            checkbox.setChecked(True)
            self.folder_checkboxes.append((folder["path"], checkbox))
            folder_list_layout.addWidget(checkbox)
        folder_list_layout.addStretch()
        self.folder_scroll.setWidget(folder_list)
        layout.addWidget(self.folder_scroll, 1)
        
        # Status label
        self.status_label = QLabel("Initializing recovery...")
        self.status_label.setFont(QFont("Segoe UI", 10))
        self.status_label.hide()
        layout.addWidget(self.status_label)
        
        # Progress bar
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.hide()
        layout.addWidget(self.progress_bar)
        
        # Progress info
        self.progress_info = QLabel("0 / 0 files processed")
        self.progress_info.hide()
        layout.addWidget(self.progress_info)
        
        button_layout = QHBoxLayout()
        self.start_button = QPushButton("Start Recovery")
        self.start_button.clicked.connect(self.start_recovery)
        button_layout.addWidget(self.start_button)

        self.cancel_button = QPushButton("Cancel")
        self.cancel_button.setStyleSheet(f"""
            QPushButton {{
                background-color: #8b0000;
                color: white;
                padding: 8px;
                border-radius: 4px;
                font-weight: bold;
            }}
            QPushButton:hover {{
                background-color: #a00000;
            }}
        """)
        self.cancel_button.clicked.connect(self.cancel_recovery)
        button_layout.addWidget(self.cancel_button)
        layout.addLayout(button_layout)
        
    def get_selected_download_folders(self):
        """Return the checked download folders."""
        return [
            path for path, checkbox in self.folder_checkboxes
            if checkbox.isChecked()
        ]

    def start_recovery(self):
        """Start the recovery process for checked folders."""
        download_folders = self.get_selected_download_folders()
        if not download_folders:
            QMessageBox.warning(self, "No Folders Selected", "Select at least one folder to scan.")
            return

        self.folder_selection_label.hide()
        self.folder_scroll.hide()
        self.start_button.hide()
        self.status_label.show()
        self.progress_bar.show()
        self.progress_info.show()
        self.cancel_button.setText("Cancel Recovery")

        self.worker = RecoveryWorker(
            download_folders, self.db_manager, self.api_key, self.settings_manager
        )
        self.worker.status_update.connect(self.update_status)
        self.worker.progress_update.connect(self.update_progress)
        self.worker.recovery_finished.connect(self.recovery_finished)
        self.worker.start()
        
    def update_status(self, status):
        """Update status label"""
        self.status_label.setText(status)
        
    def update_progress(self, current, total):
        """Update progress bar"""
        if total > 0:
            percentage = int((current / total) * 100)
            self.progress_bar.setValue(percentage)
            self.progress_info.setText(f"{current} / {total} files processed")
        
    def cancel_recovery(self):
        """Cancel the recovery process"""
        if self.worker:
            self.worker.cancel_recovery()
        self.reject()
        
    def recovery_finished(self, results):
        """Handle recovery completion"""
        self.final_results = results  # Store the results from worker
        self.accept()


class RecoveryResultsDialog(QDialog):
    """Dialog to show recovery results"""
    
    def __init__(self, results, parent=None):
        super().__init__(parent)
        self.results = results
        self.setWindowTitle("Model Recovery Results")
        self.setModal(True)
        self.resize(700, 500)
        
        self.setStyleSheet(f"""
            QDialog {{
                background-color: {BACKGROUND_COLOR.name()};
                color: {TEXT_COLOR.name()};
            }}
        """)
        
        self.init_ui()
        
    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(20)
        
        # Header with icon and title
        header_layout = QHBoxLayout()
        
        # Icon
        icon_label = QLabel("🎯")
        icon_label.setFont(QFont("Segoe UI", 24))
        icon_label.setAlignment(Qt.AlignCenter)
        icon_label.setFixedSize(60, 60)
        icon_label.setStyleSheet(f"""
            QLabel {{
                background-color: {PRIMARY_COLOR.name()};
                border-radius: 30px;
                color: white;
            }}
        """)
        header_layout.addWidget(icon_label)
        
        # Title and subtitle
        title_layout = QVBoxLayout()
        title_label = QLabel("Model Recovery Complete!")
        title_label.setFont(QFont("Segoe UI", 18, QFont.Bold))
        title_label.setStyleSheet(f"color: {PRIMARY_COLOR.name()};")
        
        subtitle_label = QLabel("Recovery process has finished successfully")
        subtitle_label.setFont(QFont("Segoe UI", 11))
        subtitle_label.setStyleSheet("color: #888888;")
        
        title_layout.addWidget(title_label)
        title_layout.addWidget(subtitle_label)
        title_layout.addStretch()
        
        header_layout.addLayout(title_layout)
        header_layout.addStretch()
        layout.addLayout(header_layout)
        
        # Statistics Cards Grid
        stats_frame = QFrame()
        stats_frame.setFrameStyle(QFrame.Box)
        stats_frame.setStyleSheet(f"""
            QFrame {{
                background-color: #2a2a2a;
                border: 1px solid #444;
                border-radius: 8px;
                padding: 16px;
            }}
        """)
        
        stats_layout = QVBoxLayout(stats_frame)
        stats_title = QLabel("📊 Recovery Statistics")
        stats_title.setFont(QFont("Segoe UI", 14, QFont.Bold))
        stats_title.setStyleSheet(f"color: {PRIMARY_COLOR.name()}; margin-bottom: 10px;")
        stats_layout.addWidget(stats_title)
        
        # Statistics grid
        stats_grid_layout = QHBoxLayout()
        
        # Create stat cards
        stat_cards = [
            ("✅", "Successfully Recovered", self.results.get('successful', 0), "#4caf50"),
            ("❌", "Failed Recovery", self.results.get('failed', 0), "#f44336"),
            ("⚠️", "Already Registered", self.results.get('skipped', 0), "#ff9800"),
            ("📁", "Duplicates Found", self.results.get('duplicates', 0), "#9c27b0")
        ]
        
        for icon, label, count, color in stat_cards:
            card = self.create_stat_card(icon, label, count, color)
            stats_grid_layout.addWidget(card)
        
        stats_layout.addLayout(stats_grid_layout)
        layout.addWidget(stats_frame)
        
        # Key Actions Section
        actions_frame = QFrame()
        actions_frame.setFrameStyle(QFrame.Box)
        actions_frame.setStyleSheet(f"""
            QFrame {{
                background-color: #2a2a2a;
                border: 1px solid #444;
                border-radius: 8px;
                padding: 16px;
            }}
        """)
        
        actions_layout = QVBoxLayout(actions_frame)
        actions_title = QLabel("🚀 Next Steps")
        actions_title.setFont(QFont("Segoe UI", 14, QFont.Bold))
        actions_title.setStyleSheet(f"color: {PRIMARY_COLOR.name()}; margin-bottom: 10px;")
        actions_layout.addWidget(actions_title)
        
        # Action buttons grid
        actions_grid = QVBoxLayout()
        
        # HTML Visualizer action (most prominent)
        if self.results.get('html_file'):
            html_action = self.create_action_item(
                "📊", 
                "Interactive Results Visualizer", 
                "View detailed recovery results in an interactive table with filtering and export options",
                "Open HTML Visualizer",
                self.open_html_visualizer,
                "#4caf50"
            )
            actions_grid.addWidget(html_action)
        
        # Downloaded Explorer action
        if self.results.get('successful', 0) > 0:
            explorer_action = self.create_action_item(
                "📚",
                "View in Downloaded Explorer",
                "Browse your recovered models with full metadata and preview images",
                "Open Downloaded Explorer",
                self.open_downloaded_explorer,
                "#2196f3"
            )
            actions_grid.addWidget(explorer_action)
        
        actions_layout.addLayout(actions_grid)
        layout.addWidget(actions_frame)
        
        # Footer with buttons
        footer_layout = QHBoxLayout()
        
        footer_layout.addStretch()
        
        # Close button
        close_button = QPushButton("✖️ Close")
        close_button.setStyleSheet(f"""
            QPushButton {{
                background-color: {PRIMARY_COLOR.name()};
                color: white;
                padding: 12px 24px;
                border-radius: 6px;
                font-weight: bold;
                font-size: 13px;
            }}
            QPushButton:hover {{
                background-color: #9575cd;
            }}
        """)
        close_button.clicked.connect(self.accept)
        footer_layout.addWidget(close_button)
        
        layout.addLayout(footer_layout)
    
    def create_stat_card(self, icon, label, count, color):
        """Create a statistics card widget"""
        card = QFrame()
        card.setFrameStyle(QFrame.Box)
        card.setStyleSheet(f"""
            QFrame {{
                background-color: #333333;
                border: 1px solid {color};
                border-radius: 6px;
                padding: 12px;
            }}
        """)
        
        layout = QVBoxLayout(card)
        layout.setAlignment(Qt.AlignCenter)
        
        # Icon
        icon_label = QLabel(icon)
        icon_label.setFont(QFont("Segoe UI", 20))
        icon_label.setAlignment(Qt.AlignCenter)
        icon_label.setStyleSheet(f"color: {color};")
        layout.addWidget(icon_label)
        
        # Count
        count_label = QLabel(str(count))
        count_label.setFont(QFont("Segoe UI", 18, QFont.Bold))
        count_label.setAlignment(Qt.AlignCenter)
        count_label.setStyleSheet("color: white;")
        layout.addWidget(count_label)
        
        # Label
        text_label = QLabel(label)
        text_label.setFont(QFont("Segoe UI", 9))
        text_label.setAlignment(Qt.AlignCenter)
        text_label.setWordWrap(True)
        text_label.setStyleSheet("color: #cccccc;")
        layout.addWidget(text_label)
        
        return card
    
    def create_action_item(self, icon, title, description, button_text, callback, color):
        """Create an action item widget"""
        item = QFrame()
        item.setFrameStyle(QFrame.Box)
        item.setStyleSheet("""
            QFrame {
                background-color: #333333;
                border: 1px solid #555555;
                border-radius: 6px;
                padding: 16px;
            }
            QFrame:hover {
                border-color: #777777;
                background-color: #363636;
            }
        """)
        
        layout = QHBoxLayout(item)
        
        # Icon
        icon_label = QLabel(icon)
        icon_label.setFont(QFont("Segoe UI", 24))
        icon_label.setAlignment(Qt.AlignCenter)
        icon_label.setFixedSize(48, 48)
        icon_label.setStyleSheet(f"""
            QLabel {{
                color: {color};
                background-color: rgba(128, 128, 128, 0.1);
                border-radius: 24px;
            }}
        """)
        layout.addWidget(icon_label)
        
        # Content
        content_layout = QVBoxLayout()
        
        title_label = QLabel(title)
        title_label.setFont(QFont("Segoe UI", 12, QFont.Bold))
        title_label.setStyleSheet("color: white;")
        content_layout.addWidget(title_label)
        
        desc_label = QLabel(description)
        desc_label.setFont(QFont("Segoe UI", 10))
        desc_label.setStyleSheet("color: #aaaaaa;")
        desc_label.setWordWrap(True)
        content_layout.addWidget(desc_label)
        
        layout.addLayout(content_layout)
        
        # Button
        action_button = QPushButton(button_text)
        action_button.setStyleSheet(f"""
            QPushButton {{
                background-color: {color};
                color: white;
                padding: 8px 16px;
                border-radius: 4px;
                font-weight: bold;
                font-size: 11px;
                min-width: 120px;
            }}
            QPushButton:hover {{
                background-color: #66bb6a;
            }}
        """)
        action_button.clicked.connect(callback)
        layout.addWidget(action_button)
        
        return item
    
    def open_downloaded_explorer(self):
        """Open the Downloaded Explorer to view recovered models"""
        try:
            # Get reference to main window
            main_window = self.parent()
            if main_window and hasattr(main_window, 'show_downloaded_explorer'):
                self.accept()  # Close the dialog first
                main_window.show_downloaded_explorer()
            else:
                QMessageBox.information(
                    self,
                    "Downloaded Explorer",
                    "Please navigate to the Downloaded Explorer manually to view your recovered models."
                )
        except Exception as e:
            QMessageBox.warning(
                self,
                "Could not open Downloaded Explorer",
                f"Failed to open Downloaded Explorer: {str(e)}"
            )
        
    def open_html_visualizer(self):
        """Open the HTML visualizer in the default web browser"""
        html_file = self.results.get('html_file')
        if html_file and os.path.exists(html_file):
            try:
                webbrowser.open(f'file:///{html_file.replace(os.sep, "/")}')
                QMessageBox.information(
                    self,
                    "HTML Visualizer Opened",
                    f"The interactive recovery results visualizer has been opened in your default web browser.\n\n"
                    f"File location: {html_file}\n\n"
                    f"💡 Tip: You can bookmark this page or save the file for future reference."
                )
            except Exception as e:
                QMessageBox.critical(
                    self,
                    "Failed to Open Visualizer",
                    f"Could not open the HTML visualizer:\n{str(e)}\n\n"
                    f"You can manually open the file:\n{html_file}"
                )
        else:
            QMessageBox.warning(
                self,
                "Visualizer Not Available",
                "The HTML visualizer file is not available or was not generated successfully."
            )

