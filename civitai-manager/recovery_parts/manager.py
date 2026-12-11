"""Application entry point for model recovery."""
import os

from PyQt5.QtWidgets import QDialog, QMessageBox

from .dialogs import RecoveryProgressDialog, RecoveryResultsDialog

class ModelRecoveryManager:
    """Manager for model recovery functionality"""
    
    def __init__(self, main_window):
        self.main_window = main_window
        
    def start_recovery(self):
        """Start the model recovery process"""
        main = self.main_window
        
        # Include the legacy folder and all configured per-model-type folders.
        folder_map = {}
        legacy_folder = main.settings_manager.get('download_dir')
        if legacy_folder and os.path.isdir(legacy_folder):
            folder_key = os.path.normcase(os.path.abspath(legacy_folder))
            folder_map[folder_key] = {
                "path": os.path.abspath(legacy_folder),
                "labels": ["Legacy"],
            }

        for row in main.settings_manager.get_model_download_paths():
            folder = row.get('download_dir')
            if not folder or not os.path.isdir(folder):
                continue
            folder_key = os.path.normcase(os.path.abspath(folder))
            entry = folder_map.setdefault(
                folder_key, {"path": os.path.abspath(folder), "labels": []}
            )
            model_type = str(row.get('model_type') or "").strip()
            if model_type and model_type not in entry["labels"]:
                entry["labels"].append(model_type)

        download_folders = [
            {
                "path": entry["path"],
                "label": f"{', '.join(entry['labels']) or 'Download'}: {entry['path']}",
            }
            for entry in folder_map.values()
        ]
        if not download_folders:
            QMessageBox.warning(
                main,
                "Invalid Download Folder",
                "Please configure at least one valid model download folder in settings before attempting recovery."
            )
            return
            
        # Get API key
        api_key = main.settings_manager.get('api_key')
        if not api_key:
            reply = QMessageBox.question(
                main,
                "No API Key",
                "No CivitAI API key found. Recovery may have limited functionality.\n\nDo you want to continue anyway?",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No
            )
            if reply != QMessageBox.Yes:
                return
        
        # Show progress dialog and start recovery
        progress_dialog = RecoveryProgressDialog(
            download_folders, main.db_manager, api_key, main.settings_manager, main
        )
        
        if progress_dialog.exec_() == QDialog.Accepted:
            # Recovery completed, get results from worker
            if progress_dialog.final_results:
                # Use the actual results from the worker (includes html_file)
                final_results = progress_dialog.final_results
                
                results_dialog = RecoveryResultsDialog(final_results, main)
                results_dialog.exec_()
                
                # Refresh downloaded models view if any were recovered
                if final_results.get('successful', 0) > 0:
                    try:
                        # Clear cached downloaded models to force refresh
                        if hasattr(main, '_left_agg_downloaded'):
                            delattr(main, '_left_agg_downloaded')
                            
                        # Refresh if currently viewing downloaded models
                        if getattr(main, 'current_left_view', None) == 'downloaded':
                            main.downloaded_manager.load_downloaded_models_left()
                            
                        main.status_bar.showMessage(
                            f"Recovery complete: {final_results.get('successful', 0)} models recovered", 
                            5000
                        )
                    except Exception as e:
                        print(f"Error refreshing downloaded models: {e}")
        else:
            # Recovery was cancelled
            main.status_bar.showMessage("Model recovery cancelled", 3000)
