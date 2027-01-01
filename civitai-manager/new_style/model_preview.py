"""Read-only model details for the Connection gallery."""

from pathlib import Path

from PyQt5.QtCore import QProcess, QSize, Qt, QUrl, pyqtSignal
from PyQt5.QtGui import QDesktopServices, QPixmap, QTextDocumentFragment
from PyQt5.QtNetwork import QNetworkAccessManager, QNetworkRequest
from PyQt5.QtWidgets import (
    QHBoxLayout, QLabel, QPushButton, QScrollArea, QSizePolicy, QVBoxLayout, QWidget,
)

from ui_components import fit_showcase
from window_parts.model_labels import model_type
from .connection_catalog import connection_kind
from .connection_panel import downloaded_versions
from .explorer_style import CONTROLS, light_icon, style_button
from .prompt_words import trigger_used


STYLE = CONTROLS + """
QWidget#previewContent, QScrollArea {background: #19191c;}
QLabel {color: #d0d0d9; font: 13px 'Segoe UI';}
QLabel#name {color: white; font: bold 19px 'Segoe UI';}
QLabel#heading {color: #fafafa; font: 600 14px 'Segoe UI'; padding-top: 4px;}
QLabel#muted {color: #b9b9c4; font: 12px 'Segoe UI';}
QLabel#showcase {background: #101012; border-radius: 8px;}
QPushButton {min-height: 27px; padding: 0 7px;}
QPushButton#word {background: #333338; color: #eee; border: 1px solid #52525b;}
QPushButton#word:hover {border-color: #c8a6ff;}
QPushButton#word:disabled {color: #aaaab3;}
QPushButton#word:checked {background: #7042bb; border-color: #9868e6; color: white;}
"""


def _label(role=""):
    label = QLabel(objectName=role)
    label.setTextFormat(Qt.PlainText)
    label.setWordWrap(True)
    label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
    return label


class TriggerButtons(QWidget):
    """Arrange variable-width phrases without changing the gallery's minimum width."""

    requested = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        self.buttons = []

    def set_words(self, words):
        for button in self.buttons:
            button.hide()
            button.deleteLater()
        self.buttons = []
        for word in dict.fromkeys(w.strip() for w in words if isinstance(w, str) and w.strip()):
            button = QPushButton(self, objectName="word", checkable=True)
            button.setAccessibleName(word)
            button.setToolTip(word)
            button.setCursor(Qt.PointingHandCursor)
            button.clicked.connect(lambda _, text=word: self.requested.emit(text))
            button.show()
            self.buttons.append(button)
        self._wrap()
        self.setVisible(bool(self.buttons))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._wrap()

    def _wrap(self):
        x = y = height = 0
        for button in self.buttons:
            word = button.accessibleName()
            metrics = button.fontMetrics()
            width = min(self.width(), metrics.horizontalAdvance(word) + 22)
            if x and x + width > self.width():
                y += height + 6
                x = 0
            button.setText(metrics.elidedText(word, Qt.ElideRight, width - 18).replace("&", "&&"))
            height = button.sizeHint().height()
            button.setGeometry(x, y, width, height)
            x += width + 6
        self.setFixedHeight(y + height)


class ModelPreview(QScrollArea):
    trigger_requested = pyqtSignal(str)
    add_requested = pyqtSignal(dict)

    def __init__(self, window):
        super().__init__(window)
        self.host = window
        self.model = {}
        self.version_id = None
        self._prompt = ("", False, "")
        self._reply = None
        self._network = QNetworkAccessManager(self)
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setStyleSheet(STYLE)
        content = QWidget(objectName="previewContent")
        self.setWidget(content)
        layout = QVBoxLayout(content)
        layout.setContentsMargins(14, 10, 14, 16)
        layout.setSpacing(8)
        self.name = _label("name")
        self.name.setText("Select a model to preview")
        layout.addWidget(self.name)
        self.details = QWidget()
        layout.addWidget(self.details)
        layout.addStretch()
        self.details.hide()
        body = QVBoxLayout(self.details)
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(9)
        self.version = _label("muted")
        body.addWidget(self.version)
        self.image = _label("showcase")
        self.image.setAlignment(Qt.AlignCenter)
        body.addWidget(self.image)

        navigation = QHBoxLayout()
        self.previous = style_button(QPushButton("◀"), "icon")
        self.previous.setAccessibleName("Previous image")
        self.next = style_button(QPushButton("▶"), "icon")
        self.next.setAccessibleName("Next image")
        self.index = QLabel(alignment=Qt.AlignCenter)
        self.previous.clicked.connect(lambda: self._show_image(self._position - 1))
        self.next.clicked.connect(lambda: self._show_image(self._position + 1))
        navigation.addWidget(self.previous)
        navigation.addWidget(self.index, 1)
        navigation.addWidget(self.next)
        body.addLayout(navigation)

        links = QHBoxLayout()
        self.open_site = QPushButton("Open on CivitAI")
        self.open_site.setIcon(light_icon("external_link.svg"))
        self.open_site.clicked.connect(self._open_site)
        self.folder = QPushButton("Show in Folder")
        self.folder.clicked.connect(self._show_folder)
        links.addWidget(self.open_site)
        links.addWidget(self.folder)
        body.addLayout(links)
        self.add = style_button(QPushButton(), "primary")
        self.add.clicked.connect(lambda: self.add_requested.emit(self.model))
        body.addWidget(self.add)
        self.words = TriggerButtons()
        self.words.requested.connect(self._request)
        self.message = _label("muted")
        self.tags = _label()
        self.description = _label()
        self.description.setTextInteractionFlags(Qt.TextSelectableByMouse)
        for title, field in (("Trigger words", self.words), ("Tags", self.tags),
                             ("Description", self.description)):
            header = _label("heading")
            header.setText(title)
            body.addWidget(header)
            body.addWidget(field)
            if field is self.words:
                body.addWidget(self.message)

    @property
    def triggers(self):
        return self.words.buttons

    def show_model(self, model, version_id=None):
        self._model_id = model.get("id") or model.get("model_id")
        versions = {key: label for label, key in downloaded_versions(model)}
        self.version_id = str(version_id) if str(version_id) in versions else next(iter(versions), None)
        db = self.host.db_manager
        key = int(self.version_id) if self.version_id and self.version_id.isdecimal() else self.version_id

        # The gallery normally supplies normalized data. A partial card can be
        # filled from its local record without changing the library selection.
        records = model.get("modelVersions") or model.get("versions") or []
        version = next((v for v in records if str(v.get("id") or v.get("version_id")) == self.version_id), {})
        if key and self._model_id and ("trainedWords" not in version or "tags" not in model
                                       or "description" not in model):
            record = db.find_downloaded_model(self._model_id, key)
            if isinstance(record, dict):
                model = {**(record.get("metadata") or {}), **model}
                version = {**(record.get("version_metadata") or {}), **version}
        self.model = model
        self.name.setText(model.get("name") or "Untitled")
        self.version.setText(version.get("name") or versions.get(self.version_id, ""))
        self.words.set_words(version.get("trainedWords") or [])
        self.set_prompt(*self._prompt)
        self.tags.setText("  ·  ".join(tag for tag in model.get("tags") or [] if isinstance(tag, str)) or "No tags")
        description = model.get("description") or version.get("description") or ""
        if "<" in description:
            description = QTextDocumentFragment.fromHtml(description).toPlainText()
        self.description.setText(description.strip() or "No description available.")

        kind = connection_kind(model_type(model))
        self.add.setVisible(bool(kind))
        self.add.setEnabled(bool(key))
        self.add.setText("Use checkpoint" if kind == "checkpoint" else "Add to LoRA stack")
        self.open_site.setEnabled(str(self._model_id).isdecimal())
        info = db.get_downloaded_file_info(self._model_id, key) if key else None
        path = (info.get("file_path") or info.get("original_file_name")) if isinstance(info, dict) else None
        self._path = self.host._resolve_downloaded_file_path(path)
        self.folder.setEnabled(bool(self._path and Path(self._path).is_file()))
        self.folder.setToolTip(self._path or "No downloaded file found")
        images = (db.get_version_images(key) if key else []) or version.get("images") or []
        if not images and len(versions) == 1:
            images = model.get("_images") or []
        self._images = list(dict.fromkeys(filter(None, map(self._image_source, images))))
        self._show_image(0)
        self.details.show()
        self.verticalScrollBar().setValue(0)

    def set_prompt(self, text, writable, message=""):
        self._prompt = (text, writable, message)
        for button in self.triggers:
            used = trigger_used(text, button.accessibleName())
            button.setChecked(used)
            button.setEnabled(writable)
        self.message.setText(message if self.triggers else "No trigger words for this version.")
        self.message.setVisible(bool(self.message.text()))

    def _request(self, word):
        # The acknowledged prompt owns the highlight, including after rejected edits.
        self.set_prompt(*self._prompt)
        self.trigger_requested.emit(word)

    def _open_site(self):
        QDesktopServices.openUrl(QUrl(f"https://civitai.red/models/{self._model_id}"))

    def _show_folder(self):
        if self._path and Path(self._path).is_file():
            QProcess.startDetached("explorer.exe", ["/select,", str(Path(self._path))])

    @staticmethod
    def _image_source(image):
        if isinstance(image, dict):
            path = image.get("local_path") or image.get("localPath")
            image = path if path and Path(path).is_file() else image.get("url") or image.get("thumbnail")
        if image and not QUrl(str(image)).path().lower().endswith((".mp4", ".webm", ".mov", ".avi", ".mkv")):
            return str(image)
        return None

    def _show_image(self, position):
        if self._reply:
            self._reply.abort()
            self._reply = None
        count = len(self._images)
        self._position = max(0, min(position, count - 1))
        for control in (self.previous, self.index, self.next):
            control.setVisible(count > 1)
        self.index.setText(f"{self._position + 1} / {count}")
        self.previous.setEnabled(self._position > 0)
        self.next.setEnabled(self._position < count - 1)
        self.image.setFixedHeight(240 if count else 58)
        self.image.setText("No showcase images")
        if count:
            source = self._images[self._position]
            url = QUrl(source)
            if url.scheme() in ("http", "https"):
                self.image.setText("Loading image…")
                self._reply = self._network.get(QNetworkRequest(url))
                self._reply.finished.connect(self._image_ready)
                self._reply.finished.connect(self._reply.deleteLater)
            else:
                self._set_image(QPixmap(source))

    def _image_ready(self):
        reply = self.sender()
        if reply is self._reply:
            self._reply = None
            pixmap = QPixmap()
            if not reply.error():
                pixmap.loadFromData(reply.readAll())
            self._set_image(pixmap)

    def _set_image(self, pixmap):
        if pixmap.isNull():
            self.image.setText("Image unavailable")
        else:
            self.image.setPixmap(fit_showcase(pixmap, QSize(300, 240)))
