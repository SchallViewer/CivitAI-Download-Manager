import os
import sqlite3
import tempfile
import unittest
from io import BytesIO
from urllib.parse import parse_qs, urlparse
from unittest.mock import Mock, patch

from PIL import Image
from PyQt5.QtWidgets import QApplication, QPushButton
import requests

from api import CivitaiAPI
from database import DatabaseManager
from model_recovery import MAX_IMAGE_AREA, RecoveryResultsDialog, RecoveryWorker
from ui_helpers import ImageLoaderThread


class CivitaiApiUrlTests(unittest.TestCase):
    @patch("api.requests.get")
    def test_multi_filters_repeat_parameters_and_query_omits_page(self, request):
        response = Mock()
        response.json.return_value = {"items": [], "metadata": {}}
        request.return_value = response
        api = CivitaiAPI()

        api.search_models(
            query="red hair & blue eyes",
            model_type=["Checkpoint", "LORA"],
            base_model=["SDXL 1.0", "Pony"],
            page=2,
            cursor="cursor|value",
        )

        url = request.call_args.args[0]
        params = request.call_args.kwargs["params"]
        prepared_url = requests.Request("GET", url, params=params).prepare().url
        query = parse_qs(urlparse(prepared_url).query)
        self.assertEqual(query["types"], ["Checkpoint", "LORA"])
        self.assertEqual(query["baseModels"], ["SDXL 1.0", "Pony"])
        self.assertEqual(query["query"], ["red hair & blue eyes"])
        self.assertEqual(query["cursor"], ["cursor|value"])
        self.assertNotIn("page", query)

    @patch("api.requests.get")
    def test_hash_path_is_escaped_as_one_segment(self, request):
        response = Mock()
        response.json.return_value = {"id": 456}
        request.return_value = response

        CivitaiAPI().get_model_version_by_hash("hash/with space")

        self.assertEqual(
            request.call_args.args[0],
            "https://civitai.com/api/v1/model-versions/by-hash/hash%2Fwith%20space",
        )

    @patch("api.requests.get")
    def test_keyword_search_omits_page_on_first_request(self, request):
        response = Mock()
        response.json.return_value = {"items": [], "metadata": {}}
        request.return_value = response

        CivitaiAPI().search_models(query="first page", page=5)

        params = request.call_args.kwargs["params"]
        self.assertIn("query", params)
        self.assertNotIn("page", params)


class RecoveryImageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_existing_preview_skips_civitai_lookup(self):
        with tempfile.NamedTemporaryFile() as preview:
            worker = RecoveryWorker([], None, "")
            worker.db_manager = Mock()
            worker.db_manager.get_download_record_by_hash.return_value = {
                "images": [preview.name],
            }
            worker.query_model_by_hash = Mock()

            result = worker.recover_missing_images("A" * 64)

            self.assertEqual(result, "Preview images already available")
            worker.query_model_by_hash.assert_not_called()

    def test_missing_preview_is_recovered_for_registered_model(self):
        worker = RecoveryWorker([], None, "")
        worker.db_manager = Mock()
        worker.db_manager.get_download_record_by_hash.return_value = {
            "model_id": 123,
            "version_id": 456,
            "model_metadata": {"id": 123, "name": "Test Model"},
            "images": [],
        }
        version_data = {"modelId": 123, "id": 456, "images": []}
        worker.query_model_by_hash = Mock(return_value=version_data)
        worker.download_images = Mock(return_value=[os.path.join("images", "image_0.jpg")])

        result = worker.recover_missing_images("B" * 64)

        self.assertEqual(result, "Recovered 1 preview image(s)")
        worker.download_images.assert_called_once_with(
            {"id": 123, "name": "Test Model"}, version_data, 123, 456
        )

    def test_partial_preview_set_is_recovered(self):
        with tempfile.NamedTemporaryFile() as preview:
            worker = RecoveryWorker([], None, "")
            worker.db_manager = Mock()
            worker.db_manager.get_download_record_by_hash.return_value = {
                "model_id": 123,
                "version_id": 456,
                "model_metadata": {"id": 123, "name": "Test Model"},
                "images": [preview.name, os.path.join("missing", "preview.jpg")],
            }
            worker.query_model_by_hash = Mock(
                return_value={"modelId": 123, "id": 456, "images": []}
            )
            worker.download_images = Mock(return_value=["restored.jpg"])

            result = worker.recover_missing_images("C" * 64)

            self.assertEqual(result, "Recovered 1 preview image(s)")
            worker.query_model_by_hash.assert_called_once_with("C" * 64)

    def test_database_finds_model_and_preview_paths_by_hash(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            database = DatabaseManager(os.path.join(temp_dir, "test.db"))
            try:
                with database.conn:
                    database.conn.execute(
                        "INSERT INTO models (model_id, raw_json) VALUES (?, ?)",
                        (123, '{"name": "Test Model"}'),
                    )
                    database.conn.execute(
                        "INSERT INTO versions (version_id, model_id, raw_json) VALUES (?, ?, ?)",
                        (456, 123, '{"id": 456}'),
                    )
                    database.conn.execute(
                        "INSERT INTO downloads (model_id, version_id, file_sha256) VALUES (?, ?, ?)",
                        (123, 456, "ABCDEF"),
                    )
                    database.conn.execute(
                        "INSERT INTO images (version_id, local_path, position) VALUES (?, ?, ?)",
                        (456, "preview.jpg", 0),
                    )

                record = database.get_download_record_by_hash("abcdef")

                self.assertEqual(record["model_id"], 123)
                self.assertEqual(record["version_id"], 456)
                self.assertEqual(record["model_metadata"]["name"], "Test Model")
                self.assertEqual(record["images"], ["preview.jpg"])
            finally:
                database.conn.close()

    def test_downloaded_model_uses_existing_image_when_database_has_stale_path(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            database = DatabaseManager(os.path.join(temp_dir, "test.db"))
            valid_image = os.path.join(temp_dir, "image_0.png")
            with open(valid_image, "wb") as image:
                image.write(b"image")

            try:
                with database.conn:
                    database.conn.execute(
                        "INSERT INTO models (model_id, name, raw_json) VALUES (?, ?, ?)",
                        (123, "Test Model", '{"id": 123, "name": "Test Model"}'),
                    )
                    database.conn.execute(
                        "INSERT INTO versions (version_id, model_id, name, raw_json) VALUES (?, ?, ?, ?)",
                        (456, 123, "Test Version", '{"id": 456}'),
                    )
                    database.conn.execute(
                        "INSERT INTO downloads (model_id, version_id, status) VALUES (?, ?, ?)",
                        (123, 456, "Completed"),
                    )
                    database.conn.execute(
                        "INSERT INTO images (version_id, local_path, position) VALUES (?, ?, ?)",
                        (456, os.path.join(temp_dir, "image_0.jpg"), 0),
                    )
                    database.conn.execute(
                        "INSERT INTO images (version_id, local_path, position) VALUES (?, ?, ?)",
                        (456, valid_image, 1),
                    )

                details = database.find_downloaded_model(123, 456)
                downloaded_models = database.get_downloaded_models()

                self.assertEqual(details["images"], [valid_image])
                self.assertEqual(downloaded_models[0]["images"], [valid_image])
            finally:
                database.conn.close()

    def test_recovered_images_use_download_directory_and_compression_limit(self):
        source = BytesIO()
        Image.new("RGB", (600, 400), "red").save(source, format="PNG")
        response = Mock(
            content=source.getvalue(),
            headers={"content-type": "image/png"},
        )
        db_manager = Mock()
        db_manager.get_version_images.return_value = []
        db_manager.store_image.return_value = True
        worker = RecoveryWorker([], db_manager, "")

        with tempfile.TemporaryDirectory() as working_dir:
            image_directory = os.path.join(
                working_dir, "images", "Test_Model_123"
            )
            with patch(
                "recovery_parts.image_mixin.get_model_images_dir",
                return_value=image_directory,
            ):
                with patch("model_recovery.requests.get", return_value=response):
                    image_paths = worker.download_images(
                        {"id": 123, "name": "Test Model", "images": []},
                        {
                            "images": [
                                {"url": "https://example.test/preview.png"}
                            ]
                        },
                        123,
                        456,
                    )

            expected_path = os.path.join(
                working_dir, "images", "Test_Model_123", "image_0.png"
            )
            self.assertEqual(image_paths, [expected_path])
            with Image.open(expected_path) as recovered:
                self.assertLessEqual(recovered.width * recovered.height, MAX_IMAGE_AREA)

    def test_html_export_finds_templates_from_recovery_parts(self):
        worker = RecoveryWorker([], None, "")
        with tempfile.TemporaryDirectory() as output_dir:
            with patch(
                "recovery_parts.image_mixin.tempfile.gettempdir",
                return_value=output_dir,
            ):
                html_file = worker.export_html_visualizer({})

            self.assertTrue(os.path.isfile(html_file))

    def test_run_uses_private_connection_and_closes_it_on_early_exits(self):
        with tempfile.TemporaryDirectory() as working_dir:
            database = DatabaseManager(os.path.join(working_dir, "test.db"))
            try:
                for api_accessible in (False, True):
                    with self.subTest(api_accessible=api_accessible):
                        worker = RecoveryWorker([], database, "")
                        worker_connections = []

                        def check_api_status():
                            worker_connections.append(worker.db_manager)
                            return api_accessible

                        worker.check_api_status = check_api_status
                        worker.find_model_files = Mock(return_value=[])
                        results = []
                        worker.recovery_finished.connect(results.append)

                        worker.run()

                        self.assertEqual(len(worker_connections), 1)
                        recovery_database = worker_connections[0]
                        self.assertIsNot(recovery_database, database)
                        self.assertEqual(recovery_database.db_path, database.db_path)
                        self.assertIs(worker.db_manager, database)
                        self.assertEqual(database.conn.execute("SELECT 1").fetchone(), (1,))
                        with self.assertRaises(sqlite3.ProgrammingError):
                            recovery_database.conn.execute("SELECT 1")
                        self.assertEqual(results[0]["success"], api_accessible)
            finally:
                database.conn.close()


class RecoveryResultsDialogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_successful_recovery_has_no_post_commit_rollback_button(self):
        dialog = RecoveryResultsDialog({"success": True, "successful": 1})
        try:
            button_labels = [
                button.text() for button in dialog.findChildren(QPushButton)
            ]
            self.assertFalse(any("Rollback" in label for label in button_labels))
        finally:
            dialog.close()


class ImageLoaderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_existing_local_path_loads_without_http_request(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            image_path = os.path.join(temp_dir, "preview.jpg")
            with open(image_path, "wb") as image:
                image.write(b"local-image-data")

            loaded = []
            thread = ImageLoaderThread(image_path, object())
            thread.image_loaded.connect(
                lambda source, data, target: loaded.append((source, data))
            )

            with patch("ui_helpers.requests.get") as request:
                thread.run()

            request.assert_not_called()
            self.assertEqual(loaded, [(image_path, b"local-image-data")])

    def test_missing_windows_path_is_not_sent_to_http_client(self):
        windows_path = r"C:\models\missing\image.jpg"
        thread = ImageLoaderThread(windows_path, object())

        with patch("ui_helpers.requests.get") as request:
            thread.run()

        request.assert_not_called()


if __name__ == "__main__":
    unittest.main()
