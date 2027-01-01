# ui_components.py
from PyQt5.QtWidgets import (
    QWidget, QLabel, QHBoxLayout, QVBoxLayout, QFrame, QProgressBar,
    QPushButton, QSizePolicy, QTreeWidget, QTreeWidgetItem
)
from PyQt5.QtGui import QPixmap, QFont, QColor, QPainter
from PyQt5.QtGui import QMovie
from PyQt5.QtCore import QBuffer, QByteArray, QPoint, Qt, QSize, pyqtSignal
from constants import PRIMARY_COLOR, BACKGROUND_COLOR, TEXT_COLOR


class CheckableTreeFilter(QPushButton):
    selectionChanged = pyqtSignal()

    def __init__(self, title, parent=None):
        super().__init__(parent)
        self.title = title
        self.parent_label = title
        self._items = []
        self.setStyleSheet(
            f"QPushButton {{ background-color: {BACKGROUND_COLOR.name()}; "
            f"color: {TEXT_COLOR.name()}; border: 1px solid {PRIMARY_COLOR.name()}; "
            "border-radius: 4px; padding: 6px; text-align: left; }"
        )

        self._popup = QFrame(self, Qt.Popup)
        self._popup.setStyleSheet(
            f"QFrame {{ background-color: {BACKGROUND_COLOR.name()}; "
            f"border: 1px solid {PRIMARY_COLOR.name()}; }}"
        )
        popup_layout = QVBoxLayout(self._popup)
        popup_layout.setContentsMargins(2, 2, 2, 2)
        self._tree = QTreeWidget(self._popup)
        self._tree.setHeaderHidden(True)
        self._tree.setSelectionMode(QTreeWidget.NoSelection)
        self._tree.setStyleSheet(
            f"QTreeWidget {{ background-color: {BACKGROUND_COLOR.name()}; "
            f"color: {TEXT_COLOR.name()}; border: none; }}"
            "QTreeWidget::item { padding: 3px; }"
        )
        popup_layout.addWidget(self._tree)
        self._tree.itemChanged.connect(self._on_item_changed)
        self.clicked.connect(self._show_popup)

    def set_items(self, parent_label, items, selected_values=None):
        self.parent_label = parent_label
        self._items = list(items)
        selected = set(selected_values) if selected_values is not None else None
        was_blocked = self._tree.blockSignals(True)
        self._tree.clear()

        root = QTreeWidgetItem([parent_label])
        root.setFlags(Qt.ItemIsEnabled | Qt.ItemIsUserCheckable)
        self._tree.addTopLevelItem(root)
        for label, value in self._items:
            child = QTreeWidgetItem([str(label)])
            child.setData(0, Qt.UserRole, value)
            child.setFlags(Qt.ItemIsEnabled | Qt.ItemIsUserCheckable)
            checked = selected is None or value in selected
            child.setCheckState(0, Qt.Checked if checked else Qt.Unchecked)
            root.addChild(child)

        root.setCheckState(
            0,
            Qt.Checked if selected is None or len(selected) >= len(self._items)
            else Qt.Unchecked if not selected
            else Qt.PartiallyChecked,
        )
        self._tree.expandAll()
        self._tree.blockSignals(was_blocked)
        self._refresh_text()

    def get_items(self):
        return list(self._items)

    def selected_values(self):
        root = self._tree.invisibleRootItem().child(0)
        return [
            root.child(index).data(0, Qt.UserRole)
            for index in range(root.childCount())
            if root.child(index).checkState(0) == Qt.Checked
        ]

    def selected_labels(self):
        selected = set(self.selected_values())
        return [label for label, value in self._items if value in selected]

    def is_all_selected(self):
        root = self._tree.invisibleRootItem().child(0)
        return root is None or root.checkState(0) == Qt.Checked

    def _on_item_changed(self, item, column):
        root = self._tree.invisibleRootItem().child(0)
        if item is root:
            state = item.checkState(0)
            if state != Qt.PartiallyChecked:
                self._tree.blockSignals(True)
                for index in range(root.childCount()):
                    root.child(index).setCheckState(0, state)
                self._tree.blockSignals(False)
        else:
            self._tree.blockSignals(True)
            states = [root.child(i).checkState(0) for i in range(root.childCount())]
            if states and all(state == Qt.Checked for state in states):
                root.setCheckState(0, Qt.Checked)
            elif any(state == Qt.Checked for state in states):
                root.setCheckState(0, Qt.PartiallyChecked)
            else:
                root.setCheckState(0, Qt.Unchecked)
            self._tree.blockSignals(False)

        self._refresh_text()
        self.selectionChanged.emit()

    def _refresh_text(self):
        labels = self.selected_labels()
        if self.is_all_selected():
            description = "All"
            tooltip = self.parent_label
        elif not labels:
            description = "None"
            tooltip = "No selection"
        elif len(labels) == 1:
            description = labels[0]
            tooltip = labels[0]
        else:
            description = f"{len(labels)} selected"
            tooltip = ", ".join(labels)
        self.setText(f"{self.title}: {description}")
        self.setToolTip(f"{self.title}: {tooltip}")

    def _show_popup(self):
        self._tree.expandAll()
        row_height = max(20, self._tree.sizeHintForRow(0))
        popup_height = min(320, row_height * (self._tree.topLevelItem(0).childCount() + 1) + 8)
        popup_width = max(self.width(), 240)
        self._popup.setFixedSize(popup_width, popup_height)
        self._tree.setColumnWidth(0, popup_width - 24)
        self._popup.move(self.mapToGlobal(QPoint(0, self.height())))
        self._popup.show()


# Largest portrait slot, matching the 120,000-pixel showcase budget.
SHOWCASE_SIZE = QSize(300, 400)


def fit_showcase(pixmap, bounds):
    if pixmap.width() <= bounds.width() and pixmap.height() <= bounds.height():
        return pixmap
    return pixmap.scaled(bounds, Qt.KeepAspectRatio, Qt.SmoothTransformation)


def clear_card_grid(layout):
    """Discard cards without letting queued Qt show events open separate windows."""
    while layout.count():
        item = layout.takeAt(0)
        card = item.widget() if item else None
        if card is not None:
            card.hide()
            card.deleteLater()


class ModelCard(QFrame):
    clicked = pyqtSignal(object)
    
    def __init__(self, model_data, parent=None):
        super().__init__(parent)
        self.model_data = model_data
        self.setCursor(Qt.PointingHandCursor)
        self.init_ui()

    def init_ui(self):
        self.setFixedSize(240, 300)
        self.setStyleSheet(f"""
            ModelCard {{
                border: 1px solid {QColor("#444").name()};
                border-radius: 8px;
                background-color: {QColor("#333").name()};
            }}
            ModelCard:hover {{
                background-color: #3a3a3a;
                border-color: #666;
            }}
        """)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(8)
        
        # Image placeholder
        self.image_label = QLabel()
        self.image_label.setFixedSize(220, 180)
        self.image_label.setAlignment(Qt.AlignCenter)
        self.image_label.setStyleSheet(f"""
            background-color: {QColor("#222").name()}; 
            border-radius: 4px;
            color: {QColor("#888").name()};
        """)
        self.image_label.setText("Loading image...")
        layout.addWidget(self.image_label)
        
        # Model name
        self.name_label = QLabel(self.model_data.get('name', 'Untitled'))
        self.name_label.setStyleSheet(f"""
            font-weight: bold; 
            font-size: 12pt; 
            color: {QColor("#e0e0e0").name()};
        """)
        self.name_label.setWordWrap(True)
        layout.addWidget(self.name_label)
        
        # Tags and type
        tags_layout = QHBoxLayout()
        tags_layout.setSpacing(6)
        
        # Model type tag (Checkpoint, LoRA, Embedding, etc.)
        raw_type = self.model_data.get('type') or self.model_data.get('modelType') or self.model_data.get('model_type') or 'Unknown'
        type_map = {
            'LORA': 'LoRA',
            'Embeddings': 'Embedding',
            'TextualInversion': 'Textual Inversion',
            'Hypernetwork': 'Hypernetwork',
            'Checkpoint': 'Checkpoint',
            'Aesthetic': 'Aesthetic Gradient',
            'Textures': 'Textures'
        }
        type_label = type_map.get(raw_type, str(raw_type))
        type_tag = QLabel(type_label)
        type_tag.setStyleSheet(f"""
            background-color: {QColor('#555').name()};
            color: white;
            padding: 2px 6px;
            border-radius: 4px;
            font-size: 9pt;
        """)
        tags_layout.addWidget(type_tag)

        # Base model tag (if provided in version or model metadata)
        base_model_name = None
        # try to read from model_data top-level
        if isinstance(self.model_data.get('baseModel'), str):
            base_model_name = self.model_data.get('baseModel')
        # or try to infer from first version
        versions = self.model_data.get('modelVersions') or self.model_data.get('versions') or []
        if not base_model_name and versions and isinstance(versions[0], dict):
            bm = versions[0].get('baseModel') or versions[0].get('base_model')
            if isinstance(bm, str):
                base_model_name = bm
        if base_model_name:
            base_tag = QLabel(base_model_name)
            base_tag.setStyleSheet(f"""
                background-color: {QColor('#4caf50').name()};
                color: white;
                padding: 2px 6px;
                border-radius: 4px;
                font-size: 9pt;
            """)
            tags_layout.addWidget(base_tag)

        # Main tag (choose by priority: meme, concept, character, style, clothing, pose)
        tags = self.model_data.get('tags') or []
        main_tag_name = self.model_data.get('main_tag') or 'General'
        if not self.model_data.get('main_tag') and tags:
            # Build list of tag names preserving original casing
            names = []
            for t in tags:
                if isinstance(t, dict):
                    n = t.get('name') or ''
                else:
                    n = str(t or '')
                if n:
                    names.append(n)

            # Priority list (left = higher priority)
            priority = ['meme', 'concept', 'character', 'style', 'clothing', 'pose']
            chosen = None
            # map lowercased to original for case-insensitive match
            lower_map = {n.lower(): n for n in names}
            for p in priority:
                if p in lower_map:
                    chosen = lower_map[p]
                    break

            # fallback to first tag if no priority matched
            if not chosen and names:
                chosen = names[0]

            if chosen:
                main_tag_name = chosen

        self.main_tag_label = QLabel(main_tag_name)
        self.main_tag_label.setStyleSheet(f"""
            background-color: {QColor('#7e57c2').name()};
            color: white;
            padding: 2px 6px;
            border-radius: 4px;
            font-size: 9pt;
        """)
        tags_layout.addWidget(self.main_tag_label)
        tags_layout.addStretch()
        layout.addLayout(tags_layout)

    def set_model_name(self, name):
        self.model_data['name'] = name
        self.name_label.setText(name)

    def set_main_tag(self, tag_name):
        self.model_data['main_tag'] = tag_name
        self.main_tag_label.setText(tag_name or 'General')
    
    def set_image(self, pixmap):
        # Clear placeholder text and set pixmap if available
        try:
            self.image_label.setText("")
            if pixmap and not pixmap.isNull():
                self.image_label.setPixmap(
                    fit_showcase(pixmap, self.image_label.size())
                )
        except Exception:
            # Fallback: leave placeholder text
            pass

    def set_image_from_bytes(self, data_bytes):
        """Accept raw image bytes. If animated (GIF), use QMovie; otherwise display a QPixmap."""
        try:
            # Try to detect GIF animation by magic bytes. For cards we skip animated images
            if data_bytes[:6] in (b'GIF87a', b'GIF89a'):
                # Indicate to caller that this was animated and not rendered
                return False

            # Fallback to static pixmap
            pixmap = QPixmap()
            pixmap.loadFromData(data_bytes)
            if not pixmap.isNull():
                self.set_image(pixmap)
                return True
            return False
        except Exception:
            return False
    
    def mousePressEvent(self, event):
        # Emit the model data when clicked
        self.clicked.emit(self.model_data)
        super().mousePressEvent(event)

class DownloadProgressWidget(QWidget):
    cancel_requested = pyqtSignal(str)
    def __init__(self, task, download_manager=None, parent=None):
        super().__init__(parent)
        self.task = task
        self.download_manager = download_manager
        self.init_ui()
        self.connect_signals()
    
    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        
        # File info
        name_label = QLabel(self.task.file_name)
        name_label.setStyleSheet("font-weight: bold; color: #ddd;")
        layout.addWidget(name_label)
        
        # Progress bar
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setStyleSheet(f"""
            QProgressBar {{
                border: 1px solid {QColor("#444").name()};
                border-radius: 4px;
                background-color: {QColor("#2a2a2a").name()};
                height: 12px;
            }}
            QProgressBar::chunk {{
                background-color: {QColor("#7e57c2").name()};
                border-radius: 4px;
            }}
        """)
        layout.addWidget(self.progress_bar)
        
        # Status and actions
        status_layout = QHBoxLayout()
        
        self.status_label = QLabel("Starting...")
        self.status_label.setStyleSheet("color: #aaa; font-size: 10pt;")
        status_layout.addWidget(self.status_label)
        
        status_layout.addStretch()
        
        self.cancel_button = QPushButton("Cancel")
        self.cancel_button.setStyleSheet(f"""
            QPushButton {{
                background-color: {QColor("#5a5a5a").name()};
                color: {QColor("#ddd").name()};
                padding: 2px 8px;
                border-radius: 4px;
            }}
            QPushButton:hover {{
                background-color: {QColor("#6a6a6a").name()};
            }}
        """)
        self.cancel_button.setFixedSize(60, 22)
        self.cancel_button.clicked.connect(self.cancel_download)
        status_layout.addWidget(self.cancel_button)
        
        layout.addLayout(status_layout)
    
    def connect_signals(self):
        self.task.signals.progress.connect(self.update_progress)
        self.task.signals.completed.connect(self.download_completed)
        self.task.signals.error.connect(self.download_error)
        
        # Connect to download manager phase signals if available
        if self.download_manager:
            try:
                self.download_manager.download_file_completed.connect(self.file_download_completed)
                self.download_manager.download_gathering_images.connect(self.gathering_images)
                self.download_manager.download_fully_completed.connect(self.fully_completed)
            except Exception:
                pass
    
    def update_progress(self, file_name, received, total):
        if file_name == self.task.file_name:
            percent = int((received / total) * 100) if total > 0 else 0
            self.progress_bar.setValue(percent)
            size_mb = received / 1024 / 1024
            total_mb = total / 1024 / 1024
            self.status_label.setText(f"Downloading: {percent}% ({size_mb:.1f}/{total_mb:.1f} MB)")
    
    def download_completed(self, file_name, file_path, file_size):
        if file_name == self.task.file_name:
            # Don't mark as completed yet - wait for post-processing
            self.status_label.setText("File downloaded - Gathering images...")
            self.progress_bar.setValue(100)
            
    def file_download_completed(self, file_name):
        if file_name == self.task.file_name:
            self.status_label.setText("File downloaded - Gathering images...")
            self.progress_bar.setValue(100)
            
    def gathering_images(self, file_name):
        if file_name == self.task.file_name:
            self.status_label.setText("Gathering images...")
            self.progress_bar.setRange(0, 0)  # Indeterminate progress
            
    def fully_completed(self, file_name):
        if file_name == self.task.file_name:
            self.status_label.setText("Completed")
            self.progress_bar.setRange(0, 100)  # Back to normal range
            self.progress_bar.setValue(100)
            self.cancel_button.setVisible(False)
    
    def download_error(self, file_name, error):
        if file_name == self.task.file_name:
            self.status_label.setText(f"Error: {error}")
            self.cancel_button.setText("Close")
    
    def cancel_download(self):
        # emit a cancel request so the manager can update queue/active lists
        try:
            self.cancel_requested.emit(self.task.file_name)
        except Exception:
            pass
        # also call task.cancel() to stop the running download
        try:
            self.task.cancel()
        except Exception:
            pass
        self.status_label.setText("Cancelled")
        self.cancel_button.setVisible(False)