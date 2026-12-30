from unittest.mock import Mock

from download_manager import DownloadManager, DownloadTask, PostProcessTask


def test_failed_transfer_does_not_announce_file_completion(tmp_path, monkeypatch):
    monkeypatch.setattr("download_manager._append_log", lambda _message: None)
    monkeypatch.setattr(
        "download_manager.requests.get", Mock(side_effect=OSError("network unavailable"))
    )
    database = Mock()
    manager = DownloadManager(database)
    manager.thread_pool = Mock()
    task = DownloadTask(
        "weights.safetensors", "https://example.test/weights",
        str(tmp_path / "weights.safetensors"),
        model_data={"id": 10}, version={"id": 20},
    )
    completed = Mock()
    gathered = Mock()
    fully_completed = Mock()
    failed = Mock()
    manager.download_file_completed.connect(completed)
    manager.download_gathering_images.connect(gathered)
    manager.download_fully_completed.connect(fully_completed)
    manager.download_failed.connect(failed)
    monkeypatch.setattr("download_manager.MAX_CONCURRENT_DOWNLOADS", 1)
    timer = Mock()
    monkeypatch.setattr("download_manager.QTimer", timer)
    next_task = DownloadTask(
        "next.safetensors", "https://example.test/next", str(tmp_path / "next.safetensors"),
    )

    manager.add_download(task)
    manager.add_download(next_task)
    task.run()
    timer.singleShot.call_args.args[1]()

    assert database.record_download.call_args.kwargs["status"] == "Failed"
    completed.assert_not_called()
    gathered.assert_not_called()
    fully_completed.assert_not_called()
    failed.assert_called_once_with(task.file_name, "network unavailable")
    assert manager.get_download_status(task.file_name) is None
    assert manager.get_active_downloads() == [next_task]
    assert not manager.get_queued_downloads()
    assert manager.thread_pool.start.call_args.args == (next_task,)


def test_metadata_failure_does_not_report_full_completion(tmp_path, monkeypatch):
    monkeypatch.setattr("download_manager._append_log", lambda _message: None)
    database = Mock()
    database.save_downloaded_model.return_value = False
    path = tmp_path / "weights.safetensors"
    path.touch()
    task = PostProcessTask(database, {"id": 10}, {"id": 20}, str(path), 0, {
        "file_name": path.name,
    })
    finished = Mock()
    failed = Mock()
    task.signals.finished.connect(finished)
    task.signals.error.connect(failed)

    task.run()

    finished.assert_not_called()
    failed.assert_called_once()
    assert database.record_download.call_args.kwargs["status"] == "Failed"
    assert path.is_file()
