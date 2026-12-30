import pytest
from PyQt5.QtCore import QSize, Qt
from PyQt5.QtGui import QPixmap
from PyQt5.QtWidgets import QApplication, QPushButton

from testing_scripts.test_explorer_design import explorer_window
from window_parts.image_manager_dialog import ImageManagerDialog


@pytest.mark.parametrize("explorer_window", [[], ["--new-style"]], indirect=True)
def test_first_upload_and_resizing_keep_previews_visible(explorer_window, tmp_path):
    host = explorer_window
    dialog = ImageManagerDialog(host, 1, "Model", 10)
    dialog.setAttribute(Qt.WA_DontShowOnScreen)
    dialog.show()
    QApplication.processEvents()
    assert dialog.empty.isVisible()
    assert dialog.upload_button.isEnabled()

    rows = []
    for index, size in enumerate([QSize(20, 30), QSize(400, 200), QSize(300, 400)]):
        path = str(tmp_path / f"{index}.png")
        pixmap = QPixmap(size)
        pixmap.fill(Qt.green)
        assert pixmap.save(path)
        rows.append(dict(id=index, position=index, local_path=path))
    rows.extend(dict(id=i, position=i) for i in (3, 4))
    host.db_manager.get_version_images.return_value = rows
    dialog.reload_images()
    QApplication.processEvents()
    assert dialog.grid.count() == len(rows)
    assert all(frame.isVisible() for frame in dialog._frames.values())
    assert not dialog.empty.isVisible()
    assert dialog.count_label.text() == "5 / 10"
    for frame, expected in zip(dialog._frames.values(), [QSize(20, 30), QSize(180, 90), QSize(180, 240)]):
        preview = frame.layout().itemAt(0).widget()
        assert preview.height() > preview.width()
        assert preview.pixmap().size() == expected
        buttons = frame.findChildren(QPushButton)
        assert [button.text() for button in buttons] == ["Replace", "Delete"]
        assert all(not button.icon().isNull() for button in buttons)

    host.db_manager.get_version_images.reset_mock()
    for width, columns in [(760, 3), (1120, 5)]:
        dialog.resize(width, 540)
        QApplication.processEvents()
        QApplication.processEvents()
        assert dialog.grid.itemAtPosition(0, columns - 1)
        assert not dialog.grid.itemAtPosition(0, columns)
        assert dialog.scroll.horizontalScrollBar().maximum() == 0
    host.db_manager.get_version_images.assert_not_called()

    host.db_manager.get_version_images.return_value = [
        dict(id=i, position=i) for i in range(dialog.MAX_IMAGES)
    ]
    dialog.reload_images()
    QApplication.processEvents()
    assert not dialog.upload_button.isEnabled()
    assert dialog.count_label.text() == "10 / 10"
    assert dialog.grid.count() == dialog.MAX_IMAGES
    dialog.close()
