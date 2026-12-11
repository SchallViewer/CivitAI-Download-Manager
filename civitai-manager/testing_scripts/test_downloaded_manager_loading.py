import threading
from types import SimpleNamespace
from unittest.mock import Mock, patch

from PyQt5.QtCore import QCoreApplication, QEventLoop, QObject, QTimer

from window_parts.downloaded_manager import (
    DownloadedManager,
    DownloadedModelsWorker,
)


class FakeGrid:
    def count(self):
        return 0


class FakeConnection:
    total_changes = 0

    def execute(self, query):
        assert query == "PRAGMA data_version"
        return SimpleNamespace(fetchone=lambda: (3,))


class FakeDatabase:
    def __init__(self):
        self._lock = threading.RLock()
        self.conn = FakeConnection()
        self.get_downloaded_models = Mock(return_value=[])


class FakeSignal:
    def connect(self, callback):
        pass


class FakeWorker:
    def __init__(self, db_manager, parent):
        self.loaded = FakeSignal()
        self.failed = FakeSignal()
        self.finished = FakeSignal()
        self.started = False

    def isRunning(self):
        return False

    def start(self):
        self.started = True

    def deleteLater(self):
        pass


def make_manager():
    main = SimpleNamespace(
        db_manager=FakeDatabase(),
        model_grid_layout=FakeGrid(),
        model_cards=[],
        status_bar=SimpleNamespace(showMessage=Mock()),
        _downloaded_lazy_scroll_connected=True,
    )
    manager = DownloadedManager.__new__(DownloadedManager)
    manager.main_window = main
    manager._downloaded_worker = None
    manager._downloaded_load_receiver = SimpleNamespace(
        loaded=Mock(), failed=Mock(), finished=Mock()
    )
    manager._pending_apply_downloaded_filters = True
    manager._pending_configure_downloaded_filters = False
    manager._reload_downloaded_after_worker = False
    manager._finish_downloaded_models_load = Mock()
    return manager


def test_cached_aggregation_skips_database_load_until_database_changes():
    manager = make_manager()
    main = manager.main_window
    main._left_agg_downloaded = {'m_7': {'id': 7}}
    main._left_agg_downloaded_revision = (0, 3)

    manager.load_downloaded_models_left()

    main.db_manager.get_downloaded_models.assert_not_called()
    manager._finish_downloaded_models_load.assert_called_once_with()


def test_changed_database_starts_worker_without_loading_on_ui_thread():
    manager = make_manager()
    main = manager.main_window
    main._left_agg_downloaded = {'m_7': {'id': 7}}
    main._left_agg_downloaded_revision = (0, 2)

    with patch(
        "window_parts.downloaded_manager.DownloadedModelsWorker", FakeWorker
    ):
        manager.load_downloaded_models_left()

    main.db_manager.get_downloaded_models.assert_not_called()
    assert manager._downloaded_worker.started


def test_worker_reads_and_aggregates_on_background_thread():
    main_thread = threading.get_ident()
    database_thread_ids = []
    version_calls = []

    class ThreadRecordingDatabase(FakeDatabase):
        def __init__(self):
            super().__init__()
            self.get_downloaded_models = self._get_downloaded_models

        def _get_downloaded_models(self):
            database_thread_ids.append(threading.get_ident())
            return [{
                'id': 1,
                'model_id': 7,
                'metadata': {'id': 7},
                'images': [],
            }]

        def get_model_versions(self, model_id):
            database_thread_ids.append(threading.get_ident())
            version_calls.append(model_id)
            return [{'id': 70}]

    worker = DownloadedModelsWorker(ThreadRecordingDatabase())
    thread = threading.Thread(target=worker.run)
    thread.start()
    thread.join(3)

    assert not thread.is_alive()
    assert database_thread_ids
    assert all(thread_id != main_thread for thread_id in database_thread_ids)
    assert version_calls == [7]


def test_worker_result_updates_cache_on_main_thread():
    app = QCoreApplication.instance() or QCoreApplication([])
    main = QObject()
    main.db_manager = FakeDatabase()
    main.model_grid_layout = FakeGrid()
    main.model_cards = []
    main.status_bar = SimpleNamespace(showMessage=Mock())
    main._downloaded_lazy_scroll_connected = True
    manager = DownloadedManager(main)
    loop = QEventLoop()

    manager.load_downloaded_models_left(apply_filters=False)
    manager._downloaded_worker.finished.connect(loop.quit)
    QTimer.singleShot(3000, loop.quit)
    loop.exec_()

    assert manager._downloaded_worker is None
    assert main._left_agg_downloaded == {}
    assert main._left_agg_downloaded_revision == (0, 3)
