import json

from settings import SettingsManager


def test_backup_preserves_legacy_fields_and_never_replaces_another_backup(config_path):
    data = {"priority_tags": "style", "api_key": "secret", "max_concurrent": 5}
    for value in (5, 7):
        data["max_concurrent"] = value
        config_path.write_text(json.dumps(data))
        SettingsManager()
    backups = list(config_path.parent.glob("backups/config/config_v0_*.json"))
    assert len(backups) == 2
    saved = [json.loads(path.read_text()) for path in backups]
    assert sorted(saved, key=lambda cfg: cfg["max_concurrent"]) == [
        {"priority_tags": "style", "max_concurrent": value} for value in (5, 7)
    ]
