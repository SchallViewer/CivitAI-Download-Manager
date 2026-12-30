import json
import os
from unittest.mock import Mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PyQt5.QtWidgets import QApplication

import main
import main_window
from credential_store import WindowsCredentialStore
from database import DatabaseManager
from settings import SettingsManager


@pytest.mark.parametrize("new_style", [False, True], ids=["classic", "new-style"])
def test_window_starts_with_upgraded_settings(config_path, tmp_path, monkeypatch, new_style):
    app = QApplication.instance() or QApplication([])
    config_path.write_text(json.dumps({"download_folder": str(tmp_path)}))
    monkeypatch.setattr(WindowsCredentialStore, "get_api_key", lambda: "test-key")
    monkeypatch.setattr(main_window, "DatabaseManager", lambda: DatabaseManager(":memory:"))
    monkeypatch.setattr(main_window, "QSystemTrayIcon", Mock())
    settings = SettingsManager()
    window = main.window_class(new_style)(settings_manager=settings)
    try:
        window.show()
        app.processEvents()
        assert window.isVisible()
        assert window.settings_manager.get_download_dir_for_model_type("Checkpoint") == str(tmp_path)
        assert window.api_key == "test-key"
    finally:
        window.close()
        window.db_manager.conn.close()
        window.deleteLater()
        app.processEvents()
