from unittest.mock import Mock

from database import DatabaseManager
from download_manager import DownloadTask
from window_parts.model_utils import ModelDataUtils


def test_distinct_source_files_have_distinct_download_destinations(tmp_path):
    names = [
        ModelDataUtils.build_download_filename(
            "Model", "Version", source, destination_dir=tmp_path
        )
        for source in ("weights-fp16.safetensors", "weights-fp32.safetensors")
    ]

    assert names[0] != names[1]


def test_download_preserves_file_created_at_destination_mid_transfer(tmp_path, monkeypatch):
    destination = tmp_path / "weights.safetensors"
    response = Mock(headers={"content-length": "3"})

    def chunks(chunk_size):
        yield b"new"
        destination.write_bytes(b"existing weights")

    response.iter_content.side_effect = chunks
    monkeypatch.setattr("download_manager.requests.get", Mock(return_value=response))
    task = DownloadTask(destination.name, "https://example.test/weights", str(destination))
    error = Mock()
    completed = Mock()
    task.signals.error.connect(error)
    task.signals.completed.connect(completed)

    task.run()

    assert destination.read_bytes() == b"existing weights"
    error.assert_called_once()
    completed.assert_not_called()
    assert list(tmp_path.iterdir()) == [destination]


def test_legacy_download_matches_only_its_recorded_file(tmp_path):
    path = tmp_path / "Model - Version.safetensors"
    path.touch()
    database = DatabaseManager(str(tmp_path / "downloads.db"))
    try:
        assert database.record_download(
            {"id": 10}, {"id": 20}, str(path), 0,
            original_file_name="fp16.safetensors", file_sha256="AABB",
        )
        assert database.is_model_downloaded(
            10, 20, file_path=str(path), original_file_name="fp16.safetensors",
            file_sha256="aabb",
        )
        assert not database.is_model_downloaded(
            10, 20, file_path=str(path), original_file_name="fp32.safetensors",
            file_sha256="ccdd",
        )
    finally:
        database.conn.close()
