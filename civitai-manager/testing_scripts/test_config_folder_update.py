import pytest

from settings import SettingsManager


@pytest.mark.parametrize("key", ["download_folder", "download_dir"])
def test_folder_change_after_upgrade_survives_restart(config_path, tmp_path, key):
    config_path.write_text("{}")
    manager = SettingsManager()
    manager.set(key, str(tmp_path))
    assert manager.get_download_dir_for_model_type("Checkpoint") == str(tmp_path)
    reopened = SettingsManager()
    assert reopened.get("download_dir") == str(tmp_path)
    assert reopened.migration_warning is None
