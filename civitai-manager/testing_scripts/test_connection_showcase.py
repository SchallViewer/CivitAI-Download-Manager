from unittest.mock import Mock

import pytest
from PyQt5.QtGui import QColor, QPixmap

from testing_scripts.test_explorer_design import explorer_window


@pytest.mark.parametrize("kind", ["Checkpoint", "LORA"])
def test_preview_tracks_selected_version_and_clears_stale_image(
        explorer_window, monkeypatch, tmp_path, kind):
    window = explorer_window
    monkeypatch.setattr(window.downloaded_manager, "load_downloaded_models_left", Mock())
    window.show_connection()
    panel = window.connection_panel
    images = {}
    for key, color in [(10, "red"), (11, "blue")]:
        path = str(tmp_path / f"{key}.png")
        image = QPixmap(24, 36)
        image.fill(QColor(color))
        assert image.save(path)
        images[key] = [dict(local_path=path)]
    window.db_manager.get_version_images.side_effect = lambda key: images.get(key, [])
    panel.select(dict(id=2, type=kind, _downloaded_versions=[10, "11", 12],
                      _images=[images[11][0]["local_path"]]))
    row = panel.checkpoint if kind == "Checkpoint" else panel.loras["2"]
    for index, color in [(0, "red"), (1, "blue"), (0, "red")]:
        row.version.setCurrentIndex(index)
        assert row.thumbnail.pixmap().toImage().pixelColor(20, 20) == QColor(color)
    row.version.setCurrentIndex(2)
    assert row.thumbnail.pixmap() is None
