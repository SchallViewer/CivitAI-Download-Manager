import json

import pytest

from settings import SettingsManager


def test_partial_legacy_import_updates_checkpoint_only(config_path, tmp_path):
    manager = SettingsManager()
    manager.set_model_download_paths([
        {"model_type": "Checkpoint", "download_dir": manager.get("download_dir")},
        {"model_type": "LORA", "download_dir": str(tmp_path)},
    ])
    source = tmp_path / "legacy.json"
    source.write_text(json.dumps({"download_folder": str(tmp_path), "priority_tags": "style",
                                  "tag_aliases": "art", "api_key": "ignore"}))
    manager.import_settings(source)
    manager = SettingsManager()
    assert manager.get_download_dir_for_model_type("Checkpoint") == str(tmp_path)
    assert manager.get_download_dir_for_model_type("LORA") == str(tmp_path)
    assert manager.resolve_main_tag("style") == "art"
    assert "ignore" not in config_path.read_text(encoding="utf-8")
    before = config_path.read_bytes()
    source.write_text('{"config_version": 2, "max_concurrent": 8}')
    with pytest.raises(Exception, match="config_version"):
        manager.import_settings(source)
    assert config_path.read_bytes() == before
    assert manager.get("max_concurrent") == 3
