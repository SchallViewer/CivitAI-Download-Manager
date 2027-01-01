"""Connection accepts every LoRA-compatible model type without changing its stored type."""
import pytest
from PyQt5.QtCore import Qt
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication

from database import DatabaseManager
from testing_scripts.test_connection_gallery import gallery
from testing_scripts.test_connection_sync import panel, workflow, lora, sent, explorer_window


@pytest.mark.parametrize("kind", ["DoRA", "LoCon", "LyCORIS"])
def test_adapter_versions_and_files_round_trip(kind, panel):
    db = DatabaseManager(":memory:")
    try:
        data = dict(id=77, type=kind, name="Ink", _downloaded_versions=[11, 12])
        for version in data["_downloaded_versions"]:
            path = f"D:/styles/Ink{version}.safetensors"
            assert db.record_download(data, dict(id=version, name=f"v{version}"), path, 512)
        panel.db = panel.catalog.db = db
        panel.catalog.reload()
        panel.sync.receive(workflow(loras=[lora("Ink11.safetensors")]))
        row = panel.loras["77"]
        assert not row.external
        assert row.version.currentData() == "11"
        row.version.setCurrentIndex(row.version.findData("12"))
        panel.sync.flush()
        assert sent(panel)["loras"] == [lora("D:/styles/Ink12.safetensors")]
        assert panel.checkpoint is None
    finally:
        db.conn.close()


def test_adapter_gallery_filter_and_quick_add(gallery):
    types = ["DORA", "LoCon", "LyCORIS", "LORA", "Checkpoint", "ControlNet"]
    gallery.model_type_combo.set_items("All Models", [(kind, kind) for kind in types])
    gallery._left_agg_downloaded = {
        i: dict(id=i, type=kind, name=kind, _downloaded_versions=[i])
        for i, kind in enumerate(types, 1)
    }
    gallery.connection_panel.add.click()
    assert set(gallery.model_type_combo.selected_values()) == set(types[:4])
    gallery.downloaded_manager.filter_downloaded_models()
    QApplication.processEvents()
    cards = list(gallery.model_cards)
    assert len(cards) == 4
    for card in cards:
        assert card.square.isVisible()
        QTest.mouseClick(card.square, Qt.LeftButton)
        assert gallery.connection_panel.is_active(card.model_data)

