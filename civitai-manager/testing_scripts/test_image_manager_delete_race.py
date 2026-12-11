import os
import sys
import tempfile
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtCore import QCoreApplication, QEvent, QObject, pyqtSignal
from PyQt5.QtGui import QPixmap
from PyQt5.QtWidgets import QApplication, QDialog, QMessageBox

import window_parts.image_manager_dialog as image_manager_dialog


class ControlledImageLoader(QObject):
    image_loaded = pyqtSignal(object, object, object)
    instances = []

    def __init__(self, url, request_id, headers=None):
        super().__init__()
        self.url = url
        self.request_id = request_id
        self.headers = headers or {}
        self.instances.append(self)

    def start(self):
        pass


class DuplicateImageDatabase:
    def __init__(self, shared_path):
        self.images = [
            {
                "id": 1,
                "url": "https://example.test/duplicate.png",
                "local_path": shared_path,
                "position": 0,
            },
            {
                "id": 2,
                "url": "https://example.test/duplicate.png",
                "local_path": shared_path,
                "position": 1,
            },
        ]

    def get_version_images(self, _version_id):
        return [dict(image) for image in self.images]

    def delete_version_image(self, image_id, _version_id):
        image = next((row for row in self.images if row["id"] == image_id), None)
        if image is None:
            return False, None
        self.images.remove(image)
        for position, row in enumerate(self.images):
            row["position"] = position
        return True, image["local_path"]

    def is_image_path_referenced(self, path):
        return any(image["local_path"] == path for image in self.images)


class ImageManagerDeleteRaceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        ControlledImageLoader.instances.clear()
        self.temp_dir = tempfile.TemporaryDirectory()
        shared_path = os.path.join(self.temp_dir.name, "shared.png")

        class Host(QDialog):
            def __init__(host_self):
                super().__init__()
                host_self.db_manager = DuplicateImageDatabase(shared_path)
                host_self.api = None

        self.host = Host()
        self.loader_patch = patch.object(
            image_manager_dialog, "ImageLoaderThread", ControlledImageLoader
        )
        self.loader_patch.start()
        self.dialog = image_manager_dialog.ImageManagerDialog(
            self.host, 1, "Duplicate", 10, parent=self.host
        )

    def tearDown(self):
        self.dialog.close()
        self.host.close()
        self.app.processEvents()
        self.loader_patch.stop()
        self.temp_dir.cleanup()

    def test_image_tile_stylesheets_have_balanced_braces(self):
        for frame in self.dialog._frames.values():
            stylesheet = frame.styleSheet()
            self.assertEqual(stylesheet.count("{"), stylesheet.count("}"))

    def test_dialog_and_image_preview_use_app_colors(self):
        scroll = self.dialog.findChild(image_manager_dialog.QScrollArea)
        self.assertIn(
            image_manager_dialog.BACKGROUND_COLOR.name(),
            scroll.viewport().styleSheet(),
        )
        self.assertIn(
            image_manager_dialog.BACKGROUND_COLOR.name(),
            scroll.widget().styleSheet(),
        )
        preview = next(iter(self.dialog._frames.values())).layout().itemAt(0).widget()
        self.assertIn("#222", preview.styleSheet())

    def test_deleting_duplicate_ignores_late_preview_result_for_deleted_label(self):
        old_worker = ControlledImageLoader.instances[0]
        old_label = self.dialog._preview_targets[old_worker.request_id]

        with patch.object(
            image_manager_dialog.QMessageBox,
            "question",
            return_value=QMessageBox.Yes,
        ):
            self.dialog.delete_image(self.host.db_manager.images[0])

        self.assertEqual(len(self.host.db_manager.images), 1)
        callback_errors = []
        original_excepthook = sys.excepthook
        sys.excepthook = lambda _type, error, _traceback: callback_errors.append(error)
        try:
            QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
            self.app.processEvents()
        finally:
            sys.excepthook = original_excepthook
        self.assertEqual(callback_errors, [])
        with self.assertRaises(RuntimeError):
            old_label.setText("deleted")

        pixmap = QPixmap(8, 8)
        pixmap.fill()
        sys.excepthook = lambda _type, error, _traceback: callback_errors.append(error)
        try:
            old_worker.image_loaded.emit(
                old_worker.url,
                pixmap,
                old_worker.request_id,
            )
        finally:
            sys.excepthook = original_excepthook
        self.assertEqual(callback_errors, [])

        current_worker = ControlledImageLoader.instances[-1]
        current_label = self.dialog._preview_targets[current_worker.request_id]
        current_worker.image_loaded.emit(
            current_worker.url,
            pixmap,
            current_worker.request_id,
        )
        self.assertIsNotNone(current_label.pixmap())
        self.assertFalse(current_label.pixmap().isNull())


if __name__ == "__main__":
    unittest.main()
