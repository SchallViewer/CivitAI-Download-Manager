from unittest.mock import patch

import pytest

from settings import ConfigValidationError, SettingsManager


@pytest.mark.parametrize("failure", ["backup", "replace", "validation"])
def test_migration_failure_leaves_original_intact(config_path, failure):
    original = b'{"max_concurrent": 4}'
    if failure == "validation":
        original = b'{"max_concurrent": 0}'
    if failure == "backup":
        (config_path.parent / "backups").write_text("blocked")
    config_path.write_bytes(original)
    with pytest.raises(ConfigValidationError):
        if failure == "replace":
            with patch("settings.os.replace", side_effect=PermissionError("locked")):
                SettingsManager()
        else:
            SettingsManager()
    assert config_path.read_bytes() == original
    assert not list(config_path.parent.glob(".config-*.tmp"))
