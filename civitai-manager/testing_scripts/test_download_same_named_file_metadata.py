from database import DatabaseManager
from download_manager import PostProcessTask


def test_download_records_distinct_file_ids_with_the_same_remote_name(tmp_path):
    database = DatabaseManager(str(tmp_path / "downloads.db"))
    model = {"id": 10, "name": "Model"}
    source_name = "weights.safetensors"
    version = {"id": 20, "name": "Version", "files": [
        {"id": 30, "name": source_name},
        {"id": 31, "name": source_name},
    ]}
    paths = {
        file_id: tmp_path / f"weights-{file_id}.safetensors"
        for file_id in (30, 31)
    }
    try:
        for file_id, path in paths.items():
            path.touch()
            PostProcessTask(database, model, version, str(path), 0, {
                "file_name": path.name,
                "original_file_name": source_name,
                "original_file_id": file_id,
            }).run()

        rows = database.conn.execute("SELECT api_file_id, path FROM files").fetchall()
        assert dict(rows) == {file_id: str(path) for file_id, path in paths.items()}
    finally:
        database.conn.close()
