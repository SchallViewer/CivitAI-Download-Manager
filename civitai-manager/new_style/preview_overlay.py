"""The Connection gallery keeps its layout while this inspector floats above it."""

from PyQt5.QtCore import QEvent, QSignalBlocker, QSize, Qt
from PyQt5.QtGui import QIcon, QTransform
from PyQt5.QtWidgets import QFrame, QLabel, QHBoxLayout, QSizePolicy, QToolButton, QVBoxLayout

from .connection_panel import VersionSelector, model_key
from .explorer_style import light_icon
from .model_preview import ModelPreview
from .prompt_words import toggle_trigger


class PreviewOverlay(QFrame):
    def __init__(self, window):
        super().__init__(window.scroll_area)
        self.host = window
        self.panel = window.connection_panel
        self.sync = self.panel.sync
        self._choices = None
        self._manual = None
        self.setObjectName("modelPreview")
        self.setStyleSheet("""
            QFrame#modelPreview { background: #19191c; border: 1px solid #4a4457; border-radius: 10px; }
            QLabel#previewTitle { color: #fafafa; font: 600 17px 'Segoe UI'; }
            QComboBox#encoder { background: #2c2935; border: 1px solid #56466e;
                min-height: 28px; padding: 0 6px; font: 13px 'Segoe UI'; }
        """)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(5, 12, 5, 6)
        heading = QHBoxLayout()
        heading.setContentsMargins(9, 0, 9, 0)
        heading.addWidget(QLabel("Model Preview", objectName="previewTitle"))
        layout.addLayout(heading)
        target = QHBoxLayout()
        target.setContentsMargins(9, 0, 9, 0)
        target.addWidget(QLabel("Prompt"))
        self.encoder = VersionSelector(objectName="encoder")
        self.encoder.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.encoder.setAccessibleName("CLIP text encoder")
        self.encoder.currentIndexChanged.connect(self._choose)
        target.addWidget(self.encoder, 1)
        layout.addLayout(target)

        self.preview = ModelPreview(window)
        layout.addWidget(self.preview, 1)
        self.preview.add_requested.connect(window.show_downloaded_model_details)
        self.preview.trigger_requested.connect(self._toggle_trigger)
        self.sync.prompts_changed.connect(self._refresh)
        self.sync.prompt_error.connect(lambda message: window.status_bar.showMessage(message, 6000))
        self.panel.selection_changed.connect(self._refresh)
        self.panel.version_changed.connect(self._refresh)

        # The bubble is a sibling, so it remains clickable when the inspector is hidden.
        self.bubble = QToolButton(window.scroll_area)
        self.bubble.setFixedSize(36, 36)
        self.bubble.setIconSize(QSize(17, 17))
        self.bubble.setCursor(Qt.PointingHandCursor)
        self.bubble.setStyleSheet("""
            QToolButton { background: #6646a2; border: 1px solid #ae8ce8; border-radius: 18px; }
            QToolButton:hover { background: #835bca; }
        """)
        self.bubble.clicked.connect(lambda: self._expand(self.isHidden()))
        self.dismiss()
        window.scroll_area.installEventFilter(self)

    def eventFilter(self, watched, event):
        if event.type() in (QEvent.Resize, QEvent.Show):
            self._place()
        return super().eventFilter(watched, event)

    def _place(self):
        area = self.host.scroll_area
        edge = area.width() - area.verticalScrollBar().width() - 5
        width = min(412, max(0, edge - 40))
        self.setGeometry(edge - width, 3, width, max(0, area.height() - 6))
        x = edge - self.bubble.width() if self.isHidden() else self.x() - 22
        self.bubble.move(x, (area.height() - self.bubble.height()) // 2)

    def dismiss(self):
        self.hide()
        self.bubble.hide()

    def _expand(self, expanded):
        self.setVisible(expanded)
        if expanded:
            self.raise_()
            self._refresh()
        arrow = light_icon("head_arrow.svg").pixmap(24, 24)
        if expanded:
            arrow = arrow.transformed(QTransform().rotate(180))
        self.bubble.setIcon(QIcon(arrow))
        label = "Hide Model Preview" if expanded else "Show Model Preview"
        self.bubble.setAccessibleName(label)
        self.bubble.setToolTip(label)
        self._place()
        self.bubble.show()
        self.bubble.raise_()

    def _active_version(self, model):
        key = model_key(model)
        for row in [self.panel.checkpoint, *self.panel.loras.values()]:
            if row and row.key == key:
                return row.version.currentData()
        return None

    def open_model(self, model):
        self.preview.show_model(model, self._active_version(model))
        self._expand(True)

    def _refresh(self):
        if self.isHidden():
            return
        model = self.preview.model
        version = self._active_version(model)
        if version and version != self.preview.version_id:
            self.preview.show_model(model, version)
        items = (self.sync.state or {}).get("prompts", [])
        choices = [(p["id"], p["polarity"], p["title"]) for p in items]
        if choices != self._choices:
            self._choices = choices
            confirmed = [key for key, role, _ in choices if role == "positive"]
            if self._manual not in [key for key, _, _ in choices]:
                self._manual = None
            selected = self._manual or (confirmed[0] if len(confirmed) == 1 else None)
            with QSignalBlocker(self.encoder):
                self.encoder.clear()
                if not selected:
                    self.encoder.addItem("Choose an encoder…" if choices else "No encoder connected", None)
                for key, role, title in choices:
                    label = "Positive" if role == "positive" else "Unconfirmed"
                    self.encoder.addItem(f"{label} · {title}", key)
                self.encoder.setCurrentIndex(max(0, self.encoder.findData(selected)))
                self.encoder.setEnabled(bool(choices))
        self._highlight()

    def _choose(self):
        self._manual = self.encoder.currentData()
        self._highlight()

    def _target(self):
        prompts = (self.sync.state or {}).get("prompts", [])
        return next((p for p in prompts if p["id"] == self.encoder.currentData()), None)

    def _highlight(self):
        self.encoder.setToolTip(self.encoder.currentText())
        target = self._target()
        if target:
            self.preview.set_prompt(target["text"], True)
        elif not self.sync.state:
            self.preview.set_prompt("", False, "Connect to ComfyUI to use trigger words.")
        elif self._choices:
            self.preview.set_prompt("", False, "Choose the positive prompt above to use trigger words.")
        else:
            self.preview.set_prompt("", False, "Connect CLIP Text Encode to the stacker's CLIP output.")

    def _toggle_trigger(self, word):
        target = self._target()
        if target:
            self.sync.send_prompt(target["id"], toggle_trigger(target["text"], word))
