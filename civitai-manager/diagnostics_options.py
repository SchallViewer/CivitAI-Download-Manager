DEBUG_CHECKS = (
    (
        "model_loading",
        "Log normalized model loading",
        "Show model/version fields loaded from normalized tables and LAST RESORT sources.",
    ),
)

_enabled_checks = {key: False for key, _, _ in DEBUG_CHECKS}


def is_debug_enabled(key):
    return _enabled_checks[key]


def set_debug_enabled(key, enabled):
    if key not in _enabled_checks:
        raise KeyError(f"Unknown debug check: {key}")
    _enabled_checks[key] = bool(enabled)


def load_debug_options(settings_manager):
    stored_options = settings_manager.get("debug_options", {})
    if not isinstance(stored_options, dict):
        stored_options = {}
    for key, _, _ in DEBUG_CHECKS:
        set_debug_enabled(key, stored_options.get(key, False))


def save_debug_option(settings_manager, key, enabled):
    if key not in _enabled_checks:
        raise KeyError(f"Unknown debug check: {key}")
    stored_options = settings_manager.get("debug_options", {})
    stored_options = dict(stored_options) if isinstance(stored_options, dict) else {}
    stored_options[key] = bool(enabled)
    settings_manager.set("debug_options", stored_options)
    set_debug_enabled(key, enabled)
