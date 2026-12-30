from unittest.mock import Mock, patch

from credential_store import CredentialStoreError, WindowsCredentialStore
from settings import SettingsManager
from window_parts.main_window_mixins.settings_mixin import SettingsMixin


def test_unavailable_store_does_not_prompt_for_replacement(config_path):
    manager = SettingsManager()
    window = Mock(settings_manager=manager)
    with patch.object(WindowsCredentialStore, "get_api_key", side_effect=CredentialStoreError):
        assert not manager.get("api_key")
    with patch("window_parts.main_window_mixins.settings_mixin.QMessageBox.warning") as warning:
        SettingsMixin.show_api_key_warning(window)
        assert "Credential Manager" in warning.call_args.args[2]
        window.open_settings.assert_not_called()
