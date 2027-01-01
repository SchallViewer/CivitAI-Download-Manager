"""Reject missing paths and stale revisions without overwriting unsent selections."""

from testing_scripts.test_connection_sync import panel, workflow, lora, sent, explorer_window


def test_no_file_prompts_instead_of_sending_bad_stack(panel):
    panel.sync.receive(workflow(loras=[]))
    panel.select(dict(id=44, type="LORA", _downloaded_versions=[440]))
    panel.sync.flush()
    assert "No local file" in panel.sync.status.text()
    panel.sync.socket.sendTextMessage.assert_not_called()
    panel.sync.pull.click()
    assert not panel.loras


def test_stale_revision_retains_local_edits_until_user_resolves(panel):
    panel.sync.receive(workflow(loras=[lora("a.safetensors")]))
    next(iter(panel.loras.values())).model.slider.setValue(45)
    panel.sync.flush()
    panel.sync.receive(workflow("2", loras=[lora("b.safetensors")]))
    assert not panel.sync.resolve.isHidden()
    assert panel.snapshot("loras") == [lora("a.safetensors", .45, .45)]
    panel.sync.push.click()
    assert sent(panel)["base"] == "2"
    assert sent(panel)["loras"] == [lora("a.safetensors", .45, .45)]
