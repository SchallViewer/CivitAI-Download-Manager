from PyQt5.QtCore import Qt, QSize, pyqtSignal
from PyQt5.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QScrollArea, QGroupBox,
    QListWidget, QTextEdit, QPushButton, QLabel, QSizePolicy, QLineEdit,
)
from .badge_colors import Badge
from .explorer_style import CONTROLS, light_icon, style_button


class FocusAwareLineEdit(QLineEdit):
    focusLost = pyqtSignal()
    escapePressed = pyqtSignal()

    def focusOutEvent(self, event):
        super().focusOutEvent(event)
        self.focusLost.emit()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.escapePressed.emit()
            return
        super().keyPressEvent(event)


def edit_button(tooltip, callback):
    button = style_button(QPushButton(), "icon")
    button.setIcon(light_icon("edit.png"))
    button.setIconSize(QSize(16, 16))
    button.setFixedSize(32, 32)
    button.setToolTip(tooltip)
    button.setAccessibleName(tooltip)
    button.clicked.connect(callback)
    return button


class DetailsPanelBuilder:
    def __init__(self, host):
        self.host = host

    def build(self):
        host = self.host
        host.details_panel = QWidget()
        host.details_panel.setStyleSheet(CONTROLS)
        panel = QVBoxLayout(host.details_panel)
        panel.setContentsMargins(0, 0, 0, 0)
        host.details_scroll = scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        panel.addWidget(scroll, 1)
        content = QWidget()
        content.setObjectName("inspector")
        layout = QVBoxLayout(content)
        layout.setContentsMargins(18, 16, 18, 10)
        layout.setSpacing(10)
        header = QHBoxLayout()
        header.setSpacing(16)
        preview = QVBoxLayout()
        preview.setAlignment(Qt.AlignTop)
        self._preview(preview)
        header.addLayout(preview)
        info = QVBoxLayout()
        info.setAlignment(Qt.AlignTop)
        info.setSpacing(7)
        self._identity(info)
        self._metadata(info)
        self._actions(info)
        header.addLayout(info, 1)
        layout.addLayout(header)

        versions = QGroupBox("Available Versions")
        version_layout = QVBoxLayout(versions)
        self._versions(version_layout)
        self._filename(version_layout)
        layout.addWidget(versions)
        description_group = QGroupBox("Description")
        host.description = QTextEdit()
        host.description.setReadOnly(True)
        host.description.setMinimumHeight(130)
        QVBoxLayout(description_group).addWidget(host.description)
        layout.addWidget(description_group)
        scroll.setWidget(content)
        panel.addWidget(host.security_warning_label)
        host.right_panel.addWidget(host.details_panel)

    def _identity(self, layout):
        host = self.host
        host.model_name = QLabel()
        host.model_name.setTextFormat(Qt.PlainText)
        host.model_name.setWordWrap(True)
        host.model_name.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        host.model_name.setStyleSheet("font: bold 23px 'Segoe UI'; color: white;")
        layout.addWidget(host.model_name)
        host.model_name_edit = FocusAwareLineEdit()
        host.model_name_edit.hide()
        host.model_name_edit.returnPressed.connect(host.commit_model_name_edit)
        host.model_name_edit.focusLost.connect(host.cancel_model_name_edit)
        host.model_name_edit.escapePressed.connect(host.cancel_model_name_edit)
        layout.addWidget(host.model_name_edit)
        host.edit_model_name_btn = edit_button("Edit model name", host.begin_model_name_edit)
        layout.addWidget(host.edit_model_name_btn, 0, Qt.AlignLeft)
        host.model_name_error = QLabel()
        host.model_name_error.setWordWrap(True)
        host.model_name_error.setStyleSheet("color: #ff8585;")
        host.model_name_error.hide()
        layout.addWidget(host.model_name_error)

        meta = QHBoxLayout()
        host.downloaded_badge = QWidget()
        host.downloaded_badge.setObjectName("downloadedBadge")
        host.downloaded_badge.setStyleSheet("""
            QWidget#downloadedBadge { background: #03dac5; border-radius: 5px; }
            QWidget#downloadedBadge QLabel { color: #121212; font: bold 13px 'Segoe UI'; }
        """)
        badge_layout = QHBoxLayout(host.downloaded_badge)
        badge_layout.setContentsMargins(8, 4, 8, 4)
        badge_layout.setSpacing(5)
        check = QLabel()
        check.setPixmap(light_icon("check.svg", "#101010").pixmap(14, 14))
        badge_layout.addWidget(check)
        badge_layout.addWidget(QLabel("Downloaded"))
        host.downloaded_badge.hide()
        meta.addWidget(host.downloaded_badge)
        host.model_creator = QLabel()
        host.model_creator.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        host.model_id_label = QLabel()
        host.model_id_label.setStyleSheet("color: #c6c6cc; text-decoration: underline;")
        host.model_id_label.setCursor(Qt.PointingHandCursor)
        host.model_id_label.setToolTip("Copy model ID")
        meta.addWidget(host.model_id_label)
        meta.addStretch()
        layout.addLayout(meta)
        layout.addWidget(host.model_creator)

    def _preview(self, layout):
        host = self.host
        host.model_image = QLabel()
        host.model_image.setFixedSize(250, 334)
        host.model_image.setAlignment(Qt.AlignCenter)
        host.model_image.setStyleSheet("background: #1e1e20; border-radius: 8px;")
        layout.addWidget(host.model_image)
        controls = QHBoxLayout()
        host.prev_image_btn = QPushButton("◀")
        host.next_image_btn = QPushButton("▶")
        for button, step, tooltip in (
            (host.prev_image_btn, -1, "Previous image"),
            (host.next_image_btn, 1, "Next image"),
        ):
            style_button(button, "icon")
            button.setFixedSize(34, 36)
            button.setToolTip(tooltip)
            button.clicked.connect(lambda _, delta=step: host._change_details_image(delta))
        host.details_index_label = QLabel()
        host.details_index_label.setAlignment(Qt.AlignCenter)
        controls.addWidget(host.prev_image_btn)
        controls.addWidget(host.details_index_label, 1)
        controls.addWidget(host.next_image_btn)
        layout.addLayout(controls)
        host.manage_images_btn = edit_button("Manage showcase images", host.open_image_manager)
        host.manage_images_btn.hide()
        layout.addWidget(host.manage_images_btn, 0, Qt.AlignCenter)

    def _metadata(self, layout):
        host = self.host
        tags = QHBoxLayout()
        host.model_type_label = Badge('type')
        host.model_base_tag = Badge('base')
        host.model_primary_tag_label = Badge('tag')
        host.edit_main_tag_btn = edit_button("Change main tag", host.change_main_tag)
        host.edit_main_tag_btn.hide()
        for item in (host.model_type_label, host.model_base_tag, host.model_primary_tag_label,
                     host.edit_main_tag_btn):
            tags.addWidget(item)
        tags.addStretch()
        layout.addLayout(tags)

        host.model_base_model = QLabel()
        host.model_published = QLabel()
        host.model_updated = QLabel()
        for label in (host.model_base_model, host.model_published, host.model_updated):
            label.setStyleSheet("font: 13px 'Segoe UI'; color: #bdbdc5;")
            label.setWordWrap(True)
            layout.addWidget(label)

        stats = QHBoxLayout()
        host.downloads_count = QLabel("0")
        host.ratings_count = QLabel("0")
        for value, title in ((host.downloads_count, "Downloads"), (host.ratings_count, "Ratings")):
            box = QGroupBox(title)
            value.setStyleSheet("font: bold 17px 'Segoe UI'; color: white;")
            QVBoxLayout(box).addWidget(value, 0, Qt.AlignCenter)
            stats.addWidget(box)
        layout.addLayout(stats)

    def _versions(self, layout):
        host = self.host
        host.version_list = QListWidget()
        host.version_list.setFixedHeight(150)
        host.version_list.itemSelectionChanged.connect(host.version_selected)
        host.version_list.itemClicked.connect(host.version_item_clicked)
        layout.addWidget(host.version_list)

        words = QHBoxLayout()
        words.addWidget(QLabel("Trigger words"))
        words.addStretch()
        host.copy_words_btn = style_button(QPushButton("Copy"), "primary")
        host.copy_words_btn.setIcon(light_icon("copy.svg"))
        host.copy_words_btn.setEnabled(False)
        host.copy_words_btn.clicked.connect(lambda: self._copy_words())
        words.addWidget(host.copy_words_btn)
        layout.addLayout(words)
        host.trigger_words = QTextEdit()
        host.trigger_words.setReadOnly(True)
        host.trigger_words.setMinimumHeight(126)
        host.trigger_words.setPlaceholderText("Select a version to see trigger words")
        host.trigger_words.textChanged.connect(lambda: self._update_copy_button())
        layout.addWidget(host.trigger_words)
        host.security_warning_label = QLabel()
        host.security_warning_label.setWordWrap(True)
        host.security_warning_label.hide()
        host.security_warning_label.setStyleSheet("color: #ffcd84; background: #382e20; padding: 8px;")

        host.download_btn = style_button(QPushButton("Download Selected Version"), "primary")
        host.download_btn.setEnabled(False)
        host.download_btn.clicked.connect(host.download_selected_version)
        layout.addWidget(host.download_btn)

    def _update_copy_button(self):
        words = self.host.trigger_words.toPlainText().strip()
        self.host.copy_words_btn.setEnabled(bool(words and words != "No trigger words available"))

    def _copy_words(self):
        host = self.host
        QApplication.clipboard().setText(host.trigger_words.toPlainText())
        host.status_bar.showMessage("Trigger words copied", 2000)

    def _filename(self, layout):
        host = self.host
        host.file_heading = QLabel("Custom tags")
        layout.addWidget(host.file_heading)
        host.custom_tags_input = FocusAwareLineEdit()
        host.custom_tags_input.setPlaceholderText("Add custom tags (comma separated) to append to filename")
        host.custom_tags_input.returnPressed.connect(host.commit_filename_edit)
        host.custom_tags_input.focusLost.connect(host.cancel_filename_edit)
        host.custom_tags_input.escapePressed.connect(host.cancel_filename_edit)
        host.custom_tags_input.textChanged.connect(host._set_filename_confirm_enabled)
        host.filename_extension_label = QLabel()
        host.filename_extension_label.hide()
        host.filename_edit_btn = edit_button("Edit filename", host.toggle_filename_edit)
        host.filename_edit_btn.hide()
        host.filename_edit_btn.setFocusPolicy(Qt.NoFocus)
        row = QHBoxLayout()
        row.addWidget(host.custom_tags_input, 1)
        row.addWidget(host.filename_extension_label)
        row.addWidget(host.filename_edit_btn)
        layout.addLayout(row)
        host.downloaded_filename_group = QGroupBox("Downloaded File")
        host.downloaded_filename_label = QLabel()
        host.downloaded_filename_label.setWordWrap(True)
        host.downloaded_filename_label.setTextInteractionFlags(Qt.TextSelectableByMouse | Qt.TextSelectableByKeyboard)
        QVBoxLayout(host.downloaded_filename_group).addWidget(host.downloaded_filename_label)
        host.downloaded_filename_group.hide()
        layout.addWidget(host.downloaded_filename_group)

    def _actions(self, actions):
        host = self.host
        host.open_browser_btn = style_button(QPushButton("Open on Civitai"), "primary")
        host.open_browser_btn.setIcon(light_icon("external_link.svg"))
        host.open_browser_btn.clicked.connect(host.open_model_in_browser)
        actions.addWidget(host.open_browser_btn)
        host.show_in_folder_btn = QPushButton("Show in Folder")
        host.show_in_folder_btn.setEnabled(False)
        host.show_in_folder_btn.hide()
        host.show_in_folder_btn.clicked.connect(host.show_model_in_folder)
        actions.addWidget(host.show_in_folder_btn)
        host.delete_version_btn = style_button(QPushButton("Delete Selected Version"), "danger")
        host.delete_version_btn.setToolTip("Delete the selected version and keep its history")
        host.delete_version_btn.setEnabled(False)
        host.delete_version_btn.hide()
        host.delete_version_btn.clicked.connect(host.delete_selected_version)
        actions.addWidget(host.delete_version_btn)
