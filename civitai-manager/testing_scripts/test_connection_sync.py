"""UI-level tests for workflow synchronization without a running ComfyUI instance."""

import json
from unittest.mock import MagicMock

import pytest
from PyQt5.QtNetwork import QAbstractSocket

from testing_scripts.test_explorer_design import explorer_window


def file_row(model, version, path, kind="LORA"):
    return dict(model_id=model, version_id=version, model_name=f"Model {model}",
                version=f"v{version}", model_type=kind, file_path=path, status="Completed")


def lora(name, model=1, clip=1, enabled=True):
    return dict(name=name, model=model, clip=clip, enabled=enabled)


def workflow(rev="1", checkpoint=None, loras=None, **extra):
    return json.dumps(dict(v=1, type="state", rev=rev, checkpoint=checkpoint,
                           loras=loras, message="", **extra))


@pytest.fixture
def panel(explorer_window, monkeypatch):
    w = explorer_window
    w.db_manager.get_download_history.return_value = [
        file_row(1, 11, "D:/LoRAs/Blue/one.safetensors"),
        file_row(1, 12, "D:/LoRAs/Blue/one-v2.safetensors"),
        file_row(2, 21, "D:/LoRAs/Red/one.safetensors"),
        file_row(3, 31, "D:/Checkpoints/model.safetensors", "Checkpoint"),
    ]
    panel = w.connection_panel
    socket = MagicMock()
    socket.state.return_value = QAbstractSocket.ConnectedState
    socket.sendTextMessage.return_value = 120
    monkeypatch.setattr(panel.sync, "socket", socket)
    panel.sync.toggle.click()
    panel.sync.receive(json.dumps(dict(v=1, type="status", connected=True)))
    return panel


def sent(panel):
    return json.loads(panel.sync.socket.sendTextMessage.call_args.args[0])


def test_workflow_preserves_duplicate_rows_and_external_files(panel):
    stack = [lora("Blue\\one.safetensors", 0.4, -0.75), lora("Blue/one.safetensors", enabled=False),
             lora("one.safetensors"), lora("other.safetensors")]
    panel.sync.receive(workflow(checkpoint="model.safetensors", loras=stack))
    assert panel.checkpoint.key == "3"
    assert panel.checkpoint.remove.isHidden()
    rows = list(panel.loras.values())
    assert [r.key for r in rows[:2]] == ["1", "1"]
    assert rows[2].external and rows[3].external
    assert rows[0].separate.isChecked()
    assert panel.snapshot("loras") == stack
    panel.sync.flush()
    panel.sync.socket.sendTextMessage.assert_not_called()
    rows[0].remove.click()
    assert panel.snapshot("loras") == stack[1:]
    assert not panel.is_active({"id": 1})
    panel.select(dict(id=1, type="LORA", _downloaded_versions=[11]))
    assert panel.is_active({"id": 1})


def test_use_only_changed_target_and_wait_for_acknowledgement(panel):
    panel.sync.receive(workflow(checkpoint="model.safetensors", loras=[lora("test.safetensors")]))
    row = next(iter(panel.loras.values()))
    row.model.slider.setValue(40)
    row.model.slider.setValue(70)
    panel.sync.flush()
    request = sent(panel)
    assert request["base"] == "1" and "checkpoint" not in request
    assert request["loras"] == [lora("test.safetensors", 0.7, 0.7)]
    row.enabled_button.click()
    panel.sync.flush()
    assert panel.sync.socket.sendTextMessage.call_count == 1
    panel.sync.receive(workflow("2", "model.safetensors", request["loras"], ack=request["id"]))
    panel.sync.flush()
    assert sent(panel)["base"] == "2"
    assert not sent(panel)["loras"][0]["enabled"]
    panel.sync.receive(workflow("3", "model.safetensors", sent(panel)["loras"], ack=sent(panel)["id"]))
    panel.sync.flush()
    assert panel.sync.socket.sendTextMessage.call_count == 2
    assert "In sync" in panel.sync.status.text()


def test_version_and_order_use_downloaded_paths_and_preserve_unrelated_rows(panel):
    panel.sync.receive(workflow(loras=[lora("Red/one.safetensors"), lora("Blue/one.safetensors")]))
    panel.db.get_downloaded_file_info.return_value = {"file_path": "D:/LoRAs/Blue/one-v2.safetensors"}
    panel.loras["1"].version.setCurrentIndex(1)
    panel.loras["1"].up.click()
    panel.sync.flush()
    assert [r["name"] for r in sent(panel)["loras"]] == [
        "D:/LoRAs/Blue/one-v2.safetensors", "Red/one.safetensors"]
    assert panel.rows.itemAt(1).widget() is panel.loras["1"]
    panel.sync.receive(workflow("2", loras=[lora("Blue/one-v2.safetensors"), lora("Red/one.safetensors")],
                                ack=sent(panel)["id"]))
    assert panel.loras["1"].version.currentData() == "12"
    assert panel.rows.itemAt(1).widget() is panel.loras["1"]


def test_offline_edits_require_explicit_resolution(panel):
    panel.sync.receive(workflow(loras=[lora("a.safetensors")]))
    panel.sync.toggle.click()
    row = next(iter(panel.loras.values()))
    row.model.slider.setValue(65)
    panel.sync.toggle.click()
    panel.sync.receive(workflow("2", loras=[lora("b.safetensors")]))
    assert not panel.sync.resolve.isHidden()
    assert panel.snapshot("loras") == [lora("a.safetensors", 0.65, 0.65)]
    panel.sync.flush()
    panel.sync.socket.sendTextMessage.assert_not_called()
    panel.sync.push.click()
    assert sent(panel)["base"] == "2"
    panel.sync.receive(json.dumps(dict(v=1, type="error", message="File missing", ack=sent(panel)["id"])))
    panel.sync.receive(workflow("2", loras=[lora("b.safetensors")]))
    assert "File missing" in panel.sync.status.text()
    panel.sync.pull.click()
    assert panel.snapshot("loras") == [lora("b.safetensors")]
    assert not panel.sync.dirty


def test_no_target_keeps_local_rows_and_allows_other_changes(panel):
    panel.sync.receive(workflow(checkpoint="model.safetensors"))
    panel.select(dict(id=1, type="LORA", _downloaded_versions=[11]))
    panel.sync.flush()
    panel.sync.socket.sendTextMessage.assert_not_called()
    panel.sync.receive(workflow("2", checkpoint="other.safetensors"))
    assert panel.checkpoint.external
    assert list(panel.loras) == ["1"]
    panel.sync.receive(workflow("3", loras=[]))
    panel.sync.pull.click()
    assert not panel.loras


def test_invalid_strength_reports_problem_and_schedules_reconnect(panel):
    panel.sync.receive(workflow(loras=[lora("test.safetensors", model=99)]))
    assert panel.sync.retry.isActive()
    assert "Invalid workflow" in panel.sync.status.text()
    panel.sync.toggle.click()
    assert not panel.sync.retry.isActive()
