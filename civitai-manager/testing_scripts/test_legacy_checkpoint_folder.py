import json

import settings


def test_legacy_download_folder_survives_startup(config_path, tmp_path):
    folder = tmp_path / "custom"
    folder.mkdir()
    config_path.write_text(
        json.dumps({"download_folder": str(folder)}), encoding="utf-8"
    )

    paths = []
    for _ in range(2):
        manager = settings.SettingsManager()
        paths.append(manager.get_download_dir_for_model_type("Checkpoint"))

    assert paths == [str(folder), str(folder)]
