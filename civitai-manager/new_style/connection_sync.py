"""Local, opt-in synchronization of Manager's selection with the active ComfyUI workflow."""

import json
import math
from uuid import uuid4

from PyQt5.QtCore import QTimer, QUrl, Qt, pyqtSignal
from PyQt5.QtNetwork import QAbstractSocket, QNetworkProxy
from PyQt5.QtWebSockets import QWebSocket
from PyQt5.QtWidgets import (
    QHBoxLayout, QLabel, QPushButton, QSizePolicy, QVBoxLayout, QWidget,
)

from .connection_controls import NumberEditor, PortValue


TARGETS = ("checkpoint", "loras")
LIMIT = 1024 * 1024


def valid_strength(value, state):
    if type(value) not in (float, int):
        return False
    try:
        return math.isfinite(value) and (state.get("manualStrengths") is True or -2 <= value <= 2)
    except OverflowError:
        return False


def valid_state(state):
    def filename(value):
        return isinstance(value, str) and bool(value.strip("/\\ "))

    if not isinstance(state.get("rev"), str) or not state["rev"]:
        return False
    if "checkpoint" not in state or "loras" not in state:
        return False
    if state["checkpoint"] is not None and not filename(state["checkpoint"]):
        return False
    prompts = state.get("prompts", [])
    if not isinstance(prompts, list) or not all(
        isinstance(item, dict) and item.get("polarity") in ("positive", "unknown")
        and all(isinstance(item.get(k), str) for k in ("id", "title", "text"))
        for item in prompts
    ):
        return False
    rows = state["loras"]
    return rows is None or isinstance(rows, list) and all(
        isinstance(row, dict) and filename(row.get("name")) and isinstance(row.get("enabled"), bool)
        and all(valid_strength(row.get(k), state) for k in ("model", "clip"))
        for row in rows
    )


class ConnectionSync(QWidget):
    """One pending write at a time. Changes during a write wait for its acknowledged revision."""

    prompts_changed = pyqtSignal()
    prompt_error = pyqtSignal(str)

    def __init__(self, panel):
        super().__init__(panel)
        self.panel = panel
        self.state = None
        self.dirty = set()
        self.pending = None
        self.conflict = ""
        self.delay = 1
        self._build_controls()
        self.socket = QWebSocket(parent=self)
        self.socket.setProxy(QNetworkProxy(QNetworkProxy.NoProxy))
        self.socket.setMaxAllowedIncomingMessageSize(LIMIT)
        self.socket.textMessageReceived.connect(self.receive)
        self.socket.disconnected.connect(self._lost)
        self.socket.error.connect(self._lost)
        self.retry = QTimer(self, singleShot=True)
        self.retry.timeout.connect(self._open)
        self.debounce = QTimer(self, singleShot=True, interval=100)
        self.debounce.timeout.connect(self.flush)
        self.timeout = QTimer(self, singleShot=True, interval=8000)
        self.timeout.timeout.connect(lambda: self._lost("No response from ComfyUI"))

    def _build_controls(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        line = QHBoxLayout()
        line.addWidget(QLabel("ComfyUI port"))
        self.port = PortValue()
        self.port_editor = NumberEditor(self.port, "ComfyUI port")
        line.addWidget(self.port_editor)
        line.addStretch()
        self.toggle = QPushButton("Connect", checkable=True)
        self.toggle.toggled.connect(self._toggle)
        line.addWidget(self.toggle)
        layout.addLayout(line)
        self.status = QLabel()
        self.status.setTextFormat(Qt.PlainText)
        self.status.setWordWrap(True)
        self.status.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.status.setMaximumHeight(60)
        layout.addWidget(self.status)
        self.resolve = QWidget()
        buttons = QHBoxLayout(self.resolve)
        buttons.setContentsMargins(0, 0, 0, 0)
        self.pull = QPushButton("Use workflow")
        self.push = QPushButton("Send local")
        self.pull.clicked.connect(self.use_workflow)
        self.push.clicked.connect(self.send_local)
        buttons.addWidget(self.pull)
        buttons.addWidget(self.push)
        layout.addWidget(self.resolve)
        self.resolve.hide()
        self.show_status("Disconnected · Local changes only")

    def show_status(self, message, level="normal"):
        color = {"normal": "#babac5", "warning": "#ffcb80", "good": "#71dfa7"}[level]
        self.status.setStyleSheet(f"color: {color};")
        self.status.setText(message)
        self.status.setToolTip(message)

    def _toggle(self, connect):
        self.port_editor.setEnabled(not connect)
        self.toggle.setText("Disconnect" if connect else "Connect")
        if connect:
            self.delay = 1
            self.panel.catalog.reload()
            self._open()
        else:
            self.retry.stop()
            self._reset()
            self.socket.abort()
            self.show_status("Disconnected · Local changes only")

    def _open(self):
        self.show_status("Connecting to local ComfyUI…")
        self.timeout.start()
        self.socket.open(QUrl(f"ws://127.0.0.1:{self.port.value()}/civitai-manager/sync?role=manager"))

    def _reset(self):
        self.timeout.stop()
        self.debounce.stop()
        self.state = None
        if self.pending:
            self.dirty.update(self.pending[1])
            self.pending = None
        self.conflict = ""
        self.prompts_changed.emit()
        self.resolve.hide()
        if self.panel.checkpoint:
            self.panel.checkpoint.remove.show()

    def _lost(self, reason=None):
        if not self.toggle.isChecked() or self.retry.isActive():
            return
        self._reset()
        message = reason if isinstance(reason, str) else self.socket.errorString()
        self.show_status(f"Disconnected · {message} · Retrying in {self.delay}s", "warning")
        self.retry.start(self.delay * 1000)
        self.delay = min(self.delay * 2, 15)
        self.socket.abort()

    def has_target(self, kind):
        return self.state is not None and self.state[kind] is not None

    def edited(self, kind):
        if kind == "checkpoint" and self.panel.checkpoint is None:
            self.dirty.discard(kind)
            return
        self.dirty.add(kind)
        if self.has_target(kind) and not self.conflict:
            self.debounce.start()
        elif self.state and not self.conflict:
            self.show_status(f"Local only · No unique {kind} target in ComfyUI.", "warning")

    def flush(self):
        if not self.state or self.conflict or self.pending:
            return
        changes = {}
        try:
            for kind in self.dirty.copy():
                if self.has_target(kind):
                    value = self.panel.snapshot(kind)
                    if kind == "loras" and any(not valid_strength(row[k], self.state)
                                               for row in value for k in ("model", "clip")):
                        raise ValueError("Update the ComfyUI node for strengths outside −2 to 2.")
                    if value == self.state[kind]:
                        self.dirty.discard(kind)
                    elif value is not None:
                        changes[kind] = value
        except ValueError as error:
            self._conflict(str(error))
            return
        if not changes:
            self._report()
            return
        self._send(changes)

    def send_prompt(self, target_id, text):
        if not self.state or self.pending or self.conflict:
            self.prompt_error.emit("Wait for the current selection to sync, then try again.")
            return
        if not any(item["id"] == target_id for item in self.state.get("prompts", [])):
            self.prompt_error.emit("Select a connected CLIP text encoder.")
            return
        self._send({"prompt": {"id": target_id, "text": text}})

    def _send(self, changes):
        key = uuid4().hex
        message = json.dumps(dict(v=1, type="set", id=key, base=self.state["rev"], **changes))
        if len(message) > LIMIT:
            if "prompt" in changes:
                self.prompt_error.emit("Prompt is too long to send.")
            else:
                self._conflict("Selection too large to send. Remove some LoRAs.")
            return
        if self.socket.state() != QAbstractSocket.ConnectedState or self.socket.sendTextMessage(message) <= 0:
            self._lost("Could not send changes")
            return
        # Prompt edits apply to this revision only. Never replay one on a
        # different graph after a reconnect or a conflicting user edit.
        self.pending = key, set(changes).intersection(TARGETS)
        self.dirty.difference_update(changes)
        self.timeout.start()
        self.show_status("Sending changes…")

    def receive(self, raw):
        try:
            event = json.loads(raw)
        except (ValueError, RecursionError):
            event = None
        if not isinstance(event, dict) or event.get("v") != 1:
            self._lost("Unexpected protocol. Check the ComfyUI extension")
            return
        kind = event.get("type")
        message = event.get("message")
        if not isinstance(message, str):
            message = ""
        if kind == "status":
            self._reset()
            self.delay = 1
            if event.get("connected"):
                self.timeout.start()
                self.show_status("Connected · Waiting for workflow…")
            else:
                self.show_status(message or "Open ComfyUI in your browser.", "warning")
        elif kind == "error":
            if self.pending:
                self.timeout.stop()
                _, parts = self.pending
                self.pending = None
                if parts:
                    self.dirty.update(parts)
                    self._conflict(message or "ComfyUI rejected the changes.")
                else:
                    self.prompt_error.emit(message or "ComfyUI rejected the trigger change.")
            else:
                self.show_status(message or "ComfyUI reported an error.", "warning")
        elif kind == "state" and valid_state(event):
            self._state_received(event)
        else:
            self._lost("Invalid workflow state")

    def _state_received(self, event):
        self.timeout.stop()
        self.delay = 1
        previous, self.state = self.state, event
        acknowledged = set()
        if self.pending:
            key, parts = self.pending
            self.pending = None
            if event.get("ack") == key:
                acknowledged = parts
            elif parts:
                self.dirty.update(parts)
                self.conflict = "Workflow changed during sync."
            else:
                self.prompt_error.emit("The prompt changed in ComfyUI. Review it and try again.")
        updates = {}
        for kind in TARGETS:
            if not self.has_target(kind):
                continue
            changed = not previous or previous[kind] != event[kind]
            if kind in self.dirty:
                if changed and kind not in acknowledged:
                    self.conflict = self.conflict or "Unsynced local changes. Choose which selection to keep."
            elif changed or kind in acknowledged:
                updates[kind] = event[kind]
        if updates:
            self.panel.apply_workflow(updates)
        if self.panel.checkpoint:
            self.panel.checkpoint.remove.setVisible(not self.has_target("checkpoint"))
        self.prompts_changed.emit()
        if self.conflict and not any(self.has_target(k) for k in self.dirty):
            self.conflict = ""
            self.resolve.hide()
        if self.conflict:
            self._conflict(self.conflict)
        else:
            self._report()
            if self.dirty:
                self.debounce.start()

    def _report(self):
        warning = self.state.get("message") or ""
        if any(not self.has_target(k) for k in self.dirty):
            warning = warning or "Some edits are local only. Check workflow nodes."
        self.show_status("Connected · " + (warning or "In sync"), "warning" if warning else "good")

    def _conflict(self, message):
        self.conflict = message
        self.resolve.setVisible(any(self.has_target(k) for k in self.dirty))
        self.show_status(message, "warning")

    def use_workflow(self):
        changes = {k: self.state[k] for k in self.dirty if self.has_target(k)}
        self.dirty.difference_update(changes)
        self.conflict = ""
        self.resolve.hide()
        self.panel.apply_workflow(changes)
        self._report()

    def send_local(self):
        self.conflict = ""
        self.resolve.hide()
        self.flush()
