"""The preview reads downloaded version data without enabling editing actions."""
from PyQt5.QtGui import QColor, QPixmap
from PyQt5.QtWidgets import QApplication, QLineEdit, QPushButton, QTextEdit

from database import DatabaseManager
from new_style.model_preview import ModelPreview
from testing_scripts.test_explorer_design import explorer_window
from window_parts.downloaded_aggregator import aggregate_downloaded


def test_preview_tracks_database_words_and_prompt_without_exposing_edits(explorer_window, tmp_path):
    db = DatabaseManager(":memory:")
    try:
        model = dict(id=7, type="LoCon", name="Painter", tags=["Ink", "Paint"],
                     description="<p>Read <strong>only</strong>.</p>")
        for key, words in [(70, ["old"]), (71, ["A+B", "cats", "blue sky"])]:
            path = tmp_path / f"{key}.safetensors"
            path.touch()
            version = dict(id=key, name=str(key), trainedWords=words)
            assert db.save_downloaded_model(model, version, file_path=str(path))
            assert db.record_download(model, version, str(path), 512)
        explorer_window.db_manager = db
        preview = ModelPreview(explorer_window)
        models = aggregate_downloaded(db.get_downloaded_models(), db.get_model_versions)
        preview.show_model(models["m_7"], 71)
        assert preview.name.text() == "Painter"
        assert "Ink" in preview.tags.text() and "Paint" in preview.tags.text()
        assert preview.description.text() == "Read only."
        assert preview.folder.isEnabled() and preview.open_site.isEnabled()
        assert preview.add.text() == "Add to LoRA stack"
        assert [b.text() for b in preview.triggers] == ["A+B", "cats", "blue sky"]
        assert not preview.findChildren(QLineEdit) and not preview.findChildren(QTextEdit)
        assert not any("delete" in b.text().lower() for b in preview.findChildren(QPushButton))
        requests, additions = [], []
        preview.trigger_requested.connect(requests.append)
        preview.add_requested.connect(additions.append)
        preview.add.click()
        assert additions[0]["id"] == 7
        preview.set_prompt("(a+b:1.3), wildcats, BLUE SKY", True)
        assert [b.isChecked() for b in preview.triggers] == [True, False, True]
        preview.triggers[0].click()
        preview.triggers[1].click()
        assert requests == ["A+B", "cats"]
        assert [b.isChecked() for b in preview.triggers] == [True, False, True]
        preview.set_prompt("cats", False, "No writable encoder")
        assert not any(b.isEnabled() for b in preview.triggers)
        assert preview.triggers[1].isChecked()
        preview.show_model(models["m_7"], "70")
        assert [b.text() for b in preview.triggers] == ["old"]
        preview.show_model({"id": 7, "_downloaded_versions": [71]})
        assert [b.text() for b in preview.triggers] == ["A+B", "cats", "blue sky"]
        assert "Ink" in preview.tags.text() and preview.description.text() == "Read only."
    finally:
        db.conn.close()


def test_preview_uses_version_images_and_wraps_buttons(explorer_window, tmp_path):
    local = []
    for color in ("blue", "red"):
        path = tmp_path / (color + ".png")
        pix = QPixmap(60, 50)
        pix.fill(QColor(color))
        assert pix.save(str(path))
        local.append(dict(local_path=str(path)))
    explorer_window.db_manager.get_version_images.side_effect = lambda key: local if key == 71 else []
    preview = ModelPreview(explorer_window)
    preview.resize(370, 650)
    preview.show()
    model = dict(id=7, type="LoRA", name="Painter", _downloaded_versions=[71, 72],
                 _images=[local[0]["local_path"]],
                 modelVersions=[dict(id=71, trainedWords=[f"test phrase {i}" for i in range(15)]),
                                dict(id=72, trainedWords=[])])
    preview.show_model(model)
    QApplication.processEvents()
    assert preview.image.pixmap().toImage().pixelColor(10, 10) == QColor("blue")
    preview.next.click()
    assert preview.image.pixmap().toImage().pixelColor(10, 10) == QColor("red")
    assert preview.triggers[0].y() < preview.triggers[-1].y()
    assert all(preview.words.rect().contains(b.geometry()) for b in preview.triggers)
    preview.show_model(model, 72)
    assert preview.image.pixmap() is None and not preview.triggers
    assert not preview.next.isVisible()
