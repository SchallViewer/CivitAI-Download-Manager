"""Recovery worker composed from focused mixins."""
from PyQt5.QtCore import QThread, pyqtSignal

from api import CivitaiAPI
from .image_mixin import RecoveryImageMixin
from .model_mixin import RecoveryModelMixin
from .recovery_mixin import RecoveryRunMixin

class RecoveryWorker(RecoveryModelMixin, RecoveryImageMixin, RecoveryRunMixin, QThread):
    """Worker thread for model recovery process"""
    status_update = pyqtSignal(str)
    progress_update = pyqtSignal(int, int)
    model_processed = pyqtSignal(str, str, str)
    recovery_finished = pyqtSignal(dict)

    def __init__(self, download_folder, db_manager, api_key, settings_manager=None):
        super().__init__()
        self.download_folders = [download_folder] if isinstance(download_folder, str) else list(download_folder or [])
        self.db_manager = db_manager
        self.api_key = api_key
        self.api = CivitaiAPI(api_key=api_key)
        self.settings_manager = settings_manager
        self.is_cancelled = False
        
        # Results tracking
        self.results = []
        self.duplicates = []
        self.successful_count = 0
        self.failed_count = 0
        self.skipped_count = 0

