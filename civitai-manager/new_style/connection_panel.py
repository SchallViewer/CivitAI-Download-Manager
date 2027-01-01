"""Checkpoint and LoRA selection for the Connection gallery."""
import math
import sys
from pathlib import Path

from PyQt5.QtCore import QSignalBlocker, Qt, QUrl, pyqtSignal
from PyQt5.QtNetwork import QNetworkAccessManager, QNetworkRequest
from PyQt5.QtGui import QPixmap, QValidator
from PyQt5.QtWidgets import (
    QComboBox, QDoubleSpinBox, QFrame, QHBoxLayout, QLabel, QPushButton,
    QScrollArea, QSizePolicy, QSlider, QVBoxLayout, QWidget,
)

from window_parts.model_labels import model_type
from .connection_catalog import ConnectionCatalog, connection_kind
from .connection_controls import IgnoreWheel, NumberEditor
from .connection_sync import ConnectionSync
from .explorer_style import CONTROLS, light_icon


STYLE = CONTROLS + """
QWidget#resources {background: #18181a; border-right: 1px solid #38383b;}
QFrame#resource {background: #252529; border: 1px solid #39393f; border-radius: 7px;}
QLabel {font: 13px 'Segoe UI'; color: #babac5;}
QLabel#heading {font: 600 15px 'Segoe UI'; color: #fafafa;}
QLabel#name {font: 600 14px 'Segoe UI'; color: #cbaaff;}
QLabel#counter {background: #38383f; color: #eeeeef; padding: 2px 6px; border-radius: 4px;}
QLabel#thumbnail {background: #17171a; border-radius: 5px; color: #888899;}
QPushButton {min-height: 23px; padding: 0 6px; background: #3a304e; color: #d3baff;}
QPushButton#remove, QPushButton#enabled {background: transparent; border: none; padding: 0;}
QPushButton#remove:hover {background: #503238;}
QPushButton#enabled {text-align: left; color: #b2b2b9;}
QPushButton#enabled:checked {color: #71dfa7;}
QComboBox, QDoubleSpinBox, QSpinBox {color: #fafafa; background: #202024; border: 1px solid #505057;
    border-radius: 4px; padding: 2px 5px; min-height: 21px; font: 12px 'Segoe UI';}
QComboBox:disabled {color: #b9b9c4;}
QDoubleSpinBox:focus, QSpinBox:focus, QComboBox:focus {border-color: #b48afe;}
QPushButton#step {padding: 0; min-height: 23px; font: 16px 'Segoe UI';}
QPushButton#step:hover {background: #574176;}
QSlider::groove:horizontal {height: 5px; background: #48484f; border-radius: 2px;}
QSlider::sub-page:horizontal {background: #a57af0; border-radius: 2px;}
QSlider::handle:horizontal {width: 11px; margin: -5px 0; border-radius: 7px;
    border: 2px solid #a57af0; background: white;}
QScrollArea, QWidget#stack {background: transparent; border: none;}
"""


def model_key(model):
    return str(model.get("id") or model.get("model_id") or model.get("_db_id") or "")


def downloaded_versions(model):
    versions = model.get("modelVersions") or model.get("versions") or []
    names = {str(v.get("id") or v.get("version_id")): v.get("name") for v in versions}
    ids = dict.fromkeys(str(v) for v in model.get("_downloaded_versions", []) if v)
    return [(names.get(key) or f"Version {key}", key) for key in ids]


class VersionSelector(IgnoreWheel, QComboBox):
    pass


class StrengthSlider(IgnoreWheel, QSlider):
    pass


class StrengthValue(IgnoreWheel, QDoubleSpinBox):
    def __init__(self):
        super().__init__()
        # Qt rounds to this many decimal places even for programmatic updates.
        # Keep its maximum precision and format common values separately.
        self.setDecimals(323)
        self.setRange(-sys.float_info.max, sys.float_info.max)
        self.setFixedWidth(64)
        self.setSingleStep(0.05)
        self.setValue(1)
        self.setToolTip("Drag between −2 and 2, or type a finite strength and press Enter.")

    def validate(self, text, pos):
        try:
            valid = math.isfinite(float(text))
        except ValueError:
            valid = False
        return (QValidator.Acceptable if valid else QValidator.Intermediate), text, pos

    def valueFromText(self, text):
        return float(text)

    def setValue(self, value):
        # Qt's fixed-decimal setValue loses subnormal doubles. The text
        # conversion path preserves the same value as direct keyboard entry.
        if 0 < abs(value) < sys.float_info.min:
            self.lineEdit().setText(str(value))
            self.interpretText()
        else:
            super().setValue(value)

    def textFromValue(self, value):
        if abs(value) < 10000 and round(value, 2) == value:
            return f"{value:.2f}"
        return str(value)

    def stepBy(self, steps):
        # Only typed values may go beyond the normal range.
        current = self.value()
        value = round(current + steps * self.singleStep(), 10)
        lower, upper = min(-2, current), max(2, current)
        self.setValue(max(lower, min(upper, value)))


class Strength(QWidget):
    def __init__(self, title):
        super().__init__()
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(5)
        self.slider = StrengthSlider(Qt.Horizontal)
        self.slider.setRange(-200, 200)
        self.slider.setValue(100)
        self.slider.setAccessibleName(title + " strength")
        self.value = StrengthValue()
        self.value.setAccessibleName(title + " strength")
        self.slider.valueChanged.connect(lambda n: self.value.setValue(n / 100))
        self.value.valueChanged.connect(self._position_slider)
        label = QLabel(title)
        label.setMinimumWidth(42)
        layout.addWidget(label)
        layout.addWidget(self.slider, 1)
        layout.addWidget(NumberEditor(self.value, title + " strength"))

    def _position_slider(self, value):
        # Pin the thumb without writing its clamped value back to the field.
        with QSignalBlocker(self.slider):
            self.slider.setValue(round(max(-2, min(2, value)) * 100))


class ResourceRow(QFrame):
    changed = pyqtSignal()
    removed = pyqtSignal()

    def __init__(self, model, versions, is_lora, panel):
        super().__init__()
        self.setObjectName("resource")
        self.key = model_key(model)
        self.external = model.get("_external", False)
        self.remote_name = self.remote_version = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 9, 10, 9)
        layout.setSpacing(6)
        header = QHBoxLayout()
        layout.addLayout(header)
        self.panel = panel
        self.thumbnail = QLabel(objectName="thumbnail", alignment=Qt.AlignCenter)
        self.thumbnail.setFixedSize(56, 56)
        self._images = {
            str(v.get("id") or v.get("version_id")): v.get("images") or []
            for v in (model.get("modelVersions") or model.get("versions") or [])
        }
        # Gallery images can span versions. Only reuse them for a single download.
        if len(versions) == 1:
            key = versions[0][1]
            self._images[key] = [*(model.get("_images") or []), *self._images.get(key, [])]
        header.addWidget(self.thumbnail)
        info = QVBoxLayout()
        info.setSpacing(3)
        header.addLayout(info, 1)
        name = QLabel(objectName="name")
        name.setTextFormat(Qt.PlainText)
        name.ensurePolished()
        title = model.get("name") or "Untitled"
        name.setText(name.fontMetrics().elidedText(title, Qt.ElideRight, 184))
        name.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        name.setToolTip(title)
        info.addWidget(name)
        self.version = VersionSelector()
        self.version.setAccessibleName(title + " version")
        self.version.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        for label, key in versions:
            self.version.addItem(label, key)
            self.version.setItemData(self.version.count()-1, label, Qt.ToolTipRole)
        self.version.setEnabled(len(versions) > 1)
        self.version.currentTextChanged.connect(self.version.setToolTip)
        self.version.setToolTip(self.version.currentText())
        info.addWidget(self.version)
        self.version.currentIndexChanged.connect(self._update_thumbnail)
        self._update_thumbnail()
        self.remove = remove = QPushButton(objectName="remove")
        remove.setFixedSize(25, 26)
        remove.setIcon(light_icon("trash.svg", "#ff999f"))
        remove.setToolTip("Remove from selection")
        remove.setAccessibleName("Remove " + title)
        remove.clicked.connect(self.removed)
        header.addWidget(remove)
        if not is_lora:
            return

        actions = QHBoxLayout()
        self.enabled_button = QPushButton(objectName="enabled", checkable=True)
        self.enabled_button.setToolTip("Toggle this LoRA")
        actions.addWidget(self.enabled_button)
        actions.addStretch()
        self.up = QPushButton("↑")
        self.down = QPushButton("↓")
        for button, direction, label in ((self.up, -1, "Move up"), (self.down, 1, "Move down")):
            button.setFixedWidth(28)
            button.setToolTip(label)
            button.setAccessibleName(label)
            button.clicked.connect(lambda _, step=direction: panel.move(self, step))
            actions.addWidget(button)
        self.separate = QPushButton("Separate CLIP", checkable=True)
        actions.addWidget(self.separate)
        layout.addLayout(actions)
        self.model = Strength("Model")
        self.clip = Strength("CLIP")
        layout.addWidget(self.model)
        layout.addWidget(self.clip)
        self.clip.hide()
        self.model.value.valueChanged.connect(self._link_strength)
        self.separate.toggled.connect(self.clip.setVisible)
        self.separate.toggled.connect(self._link_strength)
        self.enabled_button.toggled.connect(self._toggle)
        self.enabled_button.setChecked(True)

    def _update_thumbnail(self):
        if self.external:
            self.thumbnail.setText("Local")
            return
        self.thumbnail.setText("No image")
        key = self.version.currentData()
        sources = self.panel.db.get_version_images(int(key) if key.isdecimal() else key) or []
        for image in [*sources, *self._images.get(key, [])]:
            if isinstance(image, dict):
                source = image.get("local_path")
                if not source or not Path(source).is_file():
                    source = image.get("url") or image.get("thumbnail")
            else:
                source = image
            if not source:
                continue
            url = QUrl(str(source))
            if url.path().lower().endswith((".mp4", ".webm", ".mov", ".mkv", ".avi")):
                continue
            if url.scheme() in ("http", "https"):
                reply = self.panel.network.get(QNetworkRequest(url))
                reply.setProperty("version", key)
                reply.finished.connect(self._thumbnail_ready)
                reply.finished.connect(reply.deleteLater)
                return
            if self._set_thumbnail(QPixmap(str(source))):
                return

    def _thumbnail_ready(self):
        reply = self.sender()
        if reply.property("version") != self.version.currentData() or reply.error():
            return
        pix = QPixmap()
        if pix.loadFromData(reply.readAll()):
            self._set_thumbnail(pix)

    def _set_thumbnail(self, pix):
        if pix.isNull():
            return False
        pix = pix.scaled(56, 56, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
        self.thumbnail.setPixmap(pix.copy((pix.width() - 56) // 2, (pix.height() - 56) // 2, 56, 56))
        return True

    def _link_strength(self):
        if not self.separate.isChecked():
            self.clip.value.setValue(self.model.value.value())

    def _toggle(self, active):
        self.enabled_button.setText("●  Active" if active else "○  Bypassed")
        self.model.setEnabled(active)
        self.clip.setEnabled(active)
        self.separate.setEnabled(active)
        self.changed.emit()


class ConnectionPanel(QWidget):
    selection_changed = pyqtSignal()
    version_changed = pyqtSignal()
    browse = pyqtSignal(str)

    def __init__(self, db):
        super().__init__()
        self.db = db
        self.network = QNetworkAccessManager(self)
        self.setObjectName("resources")
        self.setAttribute(Qt.WA_StyledBackground)
        self.setFixedWidth(350)
        self.setStyleSheet(STYLE)
        self.checkpoint = None
        self.loras = {}
        self.catalog = ConnectionCatalog(db)
        self._applying = False
        self._active_keys = set()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 15, 12, 10)
        layout.setSpacing(10)
        title = QLabel("Active models")
        title.setStyleSheet("font: bold 20px 'Segoe UI'; color: #fafafa;")
        layout.addWidget(title)
        self.sync = ConnectionSync(self)
        layout.addWidget(self.sync)

        self.checkpoint_layout = QVBoxLayout()
        self.choose = QPushButton("Choose")
        self.choose.clicked.connect(lambda: self.browse.emit("Checkpoint"))
        heading = QHBoxLayout()
        heading.addWidget(QLabel("Checkpoint", objectName="heading"))
        heading.addStretch()
        heading.addWidget(self.choose)
        layout.addLayout(heading)
        self.empty_checkpoint = QLabel("Click the square on a checkpoint card.")
        self.checkpoint_layout.addWidget(self.empty_checkpoint)
        layout.addLayout(self.checkpoint_layout)

        stack_header = QHBoxLayout()
        self.count = QLabel(objectName="counter")
        self.add = add = QPushButton("Add")
        add.setIcon(light_icon("add_plus_icon.svg", "#d3baff"))
        add.clicked.connect(lambda: self.browse.emit("LoRA"))
        stack_header.addWidget(QLabel("LoRA stack", objectName="heading"))
        stack_header.addWidget(self.count)
        stack_header.addStretch()
        stack_header.addWidget(add)
        layout.addLayout(stack_header)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        stack = QWidget(objectName="stack")
        self.rows = QVBoxLayout(stack)
        self.rows.setContentsMargins(0, 0, 4, 0)
        self.rows.setSpacing(8)
        self.rows.setAlignment(Qt.AlignTop)
        self.empty_stack = QLabel("Click the square on a LoRA card to add it here.")
        self.empty_stack.setWordWrap(True)
        self.rows.addWidget(self.empty_stack)
        self.scroll.setWidget(stack)
        layout.addWidget(self.scroll, 1)
        self._refresh()

    def _refresh(self):
        self.choose.setText("Swap" if self.checkpoint else "Choose")
        self.empty_checkpoint.setVisible(self.checkpoint is None)
        self.empty_stack.setVisible(not self.loras)
        active = sum(row.enabled_button.isChecked() for row in self.loras.values())
        self.count.setText(f"{active}/{len(self.loras)} active")
        for i, row in enumerate(self.loras.values()):
            row.up.setEnabled(i > 0)
            row.down.setEnabled(i < len(self.loras) - 1)
        # A strength edit does not require resorting the entire gallery.
        keys = {row.key for row in self.loras.values() if row.enabled_button.isChecked()}
        if self.checkpoint:
            keys.add(self.checkpoint.key)
            self.checkpoint.remove.setVisible(not self.sync.has_target("checkpoint"))
        if keys != self._active_keys:
            self._active_keys = keys
            self.selection_changed.emit()

    def is_active(self, model):
        return model_key(model) in self._active_keys

    def unselect(self, model):
        key = model_key(model)
        if self.checkpoint and self.checkpoint.key == key:
            self._remove(self.checkpoint)
        else:
            for row in self.loras.values():
                if row.key == key and row.enabled_button.isChecked():
                    self._remove(row)
                    break

    def _remove(self, row):
        checkpoint = row is self.checkpoint
        if checkpoint:
            if self.sync.has_target("checkpoint"):
                self.sync.show_status("Choose another checkpoint to replace this one.", "warning")
                return
            self.checkpoint_layout.removeWidget(row)
            self.checkpoint = None
        else:
            self.rows.removeWidget(row)
            del self.loras[row.slot]
        row.hide()
        row.deleteLater()
        self._refresh()
        self.sync.edited("checkpoint" if checkpoint else "loras")

    def move(self, row, offset):
        items = list(self.loras.items())
        index = list(self.loras).index(row.slot)
        target = index + offset
        if 0 <= target < len(items):
            items.insert(target, items.pop(index))
            self.loras = dict(items)
            self.rows.insertWidget(target + 1, row)
            self._refresh()
            self.sync.edited("loras")

    def _make_row(self, model, versions, is_lora):
        row = ResourceRow(model, versions, is_lora, self)
        row.removed.connect(lambda: self._remove(row))
        kind = "loras" if is_lora else "checkpoint"
        row.version.currentIndexChanged.connect(lambda: self._edit(kind))
        row.version.currentIndexChanged.connect(lambda: self.version_changed.emit())
        if is_lora:
            row.changed.connect(lambda: self._edit(kind, refresh=True))
            row.model.value.valueChanged.connect(lambda: self._edit(kind))
            row.clip.value.valueChanged.connect(lambda: self._edit(kind))
        return row

    def _edit(self, kind, refresh=False):
        if not self._applying:
            if refresh:
                self._refresh()
            self.sync.edited(kind)

    def _insert(self, row):
        # A workflow can contain the same LoRA more than once.
        row.slot = row.key
        index = 1
        while row.slot in self.loras:
            index += 1
            row.slot = f"{row.key}#{index}"
        self.loras[row.slot] = row
        self.rows.addWidget(row)

    def snapshot(self, kind):
        if kind == "checkpoint":
            return self.catalog.filename(self.checkpoint) if self.checkpoint else None
        return [dict(name=self.catalog.filename(row), enabled=row.enabled_button.isChecked(),
                     model=row.model.value.value(), clip=row.clip.value.value())
                for row in self.loras.values()]

    def _workflow_row(self, name, is_lora, existing):
        model, version = self.catalog.resolve(name, "lora" if is_lora else "checkpoint")
        if existing and existing.key == model_key(model) and existing.version.findData(version) >= 0:
            row = existing
        else:
            row = self._make_row(model, downloaded_versions(model), is_lora)
        row.version.setCurrentIndex(row.version.findData(version))
        row.remote_name, row.remote_version = name, version
        return row

    def apply_workflow(self, changes):
        """Apply the changed targets once. Never echo widget signals to the socket."""
        self._applying = True
        try:
            if "checkpoint" in changes:
                old = self.checkpoint
                row = self._workflow_row(changes["checkpoint"], False, old)
                if row is not old:
                    if old:
                        old.hide()
                        old.deleteLater()
                    self.checkpoint = row
                    self.checkpoint_layout.addWidget(row)
            if "loras" in changes:
                previous = list(self.loras.values())
                self.loras = {}
                for i, data in enumerate(changes["loras"]):
                    old = previous[i] if i < len(previous) else None
                    row = self._workflow_row(data["name"], True, old)
                    if data["model"] != data["clip"]:
                        row.separate.setChecked(True)
                    row.model.value.setValue(data["model"])
                    row.clip.value.setValue(data["clip"])
                    row.enabled_button.setChecked(data["enabled"])
                    self._insert(row)
                kept = set(self.loras.values())
                for old in previous:
                    if old not in kept:
                        old.hide()
                        old.deleteLater()
            self._refresh()
        finally:
            self._applying = False

    def select(self, model):
        kind = connection_kind(model_type(model))
        if not kind:
            return "Connection supports checkpoints and LoRAs, including DoRA, LoCon and LyCORIS."
        key = model_key(model)
        versions = downloaded_versions(model)
        if not key or not versions:
            return "No downloaded version found for this model."
        existing = next((r for r in self.loras.values() if r.key == key), None)
        if existing:
            existing.enabled_button.setChecked(True)
            self.scroll.ensureWidgetVisible(existing)
            existing.version.setFocus()
            return "Already in the stack. Choose a version in the left panel."
        is_lora = kind == "lora"
        if not is_lora and self.checkpoint and self.checkpoint.key == key:
            self.checkpoint.version.setFocus()
            return "Choose a checkpoint version in the left panel."
        row = self._make_row(model, versions, is_lora)
        if is_lora:
            self._insert(row)
        else:
            if self.checkpoint:
                self.checkpoint.hide()
                self.checkpoint.deleteLater()
            self.checkpoint = row
            self.checkpoint_layout.addWidget(row)
        self._refresh()
        self.sync.edited("loras" if is_lora else "checkpoint")
        if is_lora:
            row.show()
            self.rows.activate()
            self.scroll.ensureWidgetVisible(row)
        return f"Selected {model.get('name') or 'model'} in the local stack."
