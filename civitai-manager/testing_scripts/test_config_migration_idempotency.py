from unittest.mock import patch

from settings import SettingsManager


def test_second_startup_does_not_write_or_back_up_again(config_path):
    config_path.write_text('{"config_version": 0, "priority_tags": "style"}')
    first = SettingsManager()
    with patch.object(SettingsManager, "_write_config_data") as write:
        second = SettingsManager()
        write.assert_not_called()
    assert first._config_data == second._config_data
    assert len(list(config_path.parent.glob("backups/config/*.json"))) == 1
