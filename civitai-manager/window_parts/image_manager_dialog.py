import logging
import os
import uuid

from PyQt5.QtCore import Qt, QTimer, QSize, pyqtSignal
from PyQt5.QtGui import QIcon, QImage, QPixmap
from PyQt5.QtWidgets import (
    QDialog,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from constants import BACKGROUND_COLOR, CARD_BACKGROUND, PRIMARY_COLOR, TEXT_COLOR
from image_storage import MAX_IMAGES_PER_MODEL, get_model_images_dir
from ui_helpers import ImageLoaderThread


class ImageManagerDialog(QDialog):
    imagesChanged = pyqtSignal()
    MAX_IMAGES = MAX_IMAGES_PER_MODEL
    SUPPORTED_FORMATS = {".png", ".jpg", ".jpeg"}

    def __init__(self, host, model_id, model_name, version_id, parent=None):
        super().__init__(parent or host)
        self.host = host
        self.db_manager = host.db_manager
        self.model_id = model_id
        self.model_name = model_name
        self.version_id = version_id
        self._threads = []
        self._frames = {}
        self._preview_targets = {}
        self.setWindowTitle("Manage Showcase Images")
        self.resize(760, 560)
        self.setStyleSheet(
            f"QDialog {{ background-color: {BACKGROUND_COLOR.name()}; color: {TEXT_COLOR.name()}; }}"
        )

        layout = QVBoxLayout(self)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.viewport().setStyleSheet(
            f"background-color: {BACKGROUND_COLOR.name()};"
        )
        container = QWidget()
        container.setStyleSheet(
            f"background-color: {BACKGROUND_COLOR.name()};"
        )
        self.grid = QGridLayout(container)
        self.grid.setContentsMargins(8, 8, 8, 8)
        self.grid.setSpacing(12)
        scroll.setWidget(container)
        layout.addWidget(scroll)
        self.reload_images()

    def _icons_dir(self):
        return os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "icons",
        )

    def _log_error(self, message):
        logger = getattr(self.host, "_ensure_logger", None)
        try:
            if logger:
                logger().error("%s", message)
                return
        except Exception:
            pass
        logging.getLogger(__name__).error("%s", message)

    def _flash_error(self, widget, message):
        self._log_error(message)
        original_style = widget.styleSheet()
        if isinstance(widget, QFrame):
            widget.setStyleSheet(
                "QFrame { border: 2px solid #f44336; border-radius: 6px; "
                "background-color: #3a2525; }"
            )
        else:
            widget.setStyleSheet(
                "QPushButton { border: 2px solid #f44336; border-radius: 6px; "
                "background-color: #3a2525; }"
            )
        timer = QTimer(widget)
        timer.setSingleShot(True)
        timer.timeout.connect(lambda: widget.setStyleSheet(original_style))
        timer.start(3000)

    def _make_icon_button(self, icon_name, tooltip):
        button = QPushButton()
        button.setIcon(QIcon(os.path.join(self._icons_dir(), icon_name)))
        button.setIconSize(QSize(18, 18))
        button.setFixedSize(30, 28)
        button.setToolTip(tooltip)
        button.setStyleSheet(
            f"QPushButton {{ background-color: {PRIMARY_COLOR.name()}; border: 0; border-radius: 4px; }}"
            "QPushButton:hover { background-color: #9575cd; }"
        )
        return button

    def _load_preview(self, image, label):
        path = image.get("local_path")
        source = path if path and os.path.isfile(path) else image.get("url")
        if not source:
            label.setText("Image unavailable")
            return
        pixmap = QPixmap(source) if os.path.isfile(source) else QPixmap()
        if not pixmap.isNull():
            label.setPixmap(pixmap.scaled(150, 112, Qt.KeepAspectRatio, Qt.SmoothTransformation))
            return
        headers = getattr(getattr(self.host, "api", None), "headers", None)
        request_id = object()
        self._preview_targets[request_id] = label
        thread = ImageLoaderThread(source, request_id, headers=headers)
        thread.image_loaded.connect(self._set_preview)
        thread.start()
        self._threads.append(thread)

    def _set_preview(self, _url, image_data, request_id):
        target = self._preview_targets.pop(request_id, None)
        if target is None:
            return
        if isinstance(image_data, (bytes, bytearray)):
            pixmap = QPixmap()
            pixmap.loadFromData(bytes(image_data))
        else:
            pixmap = image_data
        if pixmap and not pixmap.isNull():
            target.setPixmap(
                pixmap.scaled(150, 112, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            )

    def _make_image_tile(self, image):
        frame = QFrame()
        frame.setStyleSheet(
            f"QFrame {{ background-color: {CARD_BACKGROUND.name()}; border: 1px solid #666; "
            "border-radius: 6px; }"
        )
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(8, 8, 8, 8)
        preview = QLabel()
        preview.setFixedSize(150, 112)
        preview.setAlignment(Qt.AlignCenter)
        preview.setStyleSheet("background-color: #222; border: 0;")
        self._load_preview(image, preview)
        layout.addWidget(preview, alignment=Qt.AlignCenter)

        index_label = QLabel(f"Image {int(image.get('position', 0)) + 1}")
        index_label.setAlignment(Qt.AlignCenter)
        index_label.setStyleSheet("border: 0;")
        layout.addWidget(index_label)

        buttons = QHBoxLayout()
        edit_button = self._make_icon_button("edit.png", "Replace image")
        edit_button.clicked.connect(lambda _checked=False, row=image, tile=frame: self.replace_image(row, tile))
        buttons.addWidget(edit_button)
        delete_button = self._make_icon_button("trash.png", "Delete image")
        delete_button.clicked.connect(lambda _checked=False, row=image: self.delete_image(row))
        buttons.addWidget(delete_button)
        layout.addLayout(buttons)
        self._frames[image["id"]] = frame
        return frame

    def _make_upload_tile(self):
        self.upload_button = QPushButton()
        self.upload_button.setIcon(QIcon(os.path.join(self._icons_dir(), "upload.png")))
        self.upload_button.setIconSize(QSize(36, 36))
        self.upload_button.setFixedSize(170, 182)
        self.upload_button.setToolTip("Upload showcase image")
        self.upload_button.setStyleSheet(
            f"""
            QPushButton {{
                background-color: {BACKGROUND_COLOR.name()};
                border: 1px solid #777;
                border-radius: 6px;
            }}
            QPushButton:hover {{
                background-color: {CARD_BACKGROUND.name()};
                border-color: #aaa;
            }}
            """
        )
        self.upload_button.clicked.connect(self.upload_image)
        return self.upload_button

    def reload_images(self):
        # A rebuilt grid invalidates all pending callbacks to its old preview labels.
        self._preview_targets.clear()
        self._frames.clear()
        while self.grid.count():
            item = self.grid.takeAt(0)
            widget = item.widget()
            if widget:
                widget.deleteLater()

        images = self.db_manager.get_version_images(self.version_id)
        for index, image in enumerate(images):
            self.grid.addWidget(self._make_image_tile(image), index // 4, index % 4)
        upload_index = len(images)
        self.grid.addWidget(self._make_upload_tile(), upload_index // 4, upload_index % 4)
        self.grid.setRowStretch((upload_index // 4) + 1, 1)

    def _select_image(self):
        return QFileDialog.getOpenFileName(
            self,
            "Select showcase image",
            "",
            "Supported images (*.png *.jpg *.jpeg);;All files (*)",
        )[0]

    def _save_image(self, source_path, image_id=None, tile=None):
        extension = os.path.splitext(source_path)[1].lower()
        if extension not in self.SUPPORTED_FORMATS:
            self._flash_error(tile or self.upload_button, f"Unsupported showcase image format: {extension or '(none)'}")
            return

        dest_path = None
        record_saved = False
        try:
            with open(source_path, "rb") as image_file:
                content = image_file.read()
            if QImage.fromData(content).isNull():
                raise ValueError("Selected file is not a readable image.")

            images = self.db_manager.get_version_images(self.version_id)
            if image_id is None and len(images) >= self.MAX_IMAGES:
                self._flash_error(self.upload_button, f"Image limit reached for version {self.version_id}.")
                return

            position = next(
                (int(row["position"]) for row in images if row["id"] == image_id),
                max((int(row["position"]) for row in images), default=-1) + 1,
            )
            image_dir = get_model_images_dir(self.model_name, self.model_id)
            os.makedirs(image_dir, exist_ok=True)
            dest_path = os.path.join(
                image_dir,
                f"v{self.version_id}_img_{position + 1}_{uuid.uuid4().hex[:8]}{extension}",
            )

            from download_manager import _process_and_write_image_bytes
            _process_and_write_image_bytes(content, dest_path, extension)
            if not os.path.isfile(dest_path) or os.path.getsize(dest_path) == 0:
                raise OSError("Compressed image was not written.")

            if image_id is None:
                saved = self.db_manager.store_image(
                    self.model_id,
                    self.version_id,
                    None,
                    dest_path,
                    position=position,
                )
            else:
                old_image = next(row for row in images if row["id"] == image_id)
                saved = self.db_manager.update_version_image(image_id, self.version_id, dest_path)
            if not saved:
                raise RuntimeError("The image record could not be saved.")
            record_saved = True
        except Exception as error:
            if not record_saved and dest_path and os.path.exists(dest_path):
                try:
                    os.remove(dest_path)
                except OSError:
                    pass
            self._flash_error(tile or self.upload_button, f"Showcase image could not be saved: {error}")
            return

        if image_id is not None:
            self._remove_if_unreferenced(old_image.get("local_path"))
        try:
            self.reload_images()
        except Exception as error:
            self._log_error(f"Showcase image list could not be refreshed: {error}")
            QMessageBox.warning(self, "Image refresh failed", str(error))
        self.accepted_image_change()

    def closeEvent(self, event):
        self._preview_targets.clear()
        super().closeEvent(event)

    def accepted_image_change(self):
        self.imagesChanged.emit()

    def upload_image(self):
        try:
            images = self.db_manager.get_version_images(self.version_id)
        except Exception as error:
            self._flash_error(self.upload_button, f"Showcase images could not be loaded: {error}")
            return
        if len(images) >= self.MAX_IMAGES:
            self._flash_error(self.upload_button, f"Image limit reached for version {self.version_id}.")
            return
        source_path = self._select_image()
        if source_path:
            self._save_image(source_path)

    def replace_image(self, image, tile):
        source_path = self._select_image()
        if source_path:
            self._save_image(source_path, image["id"], tile)

    def _remove_if_unreferenced(self, path):
        if not path:
            return
        try:
            if self.db_manager.is_image_path_referenced(path):
                return
            if os.path.isfile(path):
                os.remove(path)
        except Exception as error:
            self._log_error(f"Old showcase image could not be removed: {error}")
            QMessageBox.warning(self, "Image cleanup failed", str(error))

    def delete_image(self, image):
        result = QMessageBox.question(
            self,
            "Delete showcase image",
            f"Delete Image {int(image.get('position', 0)) + 1}?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if result != QMessageBox.Yes:
            return
        try:
            deleted, path = self.db_manager.delete_version_image(image["id"], self.version_id)
            if not deleted:
                raise RuntimeError("The image record no longer exists.")
        except Exception as error:
            self._log_error(f"Showcase image could not be deleted: {error}")
            QMessageBox.critical(self, "Image deletion failed", str(error))
            return

        self._remove_if_unreferenced(path)
        try:
            self.reload_images()
        except Exception as error:
            self._log_error(f"Showcase image list could not be refreshed: {error}")
            QMessageBox.warning(self, "Image refresh failed", str(error))
        self.accepted_image_change()
