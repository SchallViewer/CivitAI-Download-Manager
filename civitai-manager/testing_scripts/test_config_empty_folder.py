import json

from settings import SettingsManager


def test_empty_legacy_paths_use_default_directory(config_path):
    config_path.write_text(json.dumps({"download_dir": " ", "download_folder": ""}))
    manager = SettingsManager()
    default = manager.defaults["download_dir"]
    assert manager.get_download_dir_for_model_type("Checkpoint") == default
    assert manager.get("download_dir") == default
