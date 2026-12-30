import logging
import os
import uuid

from PyQt5.QtCore import QEvent, QSize, Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QImage, QPixmap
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
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from constants import BACKGROUND_COLOR, CARD_BACKGROUND, PRIMARY_COLOR, SECONDARY_COLOR, TEXT_COLOR
from image_storage import MAX_IMAGES_PER_MODEL, get_model_images_dir
from ui_components import fit_showcase
from ui_helpers import ImageLoaderThread
from window_parts.icons import light_icon


STYLE = """
QDialog#showcaseManager { background: %s; }
QLabel#count, QFrame#imageTile QLabel, QFrame#empty QLabel {
    color: %s; font: 600 14px "Segoe UI"; background: transparent;
}
QLabel#heading { color: white; font: bold 22px "Segoe UI"; }
QLabel#count { color: #dfccff; background: #37294e; padding: 3px 9px; border-radius: 6px; }
QLabel#subtitle, QLabel#hint { color: #bcbcc5; font: 13px "Segoe UI"; }
QFrame#imageTile { background: %s; border: 1px solid #39393e; border-radius: 10px; }
QFrame#imageTile:hover { border-color: #696970; }
QFrame#footer { border-top: 1px solid #343438; }
QWidget#empty { background: #1b1b1d; border-radius: 10px; }
QPushButton[showcaseAction="true"] {
    background: #404044; color: #fafafa; font: 600 13px "Segoe UI";
    border: 2px solid transparent; border-radius: 6px; min-height: 30px; padding: 0 7px;
}
QPushButton[showcaseAction="true"]:hover { background: #55555c; }
QPushButton#add { background: %s; min-height: 36px; padding: 0 14px; }
QPushButton#add:hover { background: #875bc9; }
QPushButton#add:disabled { background: #303034; color: #bcbcc5; }
QPushButton#delete { background: #50282e; color: #ffbdc1; }
QPushButton#delete:hover { background: #852731; color: white; }
QPushButton[showcaseAction="true"]:focus { border-color: %s; }
QPushButton[showcaseAction="true"]:pressed { border-color: white; }
QScrollArea#gallery QScrollBar:vertical { background: #191919; width: 10px; }
QScrollArea#gallery QScrollBar::handle:vertical { background: #626268; min-height: 24px; border-radius: 5px; }
QScrollArea#gallery QScrollBar::add-line:vertical, QScrollArea#gallery QScrollBar::sub-line:vertical { height: 0; }
""" % (BACKGROUND_COLOR.name(), TEXT_COLOR.name(), CARD_BACKGROUND.name(),
       PRIMARY_COLOR.name(), SECONDARY_COLOR.name())


class ImageManagerDialog(QDialog):
    imagesChanged = pyqtSignal()
    MAX_IMAGES = MAX_IMAGES_PER_MODEL
    SUPPORTED_FORMATS = {".png", ".jpg", ".jpeg"}
    PREVIEW_SIZE = QSize(180, 240)
    TILE_WIDTH = PREVIEW_SIZE.width() + 22
    GAP = 12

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
        self._columns = 0
        self.setObjectName("showcaseManager")
        self.setWindowTitle("Manage Showcase Images")
        self.setWindowFlag(Qt.WindowContextHelpButtonHint, False)
        self.setStyleSheet(STYLE)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 16)
        layout.setSpacing(16)
        layout.addLayout(self._make_header())
        layout.addWidget(self._make_gallery(), 1)
        layout.addWidget(self._make_empty_state(), 1)
        layout.addWidget(self._make_footer())
        self.reload_images()
        self._size_to_gallery()

    def _make_header(self):
        header = QHBoxLayout()
        heading = QVBoxLayout()
        heading.setSpacing(3)
        title_row = QHBoxLayout()
        title_row.setSpacing(10)
        title = QLabel("Showcase images")
        title.setObjectName("heading")
        title_row.addWidget(title)
        self.count_label = QLabel()
        self.count_label.setObjectName("count")
        title_row.addWidget(self.count_label, 0, Qt.AlignVCenter)
        title_row.addStretch()
        heading.addLayout(title_row)
        self.subtitle = QLabel()
        self.subtitle.setObjectName("subtitle")
        self.subtitle.setTextFormat(Qt.PlainText)
        self.subtitle.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.subtitle.setToolTip(self.model_name)
        self.subtitle.installEventFilter(self)
        heading.addWidget(self.subtitle)
        header.addLayout(heading, 1)
        self.upload_button = self._button("Add image", "upload.svg")
        self.upload_button.setObjectName("add")
        self.upload_button.clicked.connect(self.upload_image)
        header.addWidget(self.upload_button)
        return header

    def _make_gallery(self):
        self.scroll = QScrollArea()
        self.scroll.setObjectName("gallery")
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.viewport().setObjectName("showcaseViewport")
        self.scroll.viewport().setStyleSheet(
            f"#showcaseViewport {{ background-color: {BACKGROUND_COLOR.name()}; }}"
        )
        container = QWidget()
        container.setObjectName("showcaseGrid")
        container.setStyleSheet(
            f"#showcaseGrid {{ background-color: {BACKGROUND_COLOR.name()}; }}"
        )
        self.grid = QGridLayout(container)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setSpacing(self.GAP)
        self.grid.setAlignment(Qt.AlignTop | Qt.AlignHCenter)
        self.scroll.setWidget(container)
        self.scroll.viewport().installEventFilter(self)
        return self.scroll

    def _make_empty_state(self):
        self.empty = QFrame()
        self.empty.setObjectName("empty")
        empty_layout = QVBoxLayout(self.empty)
        empty_layout.setAlignment(Qt.AlignCenter)
        icon = QLabel()
        icon.setPixmap(light_icon("upload.svg", "#c4a4ff").pixmap(36, 36))
        empty_layout.addWidget(icon, 0, Qt.AlignHCenter)
        empty_layout.addWidget(QLabel("No showcase images yet"), 0, Qt.AlignHCenter)
        return self.empty

    def _make_footer(self):
        footer = QFrame()
        footer.setObjectName("footer")
        actions = QHBoxLayout(footer)
        actions.setContentsMargins(0, 14, 0, 0)
        self.hint = QLabel()
        self.hint.setObjectName("hint")
        self.hint.setWordWrap(True)
        actions.addWidget(self.hint, 1)
        close = self._button("Close")
        close.setMinimumWidth(90)
        close.clicked.connect(self.close)
        actions.addWidget(close)
        return footer

    def _size_to_gallery(self):
        available = self.screen().availableGeometry()
        columns = min(5, max(3, len(self._frames)))
        margins = self.layout().contentsMargins()
        padding = margins.left() + margins.right() + self.scroll.verticalScrollBar().sizeHint().width()
        width = min(columns * (self.TILE_WIDTH + self.GAP) - self.GAP + padding, available.width() - 48)
        if self._frames:
            self._arrange_tiles(width - padding)
            height = self.sizeHint().height() - self.scroll.sizeHint().height() + self.grid.sizeHint().height()
        else:
            height = 340
        self.resize(width, min(height, available.height() - 80))

    def eventFilter(self, watched, event):
        if event.type() == QEvent.Resize:
            if watched is self.subtitle:
                self.subtitle.setText(self.subtitle.fontMetrics().elidedText(
                    self.model_name, Qt.ElideRight, event.size().width()
                ))
            elif watched is self.scroll.viewport():
                self._arrange_tiles(event.size().width())
        return super().eventFilter(watched, event)

    def _arrange_tiles(self, width):
        columns = max(1, (width + self.GAP) // (self.TILE_WIDTH + self.GAP))
        if columns == self._columns:
            return
        self._columns = columns
        while self.grid.count():
            self.grid.takeAt(0)
        for index, frame in enumerate(self._frames.values()):
            self.grid.addWidget(frame, index // columns, index % columns)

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

    @staticmethod
    def _button(text, icon_name=None, color="#fafafa"):
        button = QPushButton(text)
        button.setProperty("showcaseAction", True)
        button.setAutoDefault(False)
        button.setCursor(Qt.PointingHandCursor)
        if icon_name:
            button.setIcon(light_icon(icon_name, color))
            button.setIconSize(QSize(16, 16))
        return button

    def _load_preview(self, image, label):
        path = image.get("local_path")
        source = path if path and os.path.isfile(path) else image.get("url")
        if not source:
            label.setText("Image unavailable")
            return
        pixmap = QPixmap(source) if os.path.isfile(source) else QPixmap()
        if not pixmap.isNull():
            label.setPixmap(fit_showcase(pixmap, label.size()))
            return
        label.setText("No preview")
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
            target.setPixmap(fit_showcase(pixmap, target.size()))
        else:
            target.setText("Image unavailable")

    def _make_image_tile(self, image):
        frame = QFrame(self.scroll.widget())
        frame.setObjectName("imageTile")
        frame.setFixedWidth(self.TILE_WIDTH)
        frame.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(9)
        name = f"Image {int(image.get('position', 0)) + 1}"
        preview = QLabel()
        preview.setAccessibleName(name)
        preview.setFixedSize(self.PREVIEW_SIZE)
        preview.setAlignment(Qt.AlignCenter)
        preview.setStyleSheet("background-color: #222225; color: #bcbcc5; border-radius: 5px;")
        self._load_preview(image, preview)
        layout.addWidget(preview, alignment=Qt.AlignCenter)
        layout.addWidget(QLabel(name))

        buttons = QHBoxLayout()
        buttons.setSpacing(6)
        edit_button = self._button("Replace", "edit.svg")
        edit_button.setAccessibleName(f"Replace {name}")
        edit_button.clicked.connect(lambda _checked=False, row=image, tile=frame: self.replace_image(row, tile))
        buttons.addWidget(edit_button, 1)
        delete_button = self._button("Delete", "trash.svg", "#ffbdc1")
        delete_button.setObjectName("delete")
        delete_button.setAccessibleName(f"Delete {name}")
        delete_button.clicked.connect(lambda _checked=False, row=image: self.delete_image(row))
        buttons.addWidget(delete_button)
        layout.addLayout(buttons)
        self._frames[image["id"]] = frame

    def reload_images(self):
        images = self.db_manager.get_version_images(self.version_id)
        was_empty = not self._frames
        # A rebuilt grid invalidates all pending callbacks to its old preview labels.
        self._preview_targets.clear()
        for frame in self._frames.values():
            frame.hide()
            frame.deleteLater()
        self._frames.clear()

        full = len(images) >= self.MAX_IMAGES
        self.count_label.setText(f"{len(images)} / {self.MAX_IMAGES}")
        self.upload_button.setEnabled(not full)
        self.upload_button.setToolTip("Image limit reached" if full else "Add a PNG or JPEG file")
        self.hint.setText("Image limit reached. Delete an image to add another."
                          if full else "PNG or JPEG  ·  Changes are saved immediately.")
        for image in images:
            self._make_image_tile(image)
        self._columns = 0
        self._arrange_tiles(self.scroll.viewport().width())
        self.empty.setVisible(not images)
        self.scroll.setVisible(bool(images))
        if was_empty and images and self.isVisible():
            self._size_to_gallery()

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
            if image_id is None:
                QTimer.singleShot(0, self._show_last_image)
        except Exception as error:
            self._log_error(f"Showcase image list could not be refreshed: {error}")
            QMessageBox.warning(self, "Image refresh failed", str(error))
        self.accepted_image_change()

    def _show_last_image(self):
        # Update the scroll range before jumping to a newly created row.
        self.scroll.widget().adjustSize()
        bar = self.scroll.verticalScrollBar()
        bar.setValue(bar.maximum())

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
