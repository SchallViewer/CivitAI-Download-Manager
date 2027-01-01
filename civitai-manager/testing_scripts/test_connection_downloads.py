"""Exercise actual download records and manager-side version switches."""

from database import DatabaseManager
from testing_scripts.test_connection_sync import panel, workflow, lora, sent, explorer_window


def test_recorded_versions_and_subfolders_round_trip(panel):
    db = DatabaseManager(":memory:")
    try:
        for key, name, version, path, kind in [
            (7, "Painter", 70, "D:/art/Style/Paint.safetensors", "LORA"),
            (7, "Painter", 71, "D:/art/Style/Paint v2.safetensors", "LORA"),
            (8, "Unrelated", 80, "D:/art/Other/Paint.safetensors", "LORA"),
            (9, "Base", 90, "D:/models/checkpoints/base.safetensors", "Checkpoint"),
            (9, "Base", 91, "D:/models/checkpoints/base v2.safetensors", "Checkpoint"),
        ]:
            assert db.record_download(dict(id=key, type=kind, name=name),
                                      dict(id=version, name=str(version)), path, 512)
        panel.db = db
        panel.catalog.db = db
        panel.catalog.reload()
        panel.sync.receive(workflow("1", "base.safetensors", [lora("Style\\Paint.safetensors", .25, -.3)]))
        painter = panel.loras["7"]
        assert painter.version.currentData() == "70" and panel.checkpoint.key == "9"
        assert painter.version.count() == 2
        painter.version.setCurrentIndex(painter.version.findData("71"))
        panel.checkpoint.version.setCurrentIndex(panel.checkpoint.version.findData("91"))
        panel.sync.flush()
        packet = sent(panel)
        assert packet["loras"] == [lora("D:/art/Style/Paint v2.safetensors", .25, -.3)]
        assert packet["checkpoint"] == "D:/models/checkpoints/base v2.safetensors"
        panel.sync.receive(workflow("2", "base v2.safetensors",
                                    [lora("Style/Paint v2.safetensors", .25, -.3)], ack=packet["id"]))
        assert panel.snapshot("loras")[0]["name"] == "Style/Paint v2.safetensors"
        assert panel.snapshot("checkpoint") == "base v2.safetensors"
    finally:
        db.conn.close()
