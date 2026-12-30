import json

from settings import SettingsManager


def test_disabled_checkpoint_and_custom_lora_survive(config_path, tmp_path):
    rows = [{"model_type": "LORA", "download_dir": str(tmp_path)}]
    flags = {"Checkpoint": False, "LORA": True}
    config_path.write_text(json.dumps({"model_download_paths": rows, "model_type_enabled": flags}))
    for _ in range(2):
        manager = SettingsManager()
        assert manager.get_model_download_paths() == rows
        assert manager.get("model_type_enabled") == flags
