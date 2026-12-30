import os
import requests
import math
import tempfile
from PyQt5.QtCore import QObject, pyqtSignal, QRunnable, QThreadPool, QTimer, Qt
from PyQt5.QtGui import QImage
from image_storage import get_model_images_dir

try:
    from PIL import Image as PILImage, ImageOps as PILImageOps
except Exception:
    PILImage = None

MAX_IMAGE_AREA = 120_000  # ~0.12  MP cap // Reduced to 120 KP

def _process_and_write_image_bytes(content: bytes, dest_path: str, ext: str) -> None:
    """Resize if larger than MAX_IMAGE_AREA and strip metadata, saving back to dest_path.
    Prefer Pillow for robust format handling; fallback to QImage if Pillow unavailable or fails.
    """
    # Try Pillow path first
    if PILImage is not None:
        try:
            from io import BytesIO
            bio = BytesIO(content)
            with PILImage.open(bio) as im:
                # Normalize orientation from EXIF before stripping metadata
                try:
                    im = PILImageOps.exif_transpose(im)
                except Exception:
                    pass
                # Convert to a sane mode for saving (preserve alpha for PNG/WebP)
                fmt_hint = ext.lower().lstrip('.')
                preserve_alpha = fmt_hint in ("png", "webp") and ("A" in im.getbands())
                if not preserve_alpha and im.mode not in ("RGB", "L"):
                    im = im.convert("RGB")
                # Resize if needed
                w, h = im.size
                if w > 0 and h > 0 and (w * h) > MAX_IMAGE_AREA:
                    scale = math.sqrt(MAX_IMAGE_AREA / float(w * h))
                    new_w = max(1, int(w * scale))
                    new_h = max(1, int(h * scale))
                    # Use LANCZOS for downscale quality
                    im = im.resize((new_w, new_h), resample=PILImage.LANCZOS)
                # Strip metadata by not passing any exif/info
                save_kwargs = {}
                if fmt_hint in ("jpg", "jpeg"):
                    save_kwargs.update({"format": "JPEG", "quality": 85, "optimize": True, "progressive": True})
                elif fmt_hint == "png":
                    # Ensure palette is handled
                    if im.mode == "P":
                        im = im.convert("RGBA") if preserve_alpha else im.convert("RGB")
                    save_kwargs.update({"format": "PNG", "optimize": True, "compress_level": 9})
                elif fmt_hint == "webp":
                    save_kwargs.update({"format": "WEBP", "quality": 85, "method": 6})
                elif fmt_hint == "bmp":
                    save_kwargs.update({"format": "BMP"})
                else:
                    # Default to JPEG for unknowns
                    if im.mode not in ("RGB", "L"):
                        im = im.convert("RGB")
                    save_kwargs.update({"format": "JPEG", "quality": 85, "optimize": True, "progressive": True})
                # Overwrite file
                im.save(dest_path, **save_kwargs)
                return
        except Exception:
            # Fall through to QImage path
            pass

    # Fallback: QImage path
    try:
        qimg = QImage.fromData(content)
        if not qimg.isNull():
            w, h = qimg.width(), qimg.height()
            if w > 0 and h > 0 and (w * h) > MAX_IMAGE_AREA:
                scale = math.sqrt(MAX_IMAGE_AREA / float(w * h))
                new_w = max(1, int(w * scale))
                new_h = max(1, int(h * scale))
                qimg = qimg.scaled(new_w, new_h, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            # Choose format based on extension; QImage won't keep EXIF, so metadata is stripped
            fmt = None
            ext_lower = ext.lower().lstrip('.')
            if ext_lower in ('jpg', 'jpeg'):
                fmt = 'JPG'
            elif ext_lower == 'png':
                fmt = 'PNG'
            elif ext_lower == 'webp':
                fmt = 'WEBP'
            elif ext_lower == 'bmp':
                fmt = 'BMP'
            ok = qimg.save(dest_path, fmt if fmt else None)
            if ok:
                return
    except Exception:
        pass

    # Last resort: write raw bytes (no resize/metadata strip)
    with open(dest_path, 'wb') as f:
        f.write(content)
from database import DatabaseManager
from constants import MAX_CONCURRENT_DOWNLOADS
import time

_LOG_PATH = os.path.join(os.path.expanduser('~'), 'civitai_manager_debug.log')

def _append_log(msg: str):
    try:
        with open(_LOG_PATH, 'a', encoding='utf-8') as f:
            f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} - {msg}\n")
        # Also print critical messages to console
        if any(keyword in msg.lower() for keyword in ['error', 'failed', 'exception', 'crash']):
            print(f"[ERROR] {msg}")
    except Exception:
        pass

def get_debug_log_path():
    """Get the path to the debug log file"""
    return _LOG_PATH

class DownloadSignals(QObject):
    progress = pyqtSignal(str, 'qint64', 'qint64')  # file_name, received, total
    completed = pyqtSignal(str, str, float)  # file_name, file_path, file_size
    error = pyqtSignal(str, str)  # file_name, error_message

class PostProcessSignals(QObject):
    finished = pyqtSignal(str)  # file_name when post-processing is done
    error = pyqtSignal(str, str)  # file_name, error_message

class PostProcessTask(QRunnable):
    def __init__(self, db_manager, model_data, version, file_path, file_size, task_metadata):
        super().__init__()
        self.db_manager = db_manager
        self.model_data = model_data
        self.version = version
        self.file_path = file_path
        self.file_size = file_size
        self.task_metadata = task_metadata
        self.signals = PostProcessSignals()
        
    def run(self):
        try:
            file_name = self.task_metadata.get('file_name', 'unknown')
            _append_log(f"PostProcessTask.run: starting post-processing for '{file_name}'")
            
            # Record download to database if metadata available
            if hasattr(self, 'db_manager') and self.model_data and self.version and self.file_path:
                model_id = self.model_data.get('id')
                version_id = self.version.get('id')

                file_metadata = {
                    'file_sha256': self.task_metadata.get('file_sha256'),
                    'original_file_name': self.task_metadata.get('original_file_name'),
                }
                metadata_saved = self.db_manager.save_downloaded_model(
                    self.model_data, self.version, file_path=self.file_path,
                    original_file_id=self.task_metadata.get('original_file_id'),
                    **file_metadata,
                )
                if not metadata_saved:
                    self.db_manager.record_download(
                        self.model_data, self.version, self.file_path, self.file_size,
                        status="Failed", primary_tag=self.task_metadata.get('primary_tag'),
                        **file_metadata,
                    )
                    raise RuntimeError("Could not save model metadata. The file is on disk.")

                if not self.db_manager.is_model_downloaded(
                    model_id, version_id, file_path=self.file_path,
                ):
                    recorded = self.db_manager.record_download(
                        self.model_data, self.version, self.file_path, self.file_size,
                        status="Completed", primary_tag=self.task_metadata.get('primary_tag'),
                        **file_metadata,
                    )
                    if not recorded:
                        raise RuntimeError("Could not save download history. The file is on disk.")

                # Save preview images (up to 5) for THIS VERSION under a per-model folder
                try:
                    imgs = []
                    seen = set()

                    def _is_video(u: str) -> bool:
                        if not u or not isinstance(u, str):
                            return False
                        low = u.lower()
                        for ext in ('.mp4', '.webm', '.mov', '.mkv', '.avi'):
                            if low.endswith(ext) or ext in low:
                                return True
                        return False

                    def add_url(u):
                        if not u or not isinstance(u, str) or _is_video(u):
                            return
                        if u in seen:
                            return
                        seen.add(u)
                        imgs.append(u)

                    # Prefer images from the exact version being downloaded
                    for img in (self.version.get('images') or []):
                        if isinstance(img, dict):
                            add_url(img.get('url') or img.get('thumbnail'))
                        else:
                            add_url(str(img))
                        if len(imgs) >= 5:
                            break

                    # Fallback to model-level gallery only if version has no images
                    if not imgs:
                        for key in ('images', 'gallery', 'modelImages'):
                            for img in (self.model_data.get(key) or []):
                                if isinstance(img, dict):
                                    add_url(img.get('url') or img.get('thumbnail'))
                                else:
                                    add_url(str(img))
                                if len(imgs) >= 5:
                                    break
                            if len(imgs) >= 5:
                                break

                    # Compute per-model images directory under the model's download directory
                    saved_paths = []
                    if imgs:
                        model_name = self.model_data.get('name', 'model')
                        model_id = self.model_data.get('id')
                        images_dir = get_model_images_dir(model_name, model_id)
                        os.makedirs(images_dir, exist_ok=True)

                        for i, url in enumerate(imgs[:5]):
                            try:
                                with requests.get(url, timeout=20) as r:
                                    if r.status_code == 200:
                                        ext = os.path.splitext(url.split('?')[0])[1] or '.jpg'
                                        img_path = os.path.join(images_dir, f"v{version_id}_img_{i+1}{ext}")
                                        with tempfile.TemporaryDirectory(dir=images_dir) as staging_dir:
                                            staging_path = os.path.join(staging_dir, f"preview{ext}")
                                            _process_and_write_image_bytes(r.content, staging_path, ext)
                                            os.replace(staging_path, img_path)
                                        saved_paths.append(img_path)
                            except Exception:
                                continue

                    # Persist full metadata and saved image paths (upsert)
                    try:
                        if saved_paths:
                            self.db_manager.save_downloaded_model(
                                self.model_data,
                                self.version,
                                image_paths=saved_paths,
                            )
                    except Exception as e:
                        _append_log(f"PostProcessTask.run: save_downloaded_model failed: {e}")
                except Exception as e:
                    _append_log(f"PostProcessTask.run: image saving failed: {e}")
                    
            _append_log(f"PostProcessTask.run: completed post-processing for '{file_name}'")
            self.signals.finished.emit(file_name)
            
        except Exception as e:
            file_name = self.task_metadata.get('file_name', 'unknown')
            _append_log(f"PostProcessTask.run: failed post-processing for '{file_name}': {e}")
            self.signals.error.emit(file_name, str(e))

class DownloadTask(QRunnable):
    def __init__(self, file_name, url, save_path, api_key=None, model_data=None, version=None):
        super().__init__()
        self.file_name = file_name
        self.url = url
        self.save_path = save_path
        self.api_key = api_key
        self.signals = DownloadSignals()
        self.is_cancelled = False
        # optional metadata used to record history
        self.model_data = model_data
        self.version = version
    
    def run(self):
        part_path = None
        response = None
        try:
            if self.is_cancelled:
                return
            if os.path.lexists(self.save_path):
                raise FileExistsError(f"Destination already exists: {self.save_path}")

            print(f"DownloadTask.run: starting download '{self.file_name}' from {self.url}")
            headers = {"Authorization": f"Bearer {self.api_key}"} if self.api_key else {}
            response = requests.get(self.url, headers=headers, stream=True, timeout=30)
            response.raise_for_status()
            
            total_size = int(response.headers.get('content-length', 0))
            downloaded = 0
            directory = os.path.dirname(os.path.abspath(self.save_path))
            os.makedirs(directory, exist_ok=True)
            with tempfile.NamedTemporaryFile(
                mode='wb', dir=directory, prefix='.download-', suffix='.part', delete=False,
            ) as stream:
                part_path = stream.name
                for chunk in response.iter_content(chunk_size=8192):
                    if self.is_cancelled:
                        return
                    stream.write(chunk)
                    downloaded += len(chunk)
                    self.signals.progress.emit(self.file_name, downloaded, total_size)

            if self.is_cancelled:
                return
            if total_size > 0 and downloaded != total_size:
                raise IOError(
                    f"Incomplete download: received {downloaded} of {total_size} bytes"
                )
            
            # Publish atomically without replacing a file created during the transfer.
            if os.name == 'nt':
                os.rename(part_path, self.save_path)
                part_path = None
            else:
                os.link(part_path, self.save_path)
            self.signals.completed.emit(self.file_name, self.save_path, downloaded / 1024 / 1024)
        except Exception as e:
            if not self.is_cancelled:
                self.signals.error.emit(self.file_name, str(e))
        finally:
            if part_path is not None:
                try:
                    os.remove(part_path)
                except OSError as error:
                    _append_log(f"Could not clean up partial download '{part_path}': {error}")
            try:
                if response is not None:
                    response.close()
            except Exception:
                pass
    
    def cancel(self):
        self.is_cancelled = True

class DownloadManager(QObject):
    downloads_changed = pyqtSignal()
    download_started = pyqtSignal(str)  # file_name
    download_queued = pyqtSignal(str)   # file_name
    download_file_completed = pyqtSignal(str)  # file_name - model file downloaded
    download_gathering_images = pyqtSignal(str)  # file_name - gathering images
    download_fully_completed = pyqtSignal(str)  # file_name - everything done
    download_failed = pyqtSignal(str, str)  # file_name, error_message

    def __init__(self, db_manager):
        super().__init__()
        self.db_manager = db_manager
        self.thread_pool = QThreadPool()
        self.thread_pool.setMaxThreadCount(MAX_CONCURRENT_DOWNLOADS)
        self.active_downloads = []
        self.queued_downloads = []
        self.download_tasks = {}
        self.download_status = {}  # Track download phases: 'downloading', 'gathering_images', 'completed'
        self.shutting_down = False
        self.post_process_tasks = set()
    
    def add_download(self, task):
        if self.shutting_down:
            _append_log(f"add_download: rejected '{task.file_name}' because shutdown has started")
            return False
        # The UI tracks tasks by name, and the destination must also have one owner.
        destination = os.path.normcase(os.path.abspath(task.save_path))
        if task.file_name in self.download_status or any(
            other.file_name == task.file_name
            or os.path.normcase(os.path.abspath(other.save_path)) == destination
            for other in self.active_downloads + self.queued_downloads
        ):
            _append_log(f"add_download: duplicate file or destination, skipping '{task.file_name}'")
            return False
        print(f"DownloadManager.add_download: received task '{task.file_name}'")
        _append_log(f"add_download: received '{task.file_name}'")
        self.debug_queue_state()

        task.signals.completed.connect(
            lambda name, path, size: self._on_task_completed(task, name, path, size)
        )
        task.signals.error.connect(
            lambda name, error: self._on_task_error(task, name, error)
        )
        task.setAutoDelete(False)

        if len(self.active_downloads) < MAX_CONCURRENT_DOWNLOADS:
            self._reserve_download_slot(task)
            return self._start_next_task(task)

        self.queued_downloads.append(task)
        self.download_queued.emit(task.file_name)
        self.downloads_changed.emit()
        return True

    def get_active_downloads(self):
        return self.active_downloads
    
    def get_queued_downloads(self):
        return self.queued_downloads

    def begin_shutdown(self):
        self.shutting_down = True
        for task in list(self.active_downloads + self.queued_downloads):
            try:
                task.cancel()
            except Exception:
                pass
        self.queued_downloads = []
        # Let pending post-processing register files already published to disk.
        # Pending transfers check cancellation before opening a connection.

    def wait_for_workers(self, timeout_ms=3000):
        try:
            return bool(self.thread_pool.waitForDone(timeout_ms))
        except Exception:
            return False

    def has_active_workers(self):
        try:
            return self.thread_pool.activeThreadCount() > 0 or bool(self.post_process_tasks)
        except Exception:
            return True
        
    def get_download_status(self, file_name):
        """Get current status of a download: 'downloading', 'gathering_images', 'completed', or None"""
        return self.download_status.get(file_name)
    
    def cancel_download(self, file_name):
        task = self.download_tasks.get(file_name)
        if task is None:
            return

        task.cancel()
        self._record_transfer_failure(task)
        self.download_status.pop(file_name, None)
        self._release_download_slot(task)
        self.downloads_changed.emit()

    def debug_queue_state(self):
        """Log current queue state for debugging"""
        try:
            _append_log(f"=== QUEUE STATE DEBUG ===")
            _append_log(f"Active downloads: {len(self.active_downloads)}")
            for i, task in enumerate(self.active_downloads):
                try:
                    name = getattr(task, 'file_name', '<no name>')
                    _append_log(f"  Active {i}: {name}")
                except:
                    _append_log(f"  Active {i}: <invalid task>")
                    
            _append_log(f"Queued downloads: {len(self.queued_downloads)}")
            for i, task in enumerate(self.queued_downloads):
                try:
                    name = getattr(task, 'file_name', '<no name>')
                    _append_log(f"  Queued {i}: {name}")
                except:
                    _append_log(f"  Queued {i}: <invalid task>")
                    
            _append_log(f"Download tasks mapping: {len(self.download_tasks)}")
            _append_log(f"Download status mapping: {len(self.download_status)}")
            _append_log(f"Thread pool active count: {self.thread_pool.activeThreadCount()}")
            _append_log(f"Thread pool max threads: {self.thread_pool.maxThreadCount()}")
            _append_log(f"=== END QUEUE STATE ===")
        except Exception as e:
            _append_log(f"debug_queue_state: error logging state: {e}")
            # emit change
            try:
                self.downloads_changed.emit()
            except Exception:
                pass

    def _reserve_download_slot(self, task):
        self.active_downloads.append(task)
        self.download_tasks[task.file_name] = task
        self.download_status[task.file_name] = 'downloading'

    def _release_download_slot(self, task):
        self.active_downloads.remove(task)
        self.download_tasks.pop(task.file_name, None)
        if not self.shutting_down and self.queued_downloads:
            next_task = self.queued_downloads.pop(0)
            self._reserve_download_slot(next_task)
            QTimer.singleShot(100, lambda: self._start_next_task(next_task))

    def _on_task_completed(self, task, file_name, file_path, file_size):
        if task not in self.active_downloads:
            return
        self.download_status[file_name] = 'gathering_images'
        self._release_download_slot(task)
        self.download_file_completed.emit(file_name)
        # Offload heavy post-processing work to background thread
        if task.model_data and task.version:
            self.download_gathering_images.emit(file_name)
            post_task = None
            try:
                # Create metadata for the post-processing task
                task_metadata = {
                    'file_name': file_name,
                    'original_file_name': getattr(task, 'original_file_name', None),
                    'original_file_id': getattr(task, 'original_file_id', None),
                    'file_sha256': getattr(task, 'file_sha256', None),
                    'primary_tag': getattr(task, 'primary_tag', None)
                }
                
                # Create and start post-processing task
                post_task = PostProcessTask(
                    self.db_manager,
                    task.model_data,
                    task.version,
                    file_path,
                    file_size,  # file_size is passed in MB
                    task_metadata
                )
                
                # Connect signals to handle completion
                post_task.signals.finished.connect(self._on_post_process_finished)
                post_task.signals.error.connect(self._on_post_process_error)
                self.post_process_tasks.add(post_task)
                post_task.signals.finished.connect(
                    lambda _file_name, task=post_task: self.post_process_tasks.discard(task)
                )
                post_task.signals.error.connect(
                    lambda _file_name, _error, task=post_task: self.post_process_tasks.discard(task)
                )
                
                # Start the post-processing in background
                try:
                    post_task.setAutoDelete(False)
                except Exception:
                    pass
                self.thread_pool.start(post_task)
                
                _append_log(f"_on_task_completed: started post-processing for '{file_name}'")
                
            except Exception as e:
                _append_log(f"_on_task_completed: failed to start post-processing for '{file_name}': {e}")
                self.post_process_tasks.discard(post_task)
                self._on_post_process_error(file_name, str(e))
        else:
            self._on_post_process_finished(file_name)

    def _on_post_process_finished(self, file_name):
        """Called when post-processing (DB updates, image downloads) completes in background"""
        _append_log(f"_on_post_process_finished: post-processing completed for '{file_name}'")
        
        # Mark download as fully completed
        self.download_status[file_name] = 'completed'
        
        # Emit signal that download is fully complete
        try:
            self.download_fully_completed.emit(file_name)
        except Exception:
            pass
            
        # Clean up status tracking
        try:
            if file_name in self.download_status:
                del self.download_status[file_name]
        except Exception:
            pass
            
        # Refresh UI
        try:
            self.downloads_changed.emit()
        except Exception:
            pass
            
    def _on_post_process_error(self, file_name, error_message):
        _append_log(f"Post-processing failed for '{file_name}': {error_message}")
        self._report_download_failure(file_name, error_message)

    def _report_download_failure(self, file_name, error_message):
        self.download_status.pop(file_name, None)
        self.download_failed.emit(file_name, error_message)
        self.downloads_changed.emit()

    def _start_next_task(self, task):
        if self.shutting_down or task not in self.active_downloads:
            return False
        try:
            self.thread_pool.start(task)
        except Exception as error:
            self._on_task_error(task, task.file_name, str(error))
            return False

        self.download_started.emit(task.file_name)
        self.downloads_changed.emit()
        return True

    def _record_transfer_failure(self, task):
        if not task.model_data or not task.version:
            return
        try:
            self.db_manager.record_download(
                task.model_data,
                task.version,
                task.save_path,
                0,
                status="Failed",
                original_file_name=getattr(task, 'original_file_name', None),
                file_sha256=getattr(task, 'file_sha256', None),
                primary_tag=getattr(task, 'primary_tag', None),
            )
        except Exception as error:
            _append_log(f"Could not record failed download '{task.file_name}': {error}")

    def _on_task_error(self, task, file_name, error_message):
        if task not in self.active_downloads:
            return
        self._record_transfer_failure(task)
        self._release_download_slot(task)
        self._report_download_failure(file_name, error_message)
