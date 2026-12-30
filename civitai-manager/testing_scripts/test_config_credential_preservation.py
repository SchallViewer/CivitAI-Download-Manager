import json
from unittest.mock import patch

from settings import SettingsManager


def test_existing_credential_is_never_changed_or_exported(config_path, tmp_path):
    config_path.write_text('{"api_key_manager_version": 1, "api_key": "secret"}')
    with patch("credential_store.WindowsCredentialStore.delete_api_key") as delete, \
            patch("credential_store.WindowsCredentialStore.set_api_key") as save:
        manager = SettingsManager()
        manager.export_settings(tmp_path / "export.json")
        delete.assert_not_called()
        save.assert_not_called()
    assert manager.get("api_key_manager_version") == 2
    for path in tmp_path.rglob("*.json"):
        assert "api_key" not in json.loads(path.read_text(encoding="utf-8"))
