import json

import pytest

from settings import ConfigValidationError, SettingsManager


@pytest.mark.parametrize("checkpoint", [True, False])
def test_explicit_paths_win_over_legacy_folder(config_path, tmp_path, checkpoint):
    folder, directory, model = [tmp_path / name for name in ("old", "new", "model")]
    for path in (folder, directory, model):
        path.mkdir()
    config_path.write_text(json.dumps({
        "download_folder": str(folder),
        "download_dir": str(directory),
        "model_download_paths": [
            {"model_type": "Checkpoint", "download_dir": str(model) if checkpoint else ""}
        ],
    }))
    expected = str(model if checkpoint else directory)
    for _ in range(2):
        manager = SettingsManager()
        assert manager.get("download_dir") == expected
        assert manager.get_download_dir_for_model_type("Checkpoint") == expected


def test_missing_custom_directory_is_not_silently_replaced(config_path, tmp_path):
    data = json.dumps({"download_folder": str(tmp_path / "missing")})
    config_path.write_text(data)
    with pytest.raises(ConfigValidationError, match="missing"):
        SettingsManager()
    assert config_path.read_text() == data
