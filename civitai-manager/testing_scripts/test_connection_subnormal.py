"""Qt must not round an incoming subnormal strength to zero when linking CLIP."""

from testing_scripts.test_connection_sync import panel, workflow, lora, explorer_window


def test_remote_subnormal_strength_is_preserved(panel):
    incoming = [lora("Ink.safetensors", 5e-324, 5e-324)]
    panel.sync.receive(workflow(loras=incoming, manualStrengths=True))
    assert panel.snapshot("loras") == incoming
