from unittest.mock import Mock

from PyQt5.QtCore import Qt, QSize
from PyQt5.QtGui import QPixmap, QImage
from PyQt5.QtWidgets import QApplication
from testing_scripts.test_explorer_design import explorer_window
from window_parts.downloaded_manager import ThumbnailJob


def test_grid_shows_whole_image_without_upscaling(explorer_window):
    card = explorer_window.model_cards[0]
    assert card.image_label.height() > card.image_label.width()
    source = QPixmap(180, 240)
    source.fill(Qt.green)
    card.set_image(source)
    assert card.image_label.pixmap().size() == source.size()
    card.set_display(340, False)
    assert card.image_label.pixmap().size() == source.size()
    source = QPixmap(300, 400)
    source.fill(Qt.red)
    card.set_image(source)
    assert card.image_label.pixmap().size() == QSize(300, 400)


def test_showcase_decode_retains_120k_portrait(tmp_path):
    path = str(tmp_path / 'portrait.png')
    original = QImage(300, 400, QImage.Format_RGB32)
    original.fill(Qt.green)
    assert original.save(path)
    loader = Mock()
    ThumbnailJob(loader, None, path).run()
    assert loader.finished.emit.call_args.args[1].size() == original.size()


def test_details_places_portrait_beside_metadata_above_versions(explorer_window):
    w = explorer_window
    w.enter_downloaded_mode()
    w.show_downloaded_model_details(w.model_cards[0].model_data)
    QApplication.processEvents()
    assert w.model_image.height() > w.model_image.width()
    image_right = w.model_image.mapToGlobal(w.model_image.rect().topRight()).x()
    assert image_right < w.model_name.mapToGlobal(w.model_name.rect().topLeft()).x()
    assert w.version_list.isVisible()
    action_bottom = w.open_browser_btn.mapToGlobal(w.open_browser_btn.rect().bottomLeft()).y()
    assert action_bottom < w.version_list.mapToGlobal(w.version_list.rect().topLeft()).y()
    source = QPixmap(120, 180)
    source.fill(Qt.red)
    w._expected_details_generation = 7
    w._expected_details_image = 'local'
    w.set_details_image('local', source, 7)
    assert w.model_image.pixmap().size() == source.size()
