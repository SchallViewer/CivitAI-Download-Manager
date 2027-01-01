"""Match ComfyUI names to completed Manager downloads without guessing between duplicates."""

from collections import defaultdict
from pathlib import PureWindowsPath


def connection_kind(model_type):
    """Return the workflow target for a local model, keeping its catalog type intact."""
    kind = str(model_type).strip().casefold()
    if kind in {"lora", "dora", "locon", "lycoris"}:
        return "lora"
    if kind == "checkpoint":
        return "checkpoint"
    return None


def path_parts(path):
    return tuple(part.casefold() for part in PureWindowsPath(path).parts)


class ConnectionCatalog:
    def __init__(self, db):
        self.db = db
        self.models = {}
        self.by_filename = defaultdict(set)

    def reload(self):
        self.models.clear()
        self.by_filename.clear()
        # The history is newest first. Only index local paths, never a download URL.
        for item in self.db.get_download_history():
            kind = connection_kind(item.get("model_type"))
            path = item.get("file_path")
            if item.get("status") != "Completed" or not kind or not path:
                continue
            key, version = str(item["model_id"]), str(item["version_id"])
            model = self.models.setdefault(key, {
                "id": key, "type": item["model_type"], "name": item["model_name"],
                "versions": [], "_downloaded_versions": [],
            })
            if version not in model["_downloaded_versions"]:
                model["_downloaded_versions"].append(version)
                model["versions"].append({"id": version, "name": item["version"]})
            parts = path_parts(path)
            if parts:
                self.by_filename[kind, parts[-1]].add((parts, key, version))

    def resolve(self, name, kind):
        parts = path_parts(name)
        candidates = self.by_filename.get((kind, parts[-1]), ()) if parts else ()
        hits = {(key, ver) for path, key, ver in candidates if path[-len(parts):] == parts}
        if not hits:
            hits = {(key, ver) for _, key, ver in candidates}
        if len(hits) == 1:
            key, version = hits.pop()
            return self.models[key], version
        # Keep files from other applications, including repeated rows, editable.
        return {
            "id": f"external:{kind}:{name}", "type": kind,
            "name": PureWindowsPath(name).name, "_downloaded_versions": [name],
            "versions": [{"id": name, "name": name}], "_external": True,
        }, name

    def filename(self, row):
        version = row.version.currentData()
        if version == row.remote_version:
            return row.remote_name
        info = self.db.get_downloaded_file_info(row.key, version) or {}
        path = info.get("file_path")
        if not path:
            raise ValueError(f"No local file for {row.version.currentText()}. Check the download.")
        return str(path)
