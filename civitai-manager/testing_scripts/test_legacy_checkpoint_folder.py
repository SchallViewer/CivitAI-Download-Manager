import json
from unittest.mock import Mock

import pytest

import compatibility_manager
import settings


@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason="v0.4.0–v0.7.0 download_folder is ignored for Checkpoint downloads",
)
def test_legacy_download_folder_survives_startup(tmp_path, monkeypatch):
    app = tmp_path / "civitai-manager"
    app.mkdir()
    folder = tmp_path / "custom"
    folder.mkdir()
    monkeypatch.setattr(settings, "__file__", str(app / "settings.py"))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    monkeypatch.setenv("HOME", str(tmp_path))
    store = Mock()
    monkeypatch.setattr(settings, "WindowsCredentialStore", store)
    monkeypatch.setattr(compatibility_manager, "WindowsCredentialStore", store)
    (tmp_path / "config.json").write_text(
        json.dumps({"download_folder": str(folder)}), encoding="utf-8"
    )

    paths = []
    for _ in range(2):
        manager = settings.SettingsManager()
        compatibility_manager.CompatibilityManager(manager).run_all()
        manager.validate_config_integrity(raise_on_error=True)
        paths.append(manager.get_download_dir_for_model_type("Checkpoint"))

    assert paths == [str(folder), str(folder)]
