# settings_dialog.py
from PyQt5.QtWidgets import (
    QDialog, QVBoxLayout, QFormLayout, QLineEdit, QPushButton,
    QDialogButtonBox, QHBoxLayout, QLabel,
    QWidget, QAbstractItemView, QTableWidget, QTableWidgetItem, QHeaderView,
    QMessageBox
)
from PyQt5.QtGui import QIcon,QFont
import os
from constants import PRIMARY_COLOR, BACKGROUND_COLOR, TEXT_COLOR, BORDER_COLOR
from model_path_settings_dialog import ModelPathSettingsDialog
from api_key_dialog import ApiKeyDialog


class SettingsDialog(QDialog):
    def __init__(self, settings_manager, parent=None):
        super().__init__(parent)
        self.settings_manager = settings_manager
        self.model_download_paths = self.settings_manager.get_model_download_paths()
        self.setWindowTitle("Settings")
        icons_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "icons")
        self.setWindowIcon(QIcon(os.path.join(icons_dir, "setting.svg")))
        # Make dialog larger and resizable to accommodate new sections
        try:
            self.setMinimumSize(560, 650)
            self.resize(640, 760)
        except Exception:
            # fallback fixed size if resize APIs fail
            self.setFixedSize(640, 760)
        self.setStyleSheet(f"""
            QDialog {{
                background-color: {BACKGROUND_COLOR.name()};
                color: {TEXT_COLOR.name()};
            }}
            QLabel {{
                color: {TEXT_COLOR.name()};
            }}
        """)
        self.init_ui()
    
    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(15)
        
        # API Configuration section
        api_section = QLabel("API Configuration")
        api_section.setFont(QFont("Segoe UI", 12, QFont.Bold))
        api_section.setStyleSheet(f"color: {PRIMARY_COLOR.name()}; margin-bottom: 10px;")
        layout.addWidget(api_section)
        
        # API Key manager
        api_layout = QFormLayout()
        api_layout.setVerticalSpacing(15)

        api_row = QHBoxLayout()
        self.api_key_status = QLabel()
        self.api_key_status.setStyleSheet("color: #aaaaaa;")
        self.api_key_status.setWordWrap(True)
        api_row.addWidget(self.api_key_status, 1)

        self.manage_api_key_button = QPushButton("Manage API Key")
        self.manage_api_key_button.clicked.connect(self.open_api_key_dialog)
        self.manage_api_key_button.setStyleSheet(f"""
            QPushButton {{
                background-color: {PRIMARY_COLOR.name()};
                color: white;
                padding: 6px;
                border-radius: 4px;
            }}
            QPushButton:hover {{
                background-color: #9575cd;
            }}
        """)
        api_row.addWidget(self.manage_api_key_button)
        api_layout.addRow("API Key (optional):", api_row)


        self.refresh_api_key_status()

        # Removed obsolete popular period setting (handled directly in explorer filters)
        layout.addLayout(api_layout)
        
        # Download Configuration section
        dl_section = QLabel("Download Configuration")
        dl_section.setFont(QFont("Segoe UI", 12, QFont.Bold))
        dl_section.setStyleSheet(f"color: {PRIMARY_COLOR.name()}; margin-top: 20px; margin-bottom: 10px;")
        layout.addWidget(dl_section)
        
        # Download Directory
        download_layout = QFormLayout()
        download_layout.setVerticalSpacing(15)
        
        download_dir_layout = QHBoxLayout()
        download_dir_layout.setContentsMargins(0, 0, 0, 0)
        download_dir_layout.setSpacing(8)

        self.download_path_hint = QLabel("Use the model-type path editor to define folders.")
        self.download_path_hint.setStyleSheet("color: #aaaaaa;")
        self.download_path_hint.setWordWrap(True)
        download_dir_layout.addWidget(self.download_path_hint, 1)
        label_row = QWidget()
        label_row_layout = QHBoxLayout(label_row)
        label_row_layout.setContentsMargins(0, 0, 0, 0)
        label_row_layout.setSpacing(8)
        label_row_layout.addWidget(QLabel("Download Folder:"))

        self.model_paths_button = QPushButton("...")
        self.model_paths_button.setToolTip("Open per-model download folder settings")
        self.model_paths_button.clicked.connect(self.open_model_path_settings)
        self.model_paths_button.setStyleSheet(f"""
            QPushButton {{
                background-color: {PRIMARY_COLOR.name()};
                color: white;
                padding: 6px;
                border-radius: 4px;
            }}
            QPushButton:hover {{
                background-color: #9575cd;
            }}
        """)
        label_row_layout.addWidget(self.model_paths_button)
        label_row_layout.addStretch()

        download_layout.addRow(label_row, download_dir_layout)

        self.model_paths_summary = QLabel()
        self.model_paths_summary.setStyleSheet("color: #aaaaaa; font-size: 11px;")
        self.model_paths_summary.setWordWrap(True)
        download_layout.addRow(self.model_paths_summary)
        self.refresh_model_paths_summary()
        layout.addLayout(download_layout)
        
        # Main tag section
        tag_section = QLabel("Main Tag Priority & Aliases")
        tag_section.setFont(QFont("Segoe UI", 12, QFont.Bold))
        tag_section.setStyleSheet(f"color: {PRIMARY_COLOR.name()}; margin-top: 20px; margin-bottom: 10px;")
        layout.addWidget(tag_section)

        tag_layout = QVBoxLayout()
        instruction_label = QLabel(
            "Choose main-tag priority and the alias shown for each matching model tag."
        )
        instruction_label.setWordWrap(True)
        instruction_label.setStyleSheet("color: #aaaaaa; font-size: 11px; margin-bottom: 10px;")
        tag_layout.addWidget(instruction_label)

        self.main_tag_alias_table = QTableWidget(0, 2)
        self.main_tag_alias_table.setHorizontalHeaderLabels(
            ["Priority tag", "Main tag alias"]
        )
        self.main_tag_alias_table.horizontalHeader().setSectionResizeMode(
            QHeaderView.Stretch
        )
        self.main_tag_alias_table.setSelectionBehavior(
            QAbstractItemView.SelectRows
        )
        self.main_tag_alias_table.setSelectionMode(
            QAbstractItemView.SingleSelection
        )
        self.main_tag_alias_table.setEditTriggers(
            QAbstractItemView.DoubleClicked
            | QAbstractItemView.EditKeyPressed
            | QAbstractItemView.SelectedClicked
        )
        self.main_tag_alias_table.setStyleSheet(f"""
            QTableWidget {{
                background-color: {BACKGROUND_COLOR.name()};
                color: {TEXT_COLOR.name()};
                gridline-color: {BORDER_COLOR.name()};
                border: 1px solid {BORDER_COLOR.name()};
            }}
            QTableWidget::item:selected {{
                background-color: {PRIMARY_COLOR.name()};
                color: white;
            }}
            QHeaderView::section {{
                background-color: {PRIMARY_COLOR.name()};
                color: white;
                padding: 4px;
                border: none;
            }}
            QTableCornerButton::section {{
                background-color: {PRIMARY_COLOR.name()};
                border: none;
            }}
        """)
        for row in self.settings_manager.get("main_tag_aliases", []) or []:
            if isinstance(row, dict):
                self._add_main_tag_alias_row(
                    row.get("tag", ""), row.get("alias", "")
                )
        tag_layout.addWidget(self.main_tag_alias_table)

        btn_row = QHBoxLayout()
        self.add_tag_input = QLineEdit()
        self.add_tag_input.setPlaceholderText("Tag")
        self.add_alias_input = QLineEdit()
        self.add_alias_input.setPlaceholderText("Add alias")
        self.add_btn = QPushButton("Add")
        self.add_btn.clicked.connect(self.add_main_tag_alias)
        self.rem_btn = QPushButton("Remove")
        self.rem_btn.clicked.connect(self.remove_main_tag_alias)
        self.up_btn = QPushButton("Move Up")
        self.up_btn.clicked.connect(lambda: self.move_main_tag_alias(-1))
        self.down_btn = QPushButton("Move Down")
        self.down_btn.clicked.connect(lambda: self.move_main_tag_alias(1))

        for line_edit in (self.add_tag_input, self.add_alias_input):
            line_edit.setStyleSheet(f"""
                QLineEdit {{
                    background-color: {BACKGROUND_COLOR.name()};
                    color: {TEXT_COLOR.name()};
                    border: 1px solid {BORDER_COLOR.name()};
                    border-radius: 4px;
                    padding: 6px;
                }}
                QLineEdit:focus {{
                    border: 1px solid {PRIMARY_COLOR.name()};
                }}
            """)

        control_button_style = f"""
            QPushButton {{
                background-color: {PRIMARY_COLOR.name()};
                color: white;
                padding: 6px 10px;
                border-radius: 4px;
            }}
            QPushButton:hover {{
                background-color: #9575cd;
            }}
            QPushButton:disabled {{
                background-color: #555555;
                color: #bcbcbc;
            }}
        """
        for button in (self.add_btn, self.rem_btn, self.up_btn, self.down_btn):
            button.setStyleSheet(control_button_style)

        btn_row.addWidget(self.add_tag_input)
        btn_row.addWidget(self.add_alias_input)
        btn_row.addWidget(self.add_btn)
        btn_row.addWidget(self.rem_btn)
        btn_row.addWidget(self.up_btn)
        btn_row.addWidget(self.down_btn)
        tag_layout.addLayout(btn_row)
        layout.addLayout(tag_layout)

    # Images folder is fixed to workspace 'images' and not editable by user

        # History Management section
        history_section = QLabel("History Management")
        history_section.setFont(QFont("Segoe UI", 12, QFont.Bold))
        history_section.setStyleSheet(f"color: {PRIMARY_COLOR.name()}; margin-top: 20px; margin-bottom: 10px;")
        layout.addWidget(history_section)
        
        # History Management actions (single recovery button)
        history_layout = QHBoxLayout()
        recover_button = QPushButton("Recover Models Data")
        recover_button.setStyleSheet(f"""
            QPushButton {{
                background-color: {PRIMARY_COLOR.name()};
                color: white;
                padding: 10px;
                border-radius: 4px;
                font-weight: bold;
            }}
            QPushButton:hover {{
                background-color: #9575cd;
            }}
        """)
        # Placeholder: no logic yet, only UI wiring
        recover_button.clicked.connect(self.recover_models_data)
        history_layout.addWidget(recover_button)
        history_layout.addStretch()
        layout.addLayout(history_layout)
        
        # Dialog buttons
        button_box = QDialogButtonBox(
            QDialogButtonBox.Ok | QDialogButtonBox.Cancel
        )
        button_box.setStyleSheet("""
            QDialogButtonBox {
                border-top: 1px solid #333;
                padding-top: 15px;
            }
        """)
        button_box.accepted.connect(self.save_settings)
        button_box.rejected.connect(self.reject)
        layout.addWidget(button_box)
    
    def open_model_path_settings(self):
        dlg = ModelPathSettingsDialog(self.model_download_paths, self)
        if dlg.exec_() == QDialog.Accepted:
            self.model_download_paths = dlg.get_definitions()
            self.refresh_model_paths_summary()

    def open_api_key_dialog(self):
        dlg = ApiKeyDialog(self.settings_manager, self)
        dlg.exec_()
        self.refresh_api_key_status()

    def refresh_api_key_status(self):
        if self.settings_manager.has_api_key():
            self.api_key_status.setText("Configured")
        else:
            self.api_key_status.setText("Not configured")

    def refresh_model_paths_summary(self):
        defs = self.model_download_paths or []
        if not defs:
            self.model_paths_summary.setText("No model-type paths configured.")
            return
        non_empty = [d for d in defs if str(d.get("download_dir") or "").strip()]
        self.model_paths_summary.setText(
            f"Configured model-type folders: {len(defs)} entries ({len(non_empty)} with valid path set)."
        )
        
    
    def export_history(self):
        # Implementation to export history
        pass
    
    def import_history(self):
        # Implementation to import history
        pass

    def recover_models_data(self):
        """Start the model recovery process"""
        from PyQt5.QtWidgets import QMessageBox
        from model_recovery import ModelRecoveryManager
        
        # Show information dialog before starting recovery
        msg = QMessageBox(self)
        msg.setWindowTitle("Model Recovery Process")
        msg.setIcon(QMessageBox.Information)
        
        # Set the main message
        msg.setText("Model Recovery Process")
        
        # Set detailed information
        detailed_info = """
<b>What this process does:</b>
• Scans the selected model download folders for model files (.safetensors, .ckpt, .pt, .pth, .bin)
• Calculates SHA256 hash for each file to identify it uniquely
• Queries CivitAI database using the hash to recover metadata
• Downloads preview images and stores them in workspace/images folder
• Saves all recovered data to the local database

<b>What data will be recovered:</b>
• Model name, type, creator, and description
• Version information and trained words/trigger keywords
• Preview images (up to 5 per model)
• Tags, base model information, and publishing dates

<b>Important considerations:</b>
• <b>Processing time:</b> Large collections may take considerable time to process
• <b>API rate limiting:</b> Requests are throttled to avoid overloading CivitAI servers
• <b>Internet required:</b> Active connection needed for API queries and image downloads
• <b>Testing mode:</b> You can rollback all changes after completion for testing
• <b>Safe operation:</b> Only adds data, does not modify or move your model files

<b>Files that will be skipped:</b>
• Models already registered in the database
• Files that cannot be found in CivitAI's database
• Duplicate files (same hash)

Do you want to start the model recovery process?
        """
        
        msg.setDetailedText(detailed_info.strip())
        msg.setStandardButtons(QMessageBox.Yes | QMessageBox.No)
        msg.setDefaultButton(QMessageBox.No)
        
        # Style the message box
        msg.setStyleSheet(f"""
            QMessageBox {{
                background-color: {BACKGROUND_COLOR.name()};
                color: {TEXT_COLOR.name()};
            }}
            QMessageBox QLabel {{
                color: {TEXT_COLOR.name()};
            }}
            QPushButton {{
                background-color: {PRIMARY_COLOR.name()};
                color: white;
                padding: 8px 16px;
                border-radius: 4px;
                font-weight: bold;
                min-width: 80px;
            }}
            QPushButton:hover {{
                background-color: #9575cd;
            }}
        """)
        
        # Show the dialog and check user's choice
        reply = msg.exec_()
        
        if reply == QMessageBox.Yes:
            # User confirmed, start the recovery process
            recovery_manager = ModelRecoveryManager(self.parent())
            recovery_manager.start_recovery()
            
            # Close settings dialog after starting recovery
            self.accept()
        # If user clicked No, do nothing and stay in settings dialog
    
    def save_settings(self):
        main_tag_aliases = []
        seen_tags = set()
        for row in range(self.main_tag_alias_table.rowCount()):
            tag = self.main_tag_alias_table.item(row, 0)
            alias = self.main_tag_alias_table.item(row, 1)
            tag_text = tag.text().strip() if tag else ""
            alias_text = alias.text().strip() if alias else ""
            if not tag_text:
                QMessageBox.warning(
                    self, "Invalid tag", "Priority tags cannot be blank."
                )
                return
            if tag_text.lower() in seen_tags:
                QMessageBox.warning(
                    self, "Duplicate tag", f"Priority tag '{tag_text}' appears more than once."
                )
                return
            seen_tags.add(tag_text.lower())
            main_tag_aliases.append({
                "tag": tag_text,
                "alias": alias_text or tag_text,
            })
        self.settings_manager.set_model_download_paths(self.model_download_paths)
        # popular period removed
        self.settings_manager.set("main_tag_aliases", main_tag_aliases)
        # images folder is fixed to workspace/images; no user setting
        self.accept()

    def _add_main_tag_alias_row(self, tag, alias):
        row = self.main_tag_alias_table.rowCount()
        self.main_tag_alias_table.insertRow(row)
        self.main_tag_alias_table.setItem(
            row, 0, QTableWidgetItem(str(tag or ""))
        )
        self.main_tag_alias_table.setItem(
            row, 1, QTableWidgetItem(str(alias or ""))
        )

    def add_main_tag_alias(self):
        tag_txt = self.add_tag_input.text().strip()
        alias_txt = self.add_alias_input.text().strip()
        if not tag_txt:
            return
        existing = {
            self.main_tag_alias_table.item(row, 0).text().strip().lower()
            for row in range(self.main_tag_alias_table.rowCount())
            if self.main_tag_alias_table.item(row, 0)
        }
        if tag_txt.lower() in existing:
            QMessageBox.warning(
                self, "Duplicate tag", f"Priority tag '{tag_txt}' already exists."
            )
            return
        self._add_main_tag_alias_row(tag_txt, alias_txt or tag_txt)
        self.add_tag_input.clear()
        self.add_alias_input.clear()

    def remove_main_tag_alias(self):
        row = self.main_tag_alias_table.currentRow()
        if row >= 0:
            self.main_tag_alias_table.removeRow(row)

    def move_main_tag_alias(self, offset):
        table = self.main_tag_alias_table
        row = table.currentRow()
        target = row + offset
        if row < 0 or target < 0 or target >= table.rowCount():
            return
        values = [
            table.item(row, column).text() if table.item(row, column) else ""
            for column in range(table.columnCount())
        ]
        table.removeRow(row)
        table.insertRow(target)
        for column, value in enumerate(values):
            table.setItem(target, column, QTableWidgetItem(value))
        table.selectRow(target)
