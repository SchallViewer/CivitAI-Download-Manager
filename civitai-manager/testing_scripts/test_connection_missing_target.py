"""A missing target must not block edits to another valid target."""

from testing_scripts.test_connection_sync import panel, workflow, lora, sent, explorer_window


def test_ambiguous_stack_does_not_block_checkpoint(panel):
    panel.sync.receive(workflow("1", "model.safetensors", [lora("a.safetensors")]))
    next(iter(panel.loras.values())).model.slider.setValue(70)
    panel.sync.flush()
    panel.sync.receive(workflow("2", "model.safetensors", None))
    panel.db.get_downloaded_file_info.return_value = {"file_path": "C:/models/swapped.safetensors"}
    panel.select(dict(id=40, type="Checkpoint", _downloaded_versions=[401]))
    panel.sync.flush()
    assert sent(panel).get("checkpoint") == "C:/models/swapped.safetensors"
    assert "loras" not in sent(panel)
