from pathlib import Path
import tempfile
from unittest.mock import patch

from complete_wipe import CompleteWiper


def test_complete_wipe_targets_root_config():
    wiper = CompleteWiper()

    assert wiper.config_file == Path(__file__).resolve().parents[2] / "config.json"


def test_clear_config_files_deletes_config_and_stored_api_key():
    wiper = CompleteWiper()

    with tempfile.TemporaryDirectory() as temp_dir:
        temp_path = Path(temp_dir)
        wiper.config_file = temp_path / "config.json"
        wiper.history_file = temp_path / "history.json"
        wiper.log_file = temp_path / "refresh.log"
        files = [wiper.config_file, wiper.history_file, wiper.log_file]
        for file_path in files:
            file_path.write_text("test data", encoding="utf-8")

        with patch("complete_wipe.WindowsCredentialStore.delete_api_key") as delete_api_key:
            wiper.clear_config_files()

        delete_api_key.assert_called_once_with()
        assert all(not file_path.exists() for file_path in files)
