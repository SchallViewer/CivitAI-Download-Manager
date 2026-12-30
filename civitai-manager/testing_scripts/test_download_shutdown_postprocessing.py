from unittest.mock import Mock

from download_manager import DownloadManager, DownloadTask


def test_shutdown_drains_postprocessing_already_queued(tmp_path, monkeypatch):
    monkeypatch.setattr("download_manager._append_log", lambda _message: None)
    database = Mock()
    database.is_model_downloaded.return_value = False
    manager = DownloadManager(database)
    pending = []
    manager.thread_pool = Mock()
    manager.thread_pool.start.side_effect = pending.append
    manager.thread_pool.clear.side_effect = pending.clear
    path = tmp_path / "weights.safetensors"
    path.touch()
    task = DownloadTask(
        path.name, "https://example.test/weights", str(path),
        model_data={"id": 10}, version={"id": 20},
    )
    assert manager.add_download(task)
    pending.pop().signals.completed.emit(path.name, str(path), 0)
    manager.begin_shutdown()

    assert len(pending) == 1
    pending.pop().run()
    assert database.record_download.call_args.kwargs["status"] == "Completed"
    assert not manager.post_process_tasks
