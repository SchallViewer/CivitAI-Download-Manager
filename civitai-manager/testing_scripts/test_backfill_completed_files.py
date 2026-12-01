import os
import tempfile
import unittest

from adapter_backfill_completed_files import backfill_completed_files
from database import DatabaseManager


class CompletedFileBackfillTests(unittest.TestCase):
    def test_backfills_reported_recovered_download_116(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            database_path = os.path.join(temp_dir, "test.db")
            db = DatabaseManager(database_path)
            db.store_model({"id": 13586, "name": "Recovered model"})
            db.store_version({
                "id": 135867,
                "modelId": 13586,
                "name": "Recovered version",
            })
            recovered_path = (
                "C:/Users/User/Desktop/ComfyUI/ComfyUI/models/loras"
                r"\add-detail-xl.safetensors"
            )
            db.conn.execute(
                """
                INSERT INTO downloads (
                    id, model_id, model_name, version, version_id,
                    original_file_name, file_path, file_size, status, file_sha256
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    116,
                    13586,
                    "Recovered model",
                    "Recovered version",
                    135867,
                    "add-detail-xl.safetensors",
                    recovered_path,
                    217.86913299560547,
                    "Completed",
                    "0D9BD1B873A7863E128B4672E3E245838858F71469A3CEC58123C16C06F83BD7",
                ),
            )
            db.conn.commit()
            db.conn.close()

            result = backfill_completed_files(database_path)
            self.assertEqual(result["inserted"], 1)

            db = DatabaseManager(database_path)
            row = db.conn.execute(
                "SELECT version_id, name, size_kb, sha256, path FROM files"
            ).fetchone()
            self.assertEqual(
                row,
                (
                    135867,
                    "add-detail-xl.safetensors",
                    217.86913299560547 * 1024,
                    "0D9BD1B873A7863E128B4672E3E245838858F71469A3CEC58123C16C06F83BD7",
                    recovered_path,
                ),
            )
            db.conn.close()

    def test_inserts_completed_download_files_once(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            database_path = os.path.join(temp_dir, "test.db")
            db = DatabaseManager(database_path)
            db.store_model({"id": 100, "name": "Model"})
            db.store_version({"id": 200, "modelId": 100, "name": "Version"})
            db.conn.executemany(
                """
                INSERT INTO downloads (
                    model_id, model_name, version, version_id, download_date,
                    original_file_name, file_path, file_size, status, file_sha256
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (100, "Model", "Version", 200, "2025-01-01", "model.safetensors",
                     os.path.join(temp_dir, "model.safetensors"), 2.5, "Completed", "ABC123"),
                    (100, "Model", "Version", 200, "2025-01-02", "failed.safetensors",
                     os.path.join(temp_dir, "failed.safetensors"), 1.0, "Failed", "DEF456"),
                    (999, "Missing version", "Unknown", 999, "2025-01-03", "orphan.safetensors",
                     os.path.join(temp_dir, "orphan.safetensors"), 1.0, "Completed", "ORPHAN"),
                ],
            )
            db.conn.commit()
            db.conn.close()

            first = backfill_completed_files(database_path)
            second = backfill_completed_files(database_path)

            self.assertEqual(first, {"inserted": 1, "skipped_orphan_versions": 1})
            self.assertEqual(second, {"inserted": 0, "skipped_orphan_versions": 1})
            db = DatabaseManager(database_path)
            row = db.conn.execute(
                "SELECT version_id, name, type, size_kb, is_primary, sha256, path "
                "FROM files"
            ).fetchone()
            self.assertEqual(
                row,
                (
                    200,
                    "model.safetensors",
                    "Model",
                    2560.0,
                    1,
                    "ABC123",
                    os.path.join(temp_dir, "model.safetensors"),
                ),
            )
            db.conn.close()


if __name__ == "__main__":
    unittest.main()
