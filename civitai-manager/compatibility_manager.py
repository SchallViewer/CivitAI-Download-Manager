import copy
import os


class ConfigValidationError(Exception):
    """Raised when configuration cannot be safely loaded or upgraded."""


class CompatibilityManager:
    """Prepare a candidate in memory without touching files or credentials."""

    CURRENT_VERSION = 1

    @classmethod
    def version(cls, data):
        version = data.get("config_version", 0)
        if type(version) is not int or not 0 <= version <= cls.CURRENT_VERSION:
            raise ConfigValidationError(f"Unsupported config_version: {version!r}")
        return version

    @classmethod
    def prepare(cls, data, base):
        version = cls.version(data)
        candidate = copy.deepcopy(base)
        for key in candidate:
            if key in data:
                candidate[key] = copy.deepcopy(data[key])

        if version == 0:
            cls._migrate_v0_to_v1(data, candidate)

        warning = cls._resolve_download_paths(data, candidate, base["download_dir"])
        return candidate, warning

    @staticmethod
    def _migrate_v0_to_v1(data, cfg):
        if "main_tag_aliases" not in data and ("priority_tags" in data or "tag_aliases" in data):
            defaults = ",".join(row["tag"] for row in cfg["main_tag_aliases"])
            tags = [s.strip() for s in str(data.get("priority_tags", defaults)).split(",") if s.strip()]
            aliases = [s.strip() for s in str(data.get("tag_aliases", "")).split(",") if s.strip()]
            tags.extend(aliases[len(tags):])
            aliases.extend(tags[len(aliases):])
            cfg["main_tag_aliases"] = [
                {"tag": tag, "alias": alias} for tag, alias in zip(tags, aliases)
            ]

        # Never modify the Windows credential during a configuration upgrade.
        credential_version = cfg["api_key_manager_version"]
        if type(credential_version) is int and credential_version < 2:
            cfg["api_key_manager_version"] = 2

        cfg["config_version"] = 1

    @staticmethod
    def _resolve_download_paths(data, cfg, fallback):
        """Only paths supplied by this file take precedence over a legacy folder."""
        if not {"download_folder", "download_dir", "model_download_paths"}.intersection(data):
            return None

        for key in ("download_dir", "download_folder"):
            if key in data and not isinstance(data[key], str):
                raise ConfigValidationError(f"'{key}' must be a string.")
        legacy = data.get("download_dir", "").strip() or data.get("download_folder", "").strip()
        paths = cfg["model_download_paths"]
        if not isinstance(paths, list):
            raise ConfigValidationError("'model_download_paths' must be a list.")
        checkpoint = next((
            row for row in paths if isinstance(row, dict)
            and str(row.get("model_type")).strip().lower() == "checkpoint"
        ), None)
        explicit = ""
        if checkpoint is not None and "model_download_paths" in data:
            explicit = checkpoint.get("download_dir", "")
            if not isinstance(explicit, str):
                raise ConfigValidationError("Checkpoint download_dir must be a string.")
            explicit = explicit.strip()

        folder = explicit or legacy or fallback
        cfg["download_dir"] = folder
        if checkpoint is not None:
            checkpoint["download_dir"] = folder
        else:
            enabled = cfg["model_type_enabled"]
            if isinstance(enabled, dict) and enabled.get("Checkpoint", True) and (legacy or not paths):
                paths.append({"model_type": "Checkpoint", "download_dir": folder})

        if explicit and legacy and (
            os.path.normcase(os.path.normpath(explicit)) != os.path.normcase(os.path.normpath(legacy))
        ):
            return (
                f"Checkpoint uses {explicit}. The previous download folder was {legacy}. "
                "Review the model paths in Settings before downloading."
            )
        return None
