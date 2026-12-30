import json

from settings import SettingsManager


def test_v1_partial_import_keeps_checkpoint_and_recovery_paths_in_sync(config_path, tmp_path):
    manager = SettingsManager()
    source = tmp_path / "import.json"
    source.write_text(json.dumps({
        "config_version": 1,
        "model_download_paths": [{"model_type": "Checkpoint", "download_dir": str(tmp_path)}],
    }))
    manager.import_settings(source)
    assert manager.get("download_dir") == str(tmp_path)
    assert SettingsManager().get_download_dir_for_model_type("Checkpoint") == str(tmp_path)
