import json

import pytest

from settings import ConfigValidationError, SettingsManager


@pytest.mark.parametrize("version", [2, -1, "1", True, None, 1.0])
def test_invalid_or_future_version_is_never_rewritten(config_path, version):
    original = json.dumps({"config_version": version})
    config_path.write_text(original)
    with pytest.raises(ConfigValidationError, match="config_version"):
        SettingsManager()
    assert config_path.read_text() == original
    assert not (config_path.parent / "backups").exists()
