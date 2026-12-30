# cleanup_mixin.py
from PyQt5.QtCore import QTimer


class CleanupMixin:
    def closeEvent(self, event):
        print("DEBUG: closeEvent called - starting cleanup")
        event.ignore()
        try:
            if hasattr(self, 'download_filter_timer'):
                print("DEBUG: Stopping download_filter_timer")
                self.download_filter_timer.stop()
            if hasattr(self, 'search_filter_timer'):
                print("DEBUG: Stopping search_filter_timer")
                self.search_filter_timer.stop()
            if hasattr(self, 'progressive_render_timer'):
                print("DEBUG: Stopping progressive_render_timer")
                self.progressive_render_timer.stop()
            if hasattr(self, 'search_timer'):
                print("DEBUG: Stopping search_timer")
                self.search_timer.stop()

            if hasattr(self, 'download_manager'):
                print("DEBUG: Canceling active downloads")
                try:
                    self.download_manager.begin_shutdown()
                    for download in list(self.download_manager.get_active_downloads()):
                        if hasattr(download, 'file_name'):
                            self.download_manager.cancel_download(download.file_name)
                    self.download_manager.wait_for_workers(3000)
                except Exception as e:
                    print(f"DEBUG: Error canceling downloads: {e}")

        except Exception as e:
            print(f"Error during cleanup: {e}")
        finally:
            self._pending_close_event = event
            self._finish_shutdown_check()

    def _finish_shutdown_check(self):
        if hasattr(self, 'download_manager') and self.download_manager.has_active_workers():
            if not hasattr(self, '_shutdown_timer'):
                self._shutdown_timer = QTimer(self)
                self._shutdown_timer.setInterval(250)
                self._shutdown_timer.timeout.connect(self._finish_shutdown_check)
            if not self._shutdown_timer.isActive():
                self._shutdown_timer.start()
            return

        if hasattr(self, '_shutdown_timer'):
            self._shutdown_timer.stop()

        if hasattr(self, 'db_manager') and hasattr(self.db_manager, 'conn'):
            print("DEBUG: Closing database connection")
            try:
                self.db_manager.conn.close()
            except Exception as e:
                print(f"DEBUG: Error closing database connection: {e}")

        if hasattr(self, 'tray_icon'):
            print("DEBUG: Hiding system tray icon")
            self.tray_icon.hide()
        elif hasattr(self, 'tray'):
            print("DEBUG: Hiding system tray icon")
            self.tray.hide()

        event = getattr(self, '_pending_close_event', None)
        if event is not None:
            print("DEBUG: closeEvent completed - accepting event")
            event.accept()
