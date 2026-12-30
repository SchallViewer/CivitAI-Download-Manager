from unittest.mock import Mock

from database import DatabaseManager
from download_manager import DownloadManager, DownloadTask


def test_queue_accepts_distinct_files_from_the_same_version(tmp_path, monkeypatch):
    monkeypatch.setattr("download_manager._append_log", lambda _message: None)
    monkeypatch.setattr("download_manager.MAX_CONCURRENT_DOWNLOADS", 1)
    manager = DownloadManager(Mock())
    manager.thread_pool = Mock()
    model = {"id": 10}
    version = {"id": 20}
    tasks = [
        DownloadTask(
            name, f"https://example.test/{name}", str(tmp_path / name),
            model_data=model, version=version,
        )
        for name in ("first.safetensors", "second.safetensors")
    ]

    for task in tasks:
        assert manager.add_download(task)

    assert manager.get_active_downloads() == [tasks[0]]
    assert manager.get_queued_downloads() == [tasks[1]]


def test_downloads_complete_and_record_each_file_from_one_version(tmp_path, monkeypatch):
    monkeypatch.setattr("download_manager._append_log", lambda _message: None)
    monkeypatch.setattr("download_manager.MAX_CONCURRENT_DOWNLOADS", 1)
    database = DatabaseManager(str(tmp_path / "downloads.db"))
    manager = DownloadManager(database)
    manager.thread_pool = Mock()
    timer = Mock()
    monkeypatch.setattr("download_manager.QTimer", timer)
    model = {"id": 10, "name": "Model"}
    files = [{"id": 30, "name": "first.safetensors"}, {"id": 31, "name": "second.safetensors"}]
    version = {"id": 20, "name": "Version", "files": files}
    completed = []
    errors = Mock()
    manager.download_failed.connect(errors)

    def get_response(url, **kwargs):
        data = url.rsplit("/", 1)[-1].encode()
        response = Mock(headers={"content-length": str(len(data))})
        response.iter_content.return_value = [data]
        return response

    manager.download_fully_completed.connect(completed.append)
    monkeypatch.setattr("download_manager.requests.get", get_response)
    try:
        for file in files:
            name = file["name"]
            task = DownloadTask(
                name, f"https://example.test/{name}", str(tmp_path / name),
                model_data=model, version=version,
            )
            task.original_file_name = name
            assert manager.add_download(task)

        manager.thread_pool.start.call_args.args[0].run()
        manager.thread_pool.start.call_args.args[0].run()
        timer.singleShot.call_args.args[1]()
        manager.thread_pool.start.call_args.args[0].run()
        manager.thread_pool.start.call_args.args[0].run()

        errors.assert_not_called()
        assert set(completed) == {file["name"] for file in files}
        history = database.get_download_history()
        assert {entry["file_path"] for entry in history if entry["status"] == "Completed"} == {
            str(tmp_path / file["name"]) for file in files
        }
        for file in files:
            assert (tmp_path / file["name"]).read_bytes() == file["name"].encode()
    finally:
        database.conn.close()
