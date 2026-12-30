import json

from settings import SettingsManager


def test_previous_default_checkpoint_conflict_warns_once_and_keeps_backup(config_path, tmp_path):
    default = tmp_path / "CivitaiDownloads"
    default.mkdir()
    config_path.write_text(json.dumps({
        "download_folder": str(tmp_path),
        "model_download_paths": [{"model_type": "Checkpoint", "download_dir": str(default)}],
    }))
    manager = SettingsManager()
    assert str(tmp_path) in manager.migration_warning
    assert manager.get("download_dir") == str(default)
    assert SettingsManager().migration_warning is None
    backup, = config_path.parent.glob("backups/config/*.json")
    assert json.loads(backup.read_text(encoding="utf-8"))["download_folder"] == str(tmp_path)
