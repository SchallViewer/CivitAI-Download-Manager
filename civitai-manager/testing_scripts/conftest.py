import pytest

import settings


@pytest.fixture
def config_path(tmp_path, monkeypatch):
    app = tmp_path / "civitai-manager"
    app.mkdir()
    monkeypatch.setattr(settings, "__file__", str(app / "settings.py"))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    monkeypatch.setenv("HOME", str(tmp_path))
    return tmp_path / "config.json"
