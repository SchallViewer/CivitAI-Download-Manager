from functools import wraps

from db_parts import (
    DatabaseCoreMixin,
    DatabaseDownloadsMixin,
    DatabaseHistoryMixin,
    DatabaseModelsMixin,
    DatabaseMaintenanceMixin,
    DatabaseTransactionsMixin,
)


def _serialize(method):
    @wraps(method)
    def wrapper(self, *args, **kwargs):
        with self._lock:
            return method(self, *args, **kwargs)

    return wrapper


def _serialize_public_methods(cls):
    for name in dir(cls):
        if not name.startswith("_"):
            method = getattr(cls, name)
            if callable(method):
                setattr(cls, name, _serialize(method))
    return cls


@_serialize_public_methods
class DatabaseManager(
    DatabaseCoreMixin,
    DatabaseDownloadsMixin,
    DatabaseHistoryMixin,
    DatabaseModelsMixin,
    DatabaseMaintenanceMixin,
    DatabaseTransactionsMixin,
):
    def __init__(self, db_path=None):
        self._init_db(db_path)
