from pathlib import Path

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QPixmap
from PyQt5.QtWidgets import QApplication

from testing_scripts.test_explorer_design import explorer_window
from window_parts import image_manager_dialog


def test_upload_reveals_new_row(explorer_window, tmp_path, monkeypatch):
    rows = [dict(id=i, position=i) for i in range(5)]
    db = explorer_window.db_manager
    db.get_version_images.return_value = rows

    def store_image(model_id, version_id, url, path, position):
        rows.append(dict(id=5, position=position, local_path=path))
        return True

    db.store_image.side_effect = store_image
    dialog = image_manager_dialog.ImageManagerDialog(explorer_window, 1, "Model", 10)
    dialog.setAttribute(Qt.WA_DontShowOnScreen)
    dialog.resize(1120, 540)
    dialog.show()
    QApplication.processEvents()
    assert dialog.scroll.verticalScrollBar().maximum() == 0

    source = str(tmp_path / "new.png")
    image = QPixmap(24, 32)
    image.fill(Qt.blue)
    assert image.save(source)
    monkeypatch.setattr(dialog, "_select_image", lambda: source)
    monkeypatch.setattr(image_manager_dialog, "get_model_images_dir", lambda *_: str(tmp_path))
    monkeypatch.setattr("download_manager._process_and_write_image_bytes",
                        lambda data, path, ext: Path(path).write_bytes(data))
    dialog.upload_button.click()
    QApplication.processEvents()
    QApplication.processEvents()
    bar = dialog.scroll.verticalScrollBar()
    assert bar.value() == bar.maximum() > 0
    assert dialog._frames[5].visibleRegion().boundingRect() == dialog._frames[5].rect()
    dialog.close()
