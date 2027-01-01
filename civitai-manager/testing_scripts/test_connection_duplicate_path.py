"""Two download records for one filename cannot safely identify a workflow model."""

from database import DatabaseManager
from new_style.connection_catalog import ConnectionCatalog


def test_same_file_in_two_downloads_stays_external():
    db = DatabaseManager(":memory:")
    try:
        for i in (1, 2):
            db.record_download(dict(id=i, type="LORA", name=f"LoRA {i}"),
                               dict(id=i + 10, name="v1"), "D:/loras/ambiguous.safetensors", 42)
        catalog = ConnectionCatalog(db)
        catalog.reload()
        model, version = catalog.resolve("ambiguous.safetensors", "lora")
        assert model.get("_external") and version == "ambiguous.safetensors"
    finally:
        db.conn.close()
