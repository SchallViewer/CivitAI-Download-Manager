"""Recovery transaction and orchestration methods."""
import os

from database import DatabaseManager

"""RecoveryRunMixin methods for model recovery."""

class RecoveryRunMixin:
    def rollback_recovery(self):
        """Rollback database changes"""
        try:
            success = self.db_manager.rollback_transaction()
            if success:
                print("Successfully rolled back database transaction")
            else:
                print("Failed to rollback database transaction")
            return success
        except Exception as e:
            print(f"Error rolling back transaction: {e}")
            return False
    def commit_recovery(self):
        """Commit the database transaction"""
        try:
            success = self.db_manager.commit_transaction()
            if success:
                print("Database transaction committed successfully")
            else:
                print("Failed to commit database transaction")
            return success
        except Exception as e:
            print(f"Error committing transaction: {e}")
            return False
    def cancel_recovery(self):
        """Cancel the recovery process"""
        self.is_cancelled = True
    def run(self):
        """Run recovery with a worker-owned database connection."""
        shared_db_manager = self.db_manager
        recovery_db_manager = None
        try:
            if shared_db_manager is not None:
                db_path = getattr(shared_db_manager, "db_path", None)
                if not db_path:
                    raise RuntimeError("Database manager does not expose its database path")
                recovery_db_manager = DatabaseManager(db_path)
                self.db_manager = recovery_db_manager
            self._run_recovery()
        except Exception as e:
            self.recovery_finished.emit({
                'success': False,
                'error': f'Recovery failed: {str(e)}'
            })
        finally:
            if recovery_db_manager is not None:
                try:
                    recovery_db_manager.rollback_transaction()
                finally:
                    try:
                        recovery_db_manager.conn.close()
                    finally:
                        self.db_manager = shared_db_manager

    def _run_recovery(self):
        """Main recovery process"""
        try:
            # Begin transaction for rollback capability
            self.status_update.emit("Starting database transaction...")
            try:
                success = self.db_manager.begin_transaction()
                if success:
                    print("Database transaction started successfully")
                else:
                    print("Warning: Could not start transaction")
            except Exception as e:
                print(f"Warning: Could not start transaction: {e}")
                # Continue anyway, just without rollback capability
            
            # Check API status first
            self.status_update.emit("Checking CivitAI API status...")
            if not self.check_api_status():
                self.rollback_recovery()
                self.recovery_finished.emit({
                    'success': False,
                    'error': 'CivitAI API is not accessible. Please check your internet connection.'
                })
                return
            
            # Find all model files in configured download folders
            self.status_update.emit("Scanning download folders for models...")
            model_files = self.find_model_files()
            
            if not model_files:
                self.rollback_recovery()
                self.recovery_finished.emit({
                    'success': True,
                    'successful': 0,
                    'failed': 0,
                    'skipped': 0,
                    'duplicates': 0,
                    'results': [],
                    'duplicate_files': []
                })
                return
            
            total_files = len(model_files)
            self.status_update.emit(f"Found {total_files} model files. Starting recovery...")
            print(f"[DEBUG] Found {total_files} model files to process:")
            for i, file_path in enumerate(model_files[:5]):  # Show first 5 files
                print(f"[DEBUG]   {i+1}. {os.path.basename(file_path)}")
            if total_files > 5:
                print(f"[DEBUG]   ... and {total_files - 5} more files")
            
            # Track hashes to detect duplicates
            hash_to_files = {}
            processed_hashes = set()
            
            # Get existing hashes from database to skip already registered models
            existing_hashes = set()
            try:
                history = self.db_manager.get_download_history()
                for record in history:
                    if record.get('file_sha256'):
                        existing_hashes.add(record['file_sha256'].upper())
                print(f"[DEBUG] Found {len(existing_hashes)} existing hashes in database")
            except Exception as e:
                print(f"[DEBUG] Error getting existing hashes: {e}")
                pass
            
            for i, file_path in enumerate(model_files):
                if self.is_cancelled:
                    break
                    
                filename = os.path.basename(file_path)
                self.progress_update.emit(i + 1, total_files)
                self.status_update.emit(f"Processing: {filename}")
                print(f"[DEBUG] Processing file {i+1}/{total_files}: {filename}")
                
                # Calculate hash
                file_hash = self.calculate_sha256(file_path)
                if not file_hash:
                    if self.is_cancelled:
                        break
                    print(f"[DEBUG] Failed to calculate hash for {filename}")
                    self.results.append({
                        'filename': filename,
                        'status': 'Failed',
                        'details': 'Could not calculate file hash'
                    })
                    self.failed_count += 1
                    self.model_processed.emit(filename, 'Failed', 'Could not calculate file hash')
                    continue
                
                print(f"[DEBUG] Calculated hash for {filename}: {file_hash}")
                
                # Check for duplicates
                if file_hash in hash_to_files:
                    hash_to_files[file_hash].append(file_path)
                else:
                    hash_to_files[file_hash] = [file_path]
                
                # Skip if already processed this hash
                if file_hash in processed_hashes:
                    print(f"[DEBUG] Skipping duplicate hash: {file_hash}")
                    # Find other files with the same hash
                    other_files = [f for f in hash_to_files[file_hash] if f != file_path]
                    other_filenames = [os.path.basename(f) for f in other_files]
                    
                    details = f'Duplicate hash already processed. Same hash as: {", ".join(other_filenames)}'
                    self.results.append({
                        'filename': filename,
                        'status': 'Duplicate',
                        'details': details,
                        'duplicate_files': other_files  # Include list of files with same hash
                    })
                    self.skipped_count += 1
                    self.model_processed.emit(filename, 'Duplicate', details)
                    continue
                
                # Skip if already in database
                if file_hash in existing_hashes:
                    print(f"[DEBUG] Skipping {filename} - already in database with hash: {file_hash}")
                    details = 'Already registered in database'
                    try:
                        image_status = self.recover_missing_images(file_hash)
                        details = f'{details}; {image_status}'
                    except Exception as e:
                        details = f'{details}; preview recovery failed: {e}'
                        print(f"[DEBUG] Preview recovery failed for {filename}: {e}")
                    self.results.append({
                        'filename': filename,
                        'status': 'Skipped',
                        'details': details
                    })
                    self.skipped_count += 1
                    self.model_processed.emit(filename, 'Skipped', details)
                    processed_hashes.add(file_hash)
                    continue
                
                try:
                    # Query API for model data
                    print(f"[DEBUG] Querying CivitAI API for hash: {file_hash}")
                    version_data = self.query_model_by_hash(file_hash)
                    if not version_data:
                        print(f"[DEBUG] No model found for hash: {file_hash}")
                        self.results.append({
                            'filename': filename,
                            'status': 'Failed',
                            'details': 'Model not found in CivitAI database'
                        })
                        self.failed_count += 1
                        self.model_processed.emit(filename, 'Failed', 'Model not found in CivitAI database')
                        processed_hashes.add(file_hash)
                        continue
                    
                    print(f"[DEBUG] Found version data for {filename}")
                    
                    # Get model ID from version data
                    model_id = version_data.get('modelId')
                    if not model_id:
                        print(f"[DEBUG] No modelId found in version data for {filename}")
                        self.results.append({
                            'filename': filename,
                            'status': 'Failed',
                            'details': 'Invalid API response: missing modelId'
                        })
                        self.failed_count += 1
                        self.model_processed.emit(filename, 'Failed', 'Invalid API response: missing modelId')
                        processed_hashes.add(file_hash)
                        continue
                    
                    # Always fetch full model data using the modelId for complete information
                    print(f"[DEBUG] Found modelId: {model_id}, fetching full model data...")
                    try:
                        model_data = self.api.get_model_details(model_id, timeout=15)
                        print(f"[DEBUG] Successfully fetched model data: {model_data.get('name', 'Unknown')}")
                    except Exception as e:
                        print(f"[DEBUG] Error fetching model data: {e}")
                        # Try to use basic model data from version response as fallback
                        model_data = version_data.get('model', {})
                        if model_data.get('name'):
                            print(f"[DEBUG] Using fallback model data: {model_data.get('name', 'Unknown')}")
                            model_data['id'] = model_id  # Ensure ID is set
                        else:
                            self.results.append({
                                'filename': filename,
                                'status': 'Failed',
                                'details': f'Failed to fetch model data: {str(e)}'
                            })
                            self.failed_count += 1
                            self.model_processed.emit(filename, 'Failed', f'Failed to fetch model data: {str(e)}')
                            processed_hashes.add(file_hash)
                            continue
                    
                    if not model_data or not model_data.get('id'):
                        print(f"[DEBUG] No valid model data available for {filename}")
                        self.results.append({
                            'filename': filename,
                            'status': 'Failed',
                            'details': 'Invalid API response: missing model data'
                        })
                        self.failed_count += 1
                        self.model_processed.emit(filename, 'Failed', 'Invalid API response: missing model data')
                        processed_hashes.add(file_hash)
                        continue
                    
                    version_id = version_data.get('id')
                    model_id = model_data.get('id')  # Get the actual model ID from model data
                    
                    if not model_id or not version_id:
                        print(f"[DEBUG] Missing IDs for {filename} - model_id: {model_id}, version_id: {version_id}")
                        self.results.append({
                            'filename': filename,
                            'status': 'Failed',
                            'details': 'Invalid API response: missing IDs'
                        })
                        self.failed_count += 1
                        self.model_processed.emit(filename, 'Failed', 'Invalid API response: missing IDs')
                        processed_hashes.add(file_hash)
                        continue
                    print(f"[DEBUG] Model ID: {model_id}, Version ID: {version_id}")
                    
                    # Check if this model/version is already in database
                    if self.db_manager.has_download_record(model_id, version_id):
                        print(f"[DEBUG] Model {model_id}/{version_id} already in database")
                        self.results.append({
                            'filename': filename,
                            'status': 'Skipped',
                            'details': 'Model already registered in database'
                        })
                        self.skipped_count += 1
                        self.model_processed.emit(filename, 'Skipped', 'Model already registered in database')
                        processed_hashes.add(file_hash)
                        continue
                    
                    recovery_complete = True
                    recovery_details = []
                    
                    print(f"[DEBUG] Starting data storage for {filename}")
                    
                    # Store model metadata
                    try:
                        print(f"[DEBUG] Storing model metadata: {model_data.get('name', 'Unknown')}")
                        model_saved = self.db_manager.store_model(model_data, auto_commit=False)
                        if not model_saved:
                            raise RuntimeError("database rejected model metadata")
                        recovery_details.append("Model metadata stored")
                        print(f"[DEBUG] Model metadata stored successfully")
                    except Exception as e:
                        print(f"[DEBUG] Failed to store model metadata: {e}")
                        recovery_complete = False
                        recovery_details.append(f"Failed to store model metadata: {str(e)}")
                    
                    # Store version metadata
                    try:
                        trained_words = version_data.get('trainedWords', [])
                        print(f"[DEBUG] Storing version metadata: {version_data.get('name', 'Unknown')}")
                        print(f"[DEBUG] Trained words: {trained_words}")
                        version_saved = self.db_manager.store_version(
                            version_data,
                            auto_commit=False,
                            file_path=file_path,
                            file_sha256=file_hash,
                            original_file_name=filename,
                        )
                        if not version_saved:
                            raise RuntimeError("database rejected version or file metadata")
                        recovery_details.append("Version metadata stored")
                        print(f"[DEBUG] Version metadata stored successfully")
                    except Exception as e:
                        print(f"[DEBUG] Failed to store version metadata: {e}")
                        recovery_complete = False
                        recovery_details.append(f"Failed to store version metadata: {str(e)}")
                    
                    # Download and store images
                    try:
                        print(f"[DEBUG] Starting image download for {filename}")
                        images = self.download_images(model_data, version_data, model_id, version_id)
                        recovery_details.append(f"Downloaded {len(images)} images")
                        print(f"[DEBUG] Downloaded {len(images)} images successfully")
                    except Exception as e:
                        print(f"[DEBUG] Failed to download images: {e}")
                        recovery_complete = False
                        recovery_details.append(f"Failed to download images: {str(e)}")
                    
                    # Only record download if recovery is complete
                    if recovery_complete:
                        try:
                            # Get file size
                            file_size = os.path.getsize(file_path) / (1024 * 1024)  # MB
                            
                            # Determine primary tag using tag hierarchy
                            primary_tag = self.get_primary_tag_from_hierarchy(model_data)
                            print(f"[DEBUG] Using primary tag from hierarchy: {primary_tag}")
                            
                            # Record as completed download
                            print(f"[DEBUG] Recording download for {filename} in database")
                            success = self.db_manager.record_download(
                                model_data=model_data,
                                version=version_data,
                                file_path=file_path,
                                file_size=file_size,
                                status="Completed",
                                original_file_name=filename,
                                file_sha256=file_hash,
                                primary_tag=primary_tag
                            )
                            print(f"[DEBUG] Download record success: {success}")
                            
                            if success:
                                print(f"[DEBUG] Recovery completed successfully for {filename}")
                                self.results.append({
                                    'filename': filename,
                                    'status': 'Success',
                                    'details': 'Model successfully recovered'
                                })
                                self.successful_count += 1
                                self.model_processed.emit(filename, 'Success', 'Model successfully recovered')
                            else:
                                print(f"[DEBUG] Failed to record download for {filename}")
                                self.results.append({
                                    'filename': filename,
                                    'status': 'Failed',
                                    'details': 'Failed to record download in database'
                                })
                                self.failed_count += 1
                                self.model_processed.emit(filename, 'Failed', 'Failed to record download in database')
                        except Exception as e:
                            self.results.append({
                                'filename': filename,
                                'status': 'Failed',
                                'details': f'Failed to record download: {str(e)}'
                            })
                            self.failed_count += 1
                            self.model_processed.emit(filename, 'Failed', f'Failed to record download: {str(e)}')
                    else:
                        self.results.append({
                            'filename': filename,
                            'status': 'Failed',
                            'details': 'Incomplete recovery: ' + '; '.join(recovery_details)
                        })
                        self.failed_count += 1
                        self.model_processed.emit(filename, 'Failed', 'Incomplete recovery')
                    
                    processed_hashes.add(file_hash)
                    
                except Exception as e:
                    print(f"[DEBUG] Exception during recovery of {filename}: {e}")
                    self.results.append({
                        'filename': filename,
                        'status': 'Failed',
                        'details': f'Recovery error: {str(e)}'
                    })
                    self.failed_count += 1
                    self.model_processed.emit(filename, 'Failed', f'Recovery error: {str(e)}')
                    processed_hashes.add(file_hash)
            
            # Identify duplicates
            duplicate_files = []
            for file_hash, files in hash_to_files.items():
                if len(files) > 1:
                    duplicate_files.extend(files)
            
            # Finish recovery
            if self.is_cancelled:
                # Rollback on cancellation
                self.rollback_recovery()
                self.recovery_finished.emit({
                    'success': False,
                    'error': 'Recovery was cancelled by user'
                })
            else:
                # Commit the transaction on successful completion
                self.commit_recovery()
                
                # Prepare results data for emission
                results_data = {
                    'success': True,
                    'successful': self.successful_count,
                    'failed': self.failed_count,
                    'skipped': self.skipped_count,
                    'duplicates': len(duplicate_files),
                    'results': self.results,
                    'duplicate_files': duplicate_files
                }
                
                # Export HTML visualizer
                self.status_update.emit("Generating HTML visualizer...")
                html_file = self.export_html_visualizer(results_data)
                if html_file:
                    results_data['html_file'] = html_file
                
                self.recovery_finished.emit(results_data)
                
        except Exception as e:
            # Rollback on any error
            try:
                self.rollback_recovery()
            except Exception:
                pass
            self.recovery_finished.emit({
                'success': False,
                'error': f'Recovery failed: {str(e)}'
            })
