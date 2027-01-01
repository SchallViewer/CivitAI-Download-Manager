"""The read-only inspector floats over the gallery and follows the selected CLIP input."""
import json
from unittest.mock import MagicMock

from PyQt5.QtCore import Qt
from PyQt5.QtNetwork import QAbstractSocket
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication

from testing_scripts.test_connection_gallery import gallery, explorer_window


def show_preview(window):
    card = window.model_cards[0]
    card.model_data.update(
        name="Style", type="LoCon", _downloaded_versions=[10, 11],
        modelVersions=[dict(id=10, name="A", trainedWords=["blue sky", "sunset"]),
                       dict(id=11, name="B", trainedWords=["v2 word"])])
    QTest.mouseClick(card.image_label, Qt.LeftButton)
    QApplication.processEvents()
    return window.preview_overlay


def test_overlay_preserves_adaptive_layout_and_square_actions(gallery):
    original = gallery.scroll_area.geometry(), gallery.compute_columns()
    overlay = show_preview(gallery)
    assert overlay.isVisible() and overlay.bubble.isVisible()
    assert not overlay.bubble.icon().isNull()
    assert (gallery.scroll_area.geometry(), gallery.compute_columns()) == original
    assert not gallery.connection_panel.loras
    assert not gallery.right_panel.isVisible()
    assert not overlay.preview.triggers[0].isEnabled()
    overlay.bubble.click()
    assert overlay.isHidden() and overlay.bubble.isVisible()
    overlay.bubble.click()
    assert overlay.isVisible()
    overlay.preview.add.click()
    row = gallery.connection_panel.loras["1"]
    row.version.setCurrentIndex(1)
    assert overlay.preview.triggers[0].text() == "v2 word"
    gallery.resize(1500, 800)
    QApplication.processEvents()
    assert overlay.geometry().right() < gallery.scroll_area.width()
    assert overlay.geometry().contains(overlay.bubble.geometry().center()) is False
    gallery.show_downloaded_explorer()
    assert overlay.isHidden() and overlay.bubble.isHidden()


def test_target_picker_and_acknowledged_highlights(gallery, monkeypatch):
    overlay = show_preview(gallery)
    sync = gallery.connection_panel.sync
    socket = MagicMock()
    socket.state.return_value = QAbstractSocket.ConnectedState
    socket.sendTextMessage.return_value = 10
    monkeypatch.setattr(sync, "socket", socket)

    def receive(rev, prompts, ack=None):
        sync.receive(json.dumps(dict(v=1, type="state", rev=rev, checkpoint=None,
                                     loras=[], prompts=prompts, ack=ack)))

    first = dict(id="a", title="Text #4", polarity="unknown", text="sunset")
    positive = dict(id="b", title="Text #6", polarity="positive", text="Blue Sky, water")
    receive("1", [first, positive])
    assert overlay.encoder.currentData() == "b"
    blue, sunset = overlay.preview.triggers
    assert blue.isChecked() and not sunset.isChecked()
    blue.click()
    request = json.loads(socket.sendTextMessage.call_args.args[0])
    assert request["base"] == "1" and request["prompt"] == {"id": "b", "text": "water"}
    assert blue.isChecked()
    positive["text"] = "water"
    receive("2", [first, positive], request["id"])
    assert not blue.isChecked()
    first["polarity"] = "positive"
    receive("3", [first, positive])
    assert not blue.isEnabled() and not overlay.encoder.currentData()
    overlay.encoder.setCurrentIndex(overlay.encoder.findData("a"))
    assert blue.isEnabled() and sunset.isChecked()
    blue.click()
    request = json.loads(socket.sendTextMessage.call_args.args[0])
    assert request["prompt"] == {"id": "a", "text": "sunset, blue sky"}
    sync.receive(json.dumps(dict(v=1, type="status", connected=False)))
    assert not blue.isEnabled() and not sync.dirty
    receive("4", [dict(positive, id="new", polarity="unknown")])
    assert not overlay.encoder.currentData() and not blue.isEnabled()
