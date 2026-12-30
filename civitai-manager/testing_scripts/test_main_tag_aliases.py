import json

from settings import SettingsManager
from window_parts.downloaded_manager import DownloadedManager
from window_parts.model_utils import ModelDataUtils


def _settings(rows):
    manager = object.__new__(SettingsManager)
    manager._config_data = {"main_tag_aliases": rows}
    manager.defaults = {}
    return manager


def test_main_tag_priority_selects_alias_case_insensitively():
    manager = _settings([
        {"tag": "concept", "alias": "concept"},
        {"tag": "character", "alias": "chr"},
    ])

    assert manager.select_main_tag(["Style", "CHARACTER"]) == "chr"
    assert manager.resolve_main_tag("Character") == "chr"


def test_downloaded_tag_options_use_aliases():
    main = type("Main", (), {})()
    main.settings_manager = _settings([
        {"tag": "action", "alias": "concept"},
    ])
    manager = DownloadedManager(main)

    assert manager.get_available_tags([{"main_tag": "Action"}]) == ["concept"]


def test_downloaded_models_receive_alias_before_filtering():
    main = type("Main", (), {})()
    main.settings_manager = _settings([
        {"tag": "action", "alias": "concept"},
    ])
    manager = DownloadedManager(main)
    manager._downloaded_db_change_token = lambda: 10
    manager._finish_downloaded_models_load = lambda: None
    aggregated = {"m_1": {"main_tag": "Action"}}

    manager._on_downloaded_models_loaded(10, aggregated)

    assert main._left_agg_downloaded["m_1"]["main_tag"] == "concept"


def test_legacy_tag_settings_migrate_to_paired_rows(tmp_path):
    config_path = tmp_path / "config.json"
    config_path.write_text(
        json.dumps({
            "priority_tags": "concept,character,style",
            "tag_aliases": "concept,chr",
        }),
        encoding="utf-8",
    )
    manager = object.__new__(SettingsManager)
    manager.config_path = str(config_path)
    manager.defaults = {
        "download_dir": str(tmp_path),
        "model_type_enabled": {"Checkpoint": True},
        "api_key_manager_version": 2,
        "max_concurrent": 3,
        "nsfw_filter": True,
        "auto_import": True,
        "auto_load_popular": False,
        "debug_options": {},
        "main_tag_aliases": [{"tag": "meme", "alias": "meme"}],
        "registry_path": "",
    }

    config = manager._load_or_create_config()

    assert config["main_tag_aliases"] == [
        {"tag": "concept", "alias": "concept"},
        {"tag": "character", "alias": "chr"},
        {"tag": "style", "alias": "style"},
    ]
    assert "priority_tags" not in config
    assert "tag_aliases" not in config
    manager._config_data = config
    manager._write_config()
    saved_config = json.loads(config_path.read_text(encoding="utf-8"))
    assert "priority_tags" not in saved_config
    assert "tag_aliases" not in saved_config


def test_download_filename_omits_main_tag_but_keeps_custom_tags():
    filename = ModelDataUtils.build_download_filename(
        "Model", "Version", "source.safetensors", ["custom"]
    )
    assert filename.startswith("Model - Version - custom-")
    assert filename.endswith(".safetensors")
