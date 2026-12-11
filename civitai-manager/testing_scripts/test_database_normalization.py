from contextlib import redirect_stdout
from io import StringIO
import os
import sqlite3
import threading
import tempfile
import unittest

from database import DatabaseManager
from diagnostics_options import set_debug_enabled


class DatabaseNormalizationTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.temp_dir.name, "test.db")
        self.db = None
        set_debug_enabled("model_loading", False)

    def tearDown(self):
        set_debug_enabled("model_loading", False)
        if self.db is not None:
            self.db.conn.close()
        self.temp_dir.cleanup()

    def test_fresh_database_has_normalized_schema_and_foreign_keys(self):
        self.db = DatabaseManager(self.db_path)
        tables = {
            row[0] for row in self.db.conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }
        self.assertIn("creators", tables)
        self.assertIn("model_tags", tables)
        self.assertIn("model_commercial_uses", tables)
        self.assertIn("legacy_model_images", tables)
        self.assertEqual(self.db.conn.execute("PRAGMA foreign_keys").fetchone()[0], 1)

    def test_schema_less_populated_database_is_migrated_not_reset(self):
        conn = sqlite3.connect(self.db_path)
        conn.execute("""CREATE TABLE models (
            model_id INTEGER PRIMARY KEY, name TEXT, type TEXT, base_model TEXT,
            creator TEXT, url TEXT, description TEXT, tags TEXT,
            published_at TEXT, updated_at TEXT, metadata TEXT
        )""")
        conn.execute("""CREATE TABLE versions (
            version_id INTEGER PRIMARY KEY, model_id INTEGER, name TEXT,
            base_model TEXT, published_at TEXT, updated_at TEXT,
            trained_words TEXT, metadata TEXT
        )""")
        conn.execute("""CREATE TABLE downloads (
            id INTEGER PRIMARY KEY, model_id INTEGER, model_name TEXT,
            model_type TEXT, version TEXT, version_id INTEGER, main_tag TEXT,
            download_date TEXT, original_file_name TEXT, file_path TEXT,
            file_size REAL, status TEXT, file_sha256 TEXT
        )""")
        conn.execute(
            "INSERT INTO models VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (11, "Legacy", "LORA", "SDXL", "Alice", "url", "desc",
             "", "2024", "2025",
             '{"creator":{"username":"Alice","image":"avatar.png"},"tags":["From Raw"]}'),
        )
        conn.execute(
            "INSERT INTO versions VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (21, 11, "V1", "SDXL", "2024", "2025", "",
             '{"trainedWords":["raw-word","raw-word"]}'),
        )
        conn.execute(
            "INSERT INTO downloads (model_id, model_name, version_id, file_path, status) "
            "VALUES (?, ?, ?, ?, ?)",
            (11, "Legacy", 21, "/legacy/model.safetensors", "Completed"),
        )
        conn.commit()
        conn.close()

        self.db = DatabaseManager(self.db_path)
        self.assertEqual(self.db.conn.execute(
            "SELECT COUNT(*) FROM models"
        ).fetchone()[0], 1)
        self.assertEqual(self.db.conn.execute(
            "SELECT COUNT(*) FROM downloads"
        ).fetchone()[0], 1)
        self.assertEqual(self.db.conn.execute(
            "SELECT COUNT(*) FROM model_tags"
        ).fetchone()[0], 1)
        self.assertEqual(self.db.conn.execute(
            "SELECT COUNT(*) FROM version_trained_words"
        ).fetchone()[0], 2)
        self.assertEqual(self.db.conn.execute(
            "PRAGMA foreign_key_check"
        ).fetchall(), [])

    def test_schema_version_4_migration_preserves_history_and_archives_images(self):
        conn = sqlite3.connect(self.db_path)
        conn.execute("""CREATE TABLE models (
            model_id INTEGER PRIMARY KEY, name TEXT, type TEXT, base_model TEXT,
            creator TEXT, url TEXT, description TEXT, tags TEXT,
            published_at TEXT, updated_at TEXT, metadata TEXT
        )""")
        conn.execute("""CREATE TABLE versions (
            version_id INTEGER PRIMARY KEY, model_id INTEGER, name TEXT,
            base_model TEXT, published_at TEXT, updated_at TEXT,
            trained_words TEXT, metadata TEXT
        )""")
        conn.execute("""CREATE TABLE files (
            id INTEGER PRIMARY KEY, version_id INTEGER, name TEXT, type TEXT,
            size REAL, download_url TEXT, format TEXT, sha256 TEXT, path TEXT
        )""")
        conn.execute("""CREATE TABLE images (
            id INTEGER PRIMARY KEY, model_id INTEGER, version_id INTEGER,
            url TEXT, local_path TEXT, position INTEGER, is_gif INTEGER
        )""")
        conn.execute("""CREATE TABLE downloads (
            id INTEGER PRIMARY KEY, model_id INTEGER, model_name TEXT,
            model_type TEXT, version TEXT, version_id INTEGER, main_tag TEXT,
            download_date TEXT, original_file_name TEXT, file_path TEXT,
            file_size REAL, status TEXT, file_sha256 TEXT
        )""")
        conn.execute("""CREATE TABLE schema_meta (
            key TEXT PRIMARY KEY, value TEXT
        )""")
        conn.execute("INSERT INTO schema_meta VALUES ('schema_version', '4')")
        conn.execute(
            "INSERT INTO models VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (10, "Legacy", "LORA", "SDXL", "Alice", "url", "desc",
             '["Meme", "Style"]', "2024", "2025", '{"creator":{"username":"Alice","image":"x"}}'),
        )
        conn.execute(
            "INSERT INTO versions VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (20, 10, "V1", "SDXL", "2024", "2025", '["word", "word"]', '{}'),
        )
        conn.execute(
            "INSERT INTO files VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (30, 20, "model.safetensors", "Model", 2048, "url", "SafeTensor", "ABC", "/legacy/model.safetensors"),
        )
        conn.execute(
            "INSERT INTO images VALUES (?, ?, ?, ?, ?, ?, ?)",
            (40, 10, None, "model.jpg", "/legacy/model.jpg", 0, 0),
        )
        conn.execute(
            "INSERT INTO downloads VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (50, 10, "Legacy", "LORA", "V1", 20, "meme", "2025", "model.safetensors",
             "/legacy/model.safetensors", 2.0, "Completed", "ABC"),
        )
        conn.commit()
        conn.close()

        self.db = DatabaseManager(self.db_path)
        self.assertEqual(self.db.conn.execute("SELECT COUNT(*) FROM models").fetchone()[0], 1)
        self.assertEqual(self.db.conn.execute("SELECT COUNT(*) FROM downloads").fetchone()[0], 1)
        self.assertEqual(self.db.conn.execute("SELECT COUNT(*) FROM legacy_model_images").fetchone()[0], 1)
        self.assertEqual(self.db.conn.execute("SELECT COUNT(*) FROM version_trained_words").fetchone()[0], 2)
        self.assertEqual(self.db.conn.execute("SELECT COUNT(*) FROM legacy_file_paths").fetchone()[0], 1)
        self.assertEqual(self.db.conn.execute("PRAGMA foreign_key_check").fetchall(), [])

    def test_normalized_model_collections_and_patch_behavior(self):
        self.db = DatabaseManager(self.db_path)
        db = self.db
        model = {
            "id": 100,
            "name": "Normalized",
            "creator": {"username": "Alice", "image": "avatar.png"},
            "tags": ["Style", {"name": "style"}, {"name": "Meme"}],
            "allowCommercialUse": ["Sell", "Rent"],
        }
        self.assertTrue(db.store_model(model))
        self.assertTrue(db.store_version({
            "id": 200,
            "modelId": 100,
            "name": "V1",
            "trainedWords": ["a", "a", "b"],
        }))

        creator_count = db.conn.execute(
            "SELECT COUNT(*) FROM creators"
        ).fetchone()[0]
        tag_rows = db.conn.execute(
            "SELECT t.name FROM model_tags mt JOIN tags t ON t.tag_id=mt.tag_id "
            "WHERE mt.model_id=? ORDER BY mt.position",
            (100,),
        ).fetchall()
        commercial = db.conn.execute(
            "SELECT use_name FROM model_commercial_uses WHERE model_id=? ORDER BY position",
            (100,),
        ).fetchall()
        words = db.conn.execute(
            "SELECT word FROM version_trained_words WHERE version_id=? ORDER BY position",
            (200,),
        ).fetchall()

        self.assertEqual(creator_count, 1)
        self.assertEqual([row[0] for row in tag_rows], ["Style", "Meme"])
        self.assertEqual([row[0] for row in commercial], ["Sell", "Rent"])
        self.assertEqual([row[0] for row in words], ["a", "a", "b"])

        self.assertTrue(db.store_model({"id": 100, "name": None, "tags": []}))
        self.assertTrue(db.store_version({"id": 200, "modelId": 100, "trainedWords": []}))
        self.assertEqual(db.conn.execute(
            "SELECT COUNT(*) FROM model_tags WHERE model_id=?", (100,)
        ).fetchone()[0], 0)
        self.assertEqual(db.conn.execute(
            "SELECT COUNT(*) FROM version_trained_words WHERE version_id=?", (200,)
        ).fetchone()[0], 0)

    def test_save_downloaded_model_creates_model_version_before_files(self):
        self.db = DatabaseManager(self.db_path)
        db = self.db
        model = {"id": 500, "name": "New Model", "type": "LORA", "tags": ["meme"]}
        version = {
            "id": 600,
            "name": "New Version",
            "files": [{
                "id": 700,
                "name": "new-model.safetensors",
                "type": "Model",
                "sizeKB": 2048,
                "format": "SafeTensor",
                "downloadUrl": "https://example.test/model",
                "primary": True,
                "hashes": {"SHA256": "ABC123"},
            }],
        }
        self.assertTrue(db.save_downloaded_model(
            model,
            version,
            file_path="/tmp/new-model.safetensors",
        ))
        self.assertEqual(db.conn.execute(
            "SELECT COUNT(*) FROM models WHERE model_id=?", (500,)
        ).fetchone()[0], 1)
        self.assertEqual(db.conn.execute(
            "SELECT COUNT(*) FROM versions WHERE version_id=?", (600,)
        ).fetchone()[0], 1)
        file_row = db.conn.execute(
            "SELECT version_id, sha256, path FROM files WHERE api_file_id=?",
            (700,),
        ).fetchone()
        self.assertEqual(file_row, (600, "ABC123", "/tmp/new-model.safetensors"))
        self.assertEqual(db.conn.execute("PRAGMA foreign_key_check").fetchall(), [])

    def test_transaction_lock_prevents_concurrent_download_commit_from_rollback(self):
        self.db = DatabaseManager(self.db_path)
        db = self.db
        self.assertTrue(db.begin_transaction())
        entered = threading.Event()
        completed = threading.Event()
        result = []

        def record_download():
            entered.set()
            try:
                result.append(db.record_download(
                    {"id": 800, "name": "Concurrent model", "type": "LORA"},
                    {"id": 900, "name": "Concurrent version"},
                    "concurrent.safetensors",
                    1,
                ))
            finally:
                completed.set()

        worker = threading.Thread(target=record_download)
        worker.start()
        self.assertTrue(entered.wait(2))
        self.assertFalse(completed.wait(0.1))
        self.assertTrue(db.rollback_transaction())
        self.assertTrue(completed.wait(2))
        worker.join(timeout=2)

        self.assertFalse(worker.is_alive())
        self.assertEqual(result, [True])
        self.assertTrue(db.has_download_record(800, 900))

    def test_rollback_after_commit_returns_false(self):
        self.db = DatabaseManager(self.db_path)

        self.assertTrue(self.db.begin_transaction())
        self.assertTrue(self.db.commit_transaction())
        self.assertFalse(self.db.rollback_transaction())

    def test_downloaded_models_use_normalized_name_and_only_completed_rows(self):
        self.db = DatabaseManager(self.db_path)
        db = self.db
        self.assertTrue(db.store_model({
            "id": 1000,
            "name": "Normalized name",
            "type": "LORA",
            "creator": {"username": "Normalized creator"},
            "tags": ["Normalized tag"],
            "modelVersions": [{"id": 2000, "name": "Stale nested version"}],
        }))
        self.assertTrue(db.store_version({
            "id": 2000,
            "modelId": 1000,
            "name": "Version",
            "trainedWords": ["normalized word"],
            "files": [{
                "id": 3000,
                "name": "normalized.safetensors",
                "type": "Model",
                "sizeKB": 2048,
                "downloadUrl": "https://example.test/normalized",
                "hashes": {"SHA256": "normalized-hash"},
                "primary": True,
            }],
            "images": [{"url": "https://example.test/normalized.png"}],
        }))
        self.assertTrue(db.store_image(
            1000, 2000, "https://example.test/normalized.png",
            None, position=0,
        ))
        db.conn.execute(
            "UPDATE models SET raw_json=? WHERE model_id=?",
            ('{"id":1000,"name":"Stale JSON name","type":"Checkpoint","tags":["Stale tag"]}', 1000),
        )
        db.conn.execute(
            "UPDATE versions SET raw_json=? WHERE version_id=?",
            (
                '{"id":2000,"name":"Stale JSON version","trainedWords":["stale word"],'
                '"files":[{"id":3000,"name":"stale.safetensors","sizeKB":1}],'
                '"images":[{"url":"https://example.test/stale.png"}]}',
                2000,
            ),
        )
        db.conn.execute(
            """
            INSERT INTO downloads (model_id, model_name, version, version_id, status)
            VALUES (?, ?, ?, ?, ?)
            """,
            (1000, "Historical name", "Version", 2000, "Completed"),
        )
        db.conn.execute(
            """
            INSERT INTO downloads (model_id, model_name, version, version_id, status)
            VALUES (?, ?, ?, ?, ?)
            """,
            (1000, "Imported snapshot", "Version", 2000, "Imported"),
        )
        db.conn.commit()

        debug_log = StringIO()
        set_debug_enabled("model_loading", True)
        with redirect_stdout(debug_log):
            entries = db.get_downloaded_models()
        set_debug_enabled("model_loading", False)
        self.assertEqual(len(entries), 1)
        self.assertIn("name_source=models.name", debug_log.getvalue())
        self.assertEqual(entries[0]["metadata"]["name"], "Normalized name")
        self.assertEqual(entries[0]["metadata"]["type"], "LORA")
        self.assertEqual(entries[0]["metadata"]["tags"], ["Normalized tag"])
        self.assertEqual(
            entries[0]["metadata"]["creator"]["username"],
            "Normalized creator",
        )
        self.assertEqual(
            entries[0]["metadata"]["modelVersions"][0]["name"],
            "Version",
        )
        self.assertEqual(
            entries[0]["metadata"]["modelVersions"][0]["files"][0]["name"],
            "normalized.safetensors",
        )

        versions = db.get_model_versions(1000)
        self.assertEqual(versions[0]["name"], "Version")
        self.assertEqual(versions[0]["trainedWords"], ["normalized word"])
        self.assertEqual(versions[0]["files"][0]["name"], "normalized.safetensors")
        self.assertEqual(versions[0]["files"][0]["sizeKB"], 2048)
        self.assertEqual(
            versions[0]["files"][0]["hashes"]["SHA256"],
            "normalized-hash",
        )
        self.assertEqual(
            versions[0]["images"][0]["url"],
            "https://example.test/normalized.png",
        )

    def test_model_loader_logs_when_raw_json_name_is_last_resort(self):
        self.db = DatabaseManager(self.db_path)
        db = self.db
        db.conn.execute(
            "INSERT INTO models (model_id, type, raw_json) VALUES (?, ?, ?)",
            (1001, "LORA", '{"id":1001,"name":"JSON fallback name"}'),
        )
        self.assertTrue(db.store_version({
            "id": 2001,
            "modelId": 1001,
            "name": "Version",
        }))
        db.conn.execute(
            """
            INSERT INTO downloads (model_id, version_id, status)
            VALUES (?, ?, ?)
            """,
            (1001, 2001, "Completed"),
        )
        db.conn.commit()

        debug_log = StringIO()
        set_debug_enabled("model_loading", True)
        with redirect_stdout(debug_log):
            entries = db.get_downloaded_models()
        set_debug_enabled("model_loading", False)

        self.assertEqual(entries[0]["model_name"], "JSON fallback name")
        self.assertIn("name_source=raw_json", debug_log.getvalue())
        self.assertIn("[LAST RESORT] name=raw_json", debug_log.getvalue())

    def test_recovery_stores_api_files_and_matches_recovered_path(self):
        self.db = DatabaseManager(self.db_path)
        db = self.db
        self.assertTrue(db.store_model({"id": 800, "name": "Recovered"}))
        recovered_version = {
            "id": 900,
            "modelId": 800,
            "name": "Recovered Version",
            "files": [
                {
                    "id": 901,
                    "name": "recovered.safetensors",
                    "type": "Model",
                    "sizeKB": 1024,
                    "format": "SafeTensor",
                    "hashes": {"SHA256": "RECOVERED"},
                },
                {
                    "id": 902,
                    "name": "other.safetensors",
                    "type": "Model",
                    "sizeKB": 2048,
                    "format": "SafeTensor",
                    "hashes": {"SHA256": "OTHER"},
                },
            ],
        }
        self.assertTrue(db.store_version(
            recovered_version,
            file_path="/models/recovered.safetensors",
            file_sha256="RECOVERED",
            original_file_name="recovered.safetensors",
        ))
        rows = db.conn.execute(
            "SELECT api_file_id, path FROM files WHERE version_id=? ORDER BY api_file_id",
            (900,),
        ).fetchall()
        self.assertEqual(rows, [
            (901, "/models/recovered.safetensors"),
            (902, None),
        ])
        self.assertEqual(db.conn.execute("PRAGMA foreign_key_check").fetchall(), [])

    def test_delete_version_preserves_download_history(self):
        self.db = DatabaseManager(self.db_path)
        db = self.db
        db.store_model({"id": 300, "name": "DeleteMe", "tags": ["Meme"]})
        db.store_version({"id": 400, "modelId": 300, "name": "V"})
        db.record_download(
            {"id": 300, "name": "DeleteMe", "type": "LORA", "tags": ["Meme"]},
            {"id": 400, "name": "V"},
            "/tmp/model.safetensors",
            1.0,
            original_file_name="model.safetensors",
        )
        summary = db.delete_model_version(300, 400)
        self.assertTrue(summary["history_marked"] >= 0)
        self.assertEqual(db.conn.execute(
            "SELECT status FROM downloads WHERE model_id=? AND version_id=?", (300, 400)
        ).fetchone()[0], "Deleted")
        self.assertEqual(db.conn.execute(
            "SELECT COUNT(*) FROM versions WHERE version_id=?", (400,)
        ).fetchone()[0], 0)

    def test_renaming_model_updates_download_rows_and_rejects_casefold_duplicates(self):
        self.db = DatabaseManager(self.db_path)
        db = self.db
        db.store_model({"id": 501, "name": "First"})
        db.store_model({"id": 502, "name": "Already Used"})
        db.store_version({"id": 601, "modelId": 501, "name": "V1"})
        db.conn.executemany(
            """
            INSERT INTO downloads (model_id, model_name, version_id, file_path, status)
            VALUES (?, ?, ?, ?, 'Completed')
            """,
            [
                (501, "First", 601, "/models/one.safetensors"),
                (501, "First", 601, "/models/two.safetensors"),
            ],
        )
        db.conn.commit()

        self.assertEqual(db.rename_model(501, "Renamed"), (True, None))
        self.assertEqual(
            db.conn.execute(
                "SELECT name FROM models WHERE model_id=501"
            ).fetchone()[0],
            "Renamed",
        )
        self.assertEqual(
            db.conn.execute(
                "SELECT DISTINCT model_name FROM downloads WHERE model_id=501"
            ).fetchall(),
            [("Renamed",)],
        )
        success, error = db.rename_model(501, " already USED ")
        self.assertFalse(success)
        self.assertIn("already in use", error)
        self.assertEqual(
            db.conn.execute(
                "SELECT name FROM models WHERE model_id=501"
            ).fetchone()[0],
            "Renamed",
        )

    def test_updating_main_tag_preserves_other_tags_and_updates_downloads(self):
        self.db = DatabaseManager(self.db_path)
        db = self.db
        db.store_model({"id": 701, "name": "Tagged", "tags": ["Other", "Style"]})
        db.store_version({"id": 801, "modelId": 701, "name": "V1"})
        db.conn.executemany(
            """
            INSERT INTO downloads (model_id, model_name, version_id, main_tag, status)
            VALUES (701, 'Tagged', 801, 'Other', 'Completed')
            """,
            [(), ()],
        )
        db.conn.commit()

        self.assertEqual(db.update_main_tag(701, "Concept"), (True, None))
        self.assertEqual(
            db.get_model_tags(701),
            ["Concept", "Other", "Style"],
        )
        self.assertEqual(
            db.conn.execute(
                "SELECT DISTINCT main_tag FROM downloads WHERE model_id=701"
            ).fetchall(),
            [("Concept",)],
        )
        self.assertEqual(
            db.conn.execute(
                "SELECT COUNT(*) FROM tags WHERE name_key='concept'"
            ).fetchone()[0],
            1,
        )

    def test_deleting_image_compacts_positions_without_losing_shared_files(self):
        self.db = DatabaseManager(self.db_path)
        db = self.db
        db.store_model({"id": 901, "name": "Images"})
        db.store_version({"id": 1001, "modelId": 901, "name": "V1"})
        db.store_image(901, 1001, None, "/images/first.jpg", position=0)
        db.store_image(901, 1001, None, "/images/shared.jpg", position=1)
        db.store_image(901, 1001, None, "/images/shared.jpg", position=2)
        image_id = db.get_version_images(1001)[1]["id"]

        deleted, path = db.delete_version_image(image_id, 1001)
        self.assertTrue(deleted)
        self.assertEqual(path, "/images/shared.jpg")
        self.assertTrue(db.is_image_path_referenced(path))
        self.assertEqual(
            [image["position"] for image in db.get_version_images(1001)],
            [0, 1],
        )
        remaining_id = db.get_version_images(1001)[1]["id"]
        self.assertEqual(db.delete_version_image(remaining_id, 1001), (True, path))
        self.assertFalse(db.is_image_path_referenced(path))

    def test_renaming_downloaded_file_updates_only_exact_file_rows(self):
        self.db = DatabaseManager(self.db_path)
        db = self.db
        db.store_model({"id": 1101, "name": "Files"})
        db.store_version({
            "id": 1201,
            "modelId": 1101,
            "name": "V1",
            "files": [
                {"id": 1301, "name": "one.safetensors", "type": "Model"},
                {"id": 1302, "name": "two.safetensors", "type": "Model"},
            ],
        })
        db.conn.execute(
            "UPDATE files SET path=? WHERE api_file_id=1301",
            ("/models/one.safetensors",),
        )
        db.conn.execute(
            "UPDATE files SET path=? WHERE api_file_id=1302",
            ("/models/two.safetensors",),
        )
        db.conn.executemany(
            """
            INSERT INTO downloads (model_id, model_name, version_id, file_path, status)
            VALUES (1101, 'Files', 1201, ?, 'Completed')
            """,
            [("/models/one.safetensors",), ("/models/two.safetensors",)],
        )
        db.conn.commit()

        self.assertTrue(db.rename_downloaded_file(
            1101,
            1201,
            "/models/one.safetensors",
            "/models/renamed.safetensors",
            "one.safetensors",
            "renamed.safetensors",
        ))
        self.assertEqual(
            db.conn.execute(
                "SELECT name, path FROM files WHERE version_id=1201 ORDER BY api_file_id"
            ).fetchall(),
            [
                ("renamed.safetensors", "/models/renamed.safetensors"),
                ("two.safetensors", "/models/two.safetensors"),
            ],
        )
        self.assertEqual(
            db.conn.execute(
                "SELECT file_path FROM downloads WHERE version_id=1201 ORDER BY id"
            ).fetchall(),
            [("/models/renamed.safetensors",), ("/models/two.safetensors",)],
        )


if __name__ == "__main__":
    unittest.main()
