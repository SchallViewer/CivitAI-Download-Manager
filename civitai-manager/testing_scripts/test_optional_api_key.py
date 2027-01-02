from unittest.mock import Mock, patch

import pytest
import requests

from api import CivitaiAPI
from download_manager import DownloadTask
from recovery_parts.manager import ModelRecoveryManager
from window_parts.search_manager import SearchManager


@pytest.mark.parametrize("method,args", [
    ("search_models", ("test",)),
    ("get_popular_models", ()),
    ("get_model_details", (1,)),
    ("get_model_version", (2,)),
    ("get_model_version_by_hash", ("abc",)),
])
def test_public_model_requests_omit_saved_key(method, args):
    with patch("api.requests.get") as get:
        get.return_value.status_code = 200
        getattr(CivitaiAPI("secret"), method)(*args)
    get.assert_called_once()
    assert "Authorization" not in get.call_args.kwargs.get("headers", {})


@pytest.mark.parametrize("key,status,attempts", [
    (None, 401, 1), ("secret", 403, 1), ("secret", 401, 2),
])
def test_only_retry_401_once_with_saved_key(key, status, attempts):
    response = Mock(status_code=status)
    response.raise_for_status.side_effect = requests.HTTPError()
    with patch("api.requests.get", return_value=response) as get:
        with pytest.raises(requests.HTTPError):
            CivitaiAPI(key).search_models(query="test", cursor="next", timeout=12)
    assert get.call_count == attempts
    first = get.call_args_list[0]
    assert "Authorization" not in first.kwargs.get("headers", {})
    if attempts == 2:
        assert get.call_args.args == first.args
        assert get.call_args.kwargs == {**first.kwargs, "headers": {"Authorization": "Bearer secret"}}


def test_download_retries_401_before_writing(tmp_path):
    path = tmp_path / "model.bin"
    denied = Mock(status_code=401)
    ok = Mock(status_code=200, headers={"content-length": "2"})
    ok.iter_content.return_value = [b"ok"]
    task = DownloadTask(path.name, "https://civitai.com/api/download/models/1", str(path), "secret")
    with patch("requests.get", side_effect=[denied, ok]) as get:
        task.run()
    denied.close.assert_called_once()
    assert "Authorization" not in get.call_args_list[0].kwargs.get("headers", {})
    get.assert_called_with(task.url, headers={"Authorization": "Bearer secret"}, stream=True, timeout=30)
    assert path.read_bytes() == b"ok"


@pytest.mark.parametrize("new_style", [False, True])
def test_start_without_key_does_not_schedule_warning(config_path, new_style):
    from PyQt5.QtWidgets import QApplication
    from main import window_class
    from settings import SettingsManager

    app = QApplication.instance() or QApplication([])
    with patch("credential_store.WindowsCredentialStore.get_api_key", return_value=""), \
            patch("main_window.DatabaseManager"), patch("main_window.QSystemTrayIcon"), \
            patch("main_window.QTimer") as timer:
        window = window_class(new_style)(SettingsManager())
        try:
            assert not window.api_key
            timer.singleShot.assert_not_called()
        finally:
            window.close()
            window.deleteLater()
            app.processEvents()


def test_explorer_search_and_pagination_without_key():
    main = Mock(api_key="", _loading_models=False)
    main.search_input.text.return_value = "test"
    manager = SearchManager(main)
    with patch("PyQt5.QtWidgets.QMessageBox.warning") as warning, \
            patch("window_parts.search_manager.SearchWorker") as worker:
        manager.search_models()
        warning.assert_not_called()
        worker.return_value.start.assert_called_once()
        worker.return_value.isRunning.return_value = False
        main._loading_models = False
        main.search_cursor = "next"
        manager.load_models()
        assert worker.call_args.args[1]["cursor"] == "next"


def test_recovery_starts_without_key_confirmation(tmp_path):
    main = Mock()
    main.settings_manager.get.side_effect = {"download_dir": str(tmp_path)}.get
    main.settings_manager.get_model_download_paths.return_value = []
    with patch("recovery_parts.manager.QMessageBox.question") as question, \
            patch("recovery_parts.manager.RecoveryProgressDialog") as dialog:
        ModelRecoveryManager(main).start_recovery()
    question.assert_not_called()
    dialog.return_value.exec_.assert_called_once()
