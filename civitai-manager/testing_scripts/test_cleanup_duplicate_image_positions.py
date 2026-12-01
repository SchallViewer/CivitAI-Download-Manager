import os
import sqlite3
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path

from fix_cleanup_duplicate_image_positions import (
    apply_duplicate_deletions,
    main,
    plan_duplicate_deletions,
)
from database import DatabaseManager
from image_storage import get_model_images_dir


class DuplicateImagePositionCleanupTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)
        self.images_dir = self.root / "civitai-manager" / "images"
        self.images_dir.mkdir(parents=True)
        self.outside_dir = self.root / "images"
        self.outside_dir.mkdir()
        self.connection = sqlite3.connect(":memory:")
        self.connection.executescript(
            """
            CREATE TABLE images (
                id INTEGER PRIMARY KEY,
                version_id INTEGER,
                position INTEGER,
                local_path TEXT
            );
            CREATE TABLE legacy_model_images (
                id INTEGER PRIMARY KEY,
                model_id INTEGER,
                position INTEGER,
                local_path TEXT
            );
            """
        )

    def tearDown(self):
        self.connection.close()
        self.temp_dir.cleanup()

    def _touch(self, path):
        path.write_bytes(b"image")
        return str(path)

    def test_prefers_existing_canonical_file_then_any_existing_then_lowest_id(self):
        canonical = self._touch(self.images_dir / "canonical.jpg")
        outside = self._touch(self.outside_dir / "outside.jpg")
        self.connection.executemany(
            "INSERT INTO images VALUES (?, ?, ?, ?)",
            [
                (1, 100, 0, outside),
                (2, 100, 0, canonical),
                (3, 100, 1, str(self.root / "missing.jpg")),
                (4, 100, 1, outside),
                (5, 100, 2, str(self.root / "missing-a.jpg")),
                (6, 100, 2, str(self.root / "missing-b.jpg")),
                (7, 100, 3, canonical),
            ],
        )
        self.connection.executemany(
            "INSERT INTO legacy_model_images VALUES (?, ?, ?, ?)",
            [
                (8, 200, 0, str(self.root / "missing-legacy.jpg")),
                (9, 200, 0, canonical),
            ],
        )

        plans = plan_duplicate_deletions(
            self.connection,
            canonical_images_dir=self.images_dir,
        )

        summary = {
            (plan["table"], plan["owner_id"], plan["position"]):
                (plan["keep_id"], plan["delete_ids"])
            for plan in plans
        }
        self.assertEqual(summary[("images", 100, 0)], (2, [1]))
        self.assertEqual(summary[("images", 100, 1)], (4, [3]))
        self.assertEqual(summary[("images", 100, 2)], (5, [6]))
        self.assertEqual(summary[("legacy_model_images", 200, 0)], (9, [8]))

        deleted_count = apply_duplicate_deletions(self.connection, plans)
        self.assertEqual(deleted_count, 4)
        self.assertEqual(
            self.connection.execute(
                "SELECT id FROM images ORDER BY id"
            ).fetchall(),
            [(2,), (4,), (5,), (7,)],
        )
        self.assertEqual(
            self.connection.execute(
                "SELECT id FROM legacy_model_images ORDER BY id"
            ).fetchall(),
            [(9,)],
        )
        self.assertTrue(os.path.isfile(canonical))
        self.assertTrue(os.path.isfile(outside))

    def test_model_image_directories_share_the_canonical_root_and_normalization(self):
        first = get_model_images_dir("Queen of Spades tattoo", 57295)
        second = get_model_images_dir("Queen   of Spades tattoo", 57295)
        self.assertEqual(first, second)
        app_images_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "images")
        self.assertTrue(first.startswith(app_images_dir))
        self.assertTrue(first.endswith("Queen_of_Spades_tattoo_57295"))

    def test_store_image_updates_existing_position_and_enforces_ten_image_limit(self):
        database_path = self.root / "manager.db"
        db = DatabaseManager(str(database_path))
        try:
            self.assertTrue(db.store_model({"id": 501, "name": "Limit test"}))
            self.assertTrue(db.store_version({
                "id": 601,
                "modelId": 501,
                "name": "V1",
            }))

            self.assertTrue(db.store_image(501, 601, "url-0", "path-0", position=0))
            self.assertTrue(db.store_image(501, 601, "url-0-new", "path-0-new", position=0))
            images = db.get_version_images(601)
            self.assertEqual(
                images,
                [{
                    "id": images[0]["id"],
                    "url": "url-0-new",
                    "local_path": "path-0-new",
                    "position": 0,
                }],
            )

            for position in range(1, 10):
                self.assertTrue(db.store_image(
                    501, 601, f"url-{position}", f"path-{position}", position=position
                ))
            self.assertFalse(db.store_image(
                501, 601, "url-10", "path-10", position=10
            ))
            self.assertEqual(len(db.get_version_images(601)), 10)
        finally:
            db.conn.close()

    def test_cleanup_cli_is_dry_run_unless_apply_is_requested(self):
        database_path = self.root / "cleanup.db"
        connection = sqlite3.connect(database_path)
        connection.executescript(
            """
            CREATE TABLE images (
                id INTEGER PRIMARY KEY,
                version_id INTEGER,
                position INTEGER,
                local_path TEXT
            );
            CREATE TABLE legacy_model_images (
                id INTEGER PRIMARY KEY,
                model_id INTEGER,
                position INTEGER,
                local_path TEXT
            );
            INSERT INTO images VALUES (1, 100, 0, 'missing-a.jpg');
            INSERT INTO images VALUES (2, 100, 0, 'missing-b.jpg');
            """
        )
        connection.commit()
        connection.close()

        output = StringIO()
        with redirect_stdout(output):
            self.assertEqual(main(["--database", str(database_path)]), 0)
        self.assertIn("Dry run: 1 row(s) would be deleted.", output.getvalue())

        connection = sqlite3.connect(database_path)
        self.assertEqual(
            connection.execute("SELECT COUNT(*) FROM images").fetchone()[0],
            2,
        )
        connection.close()

        with redirect_stdout(StringIO()):
            self.assertEqual(main(["--database", str(database_path), "--apply"]), 0)
        connection = sqlite3.connect(database_path)
        self.assertEqual(
            connection.execute("SELECT COUNT(*) FROM images").fetchone()[0],
            1,
        )
        connection.close()

    def test_download_image_cache_updates_positions_without_duplicate_rows(self):
        database_path = self.root / "download.db"
        db = DatabaseManager(str(database_path))
        try:
            model = {
                "id": 701,
                "name": "Download image test",
                "type": "LORA",
                "creator": {"username": "Tester"},
                "tags": [],
            }
            version = {
                "id": 801,
                "modelId": 701,
                "name": "V1",
                "files": [],
            }
            self.assertTrue(db.store_model(model))
            self.assertTrue(db.store_version(version))
            self.assertTrue(db.store_image(701, 801, "url-0", None, position=0))
            self.assertTrue(db.store_image(701, 801, "url-1", None, position=1))

            for _ in range(2):
                self.assertTrue(db.save_downloaded_model(
                    model,
                    version,
                    image_paths=["cached-0.jpg", "cached-1.jpg"],
                ))

            images = db.get_version_images(801)
            self.assertEqual(len(images), 2)
            self.assertEqual(
                [(image["position"], image["local_path"]) for image in images],
                [(0, "cached-0.jpg"), (1, "cached-1.jpg")],
            )
        finally:
            db.conn.close()


if __name__ == "__main__":
    unittest.main()
