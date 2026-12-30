import json

from settings import SettingsManager


def test_new_install_starts_at_v1_without_backup(config_path):
    manager = SettingsManager()
    config = json.loads(config_path.read_text(encoding="utf-8"))
    assert config["config_version"] == 1
    assert config["api_key_manager_version"] == 2
    assert manager.get_download_dir_for_model_type("Checkpoint") == config["download_folder"]
    assert not (config_path.parent / "backups").exists()
