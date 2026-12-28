# downloaded_manager.py - Downloaded models functionality
import logging
from functools import wraps

from PyQt5.QtGui import QPixmap
from PyQt5.QtCore import QObject, QThread, Qt, pyqtSignal, pyqtSlot
from ui_components import ModelCard
from window_parts.downloaded_aggregator import aggregate_downloaded
from window_parts.downloaded_filters import ActiveFilters
from window_parts.filter_profiles import DownloadedFilterProfile, SearchFilterProfile
from window_parts.model_filter_utils import ModelFilterUtils

LOGGER = logging.getLogger(__name__)

GRID_COLUMNS = 4
IMMEDIATE_RENDER_THRESHOLD = 12
RENDER_BATCH_SIZE = 6
RENDER_TIMER_INTERVAL_MS = 16
SCROLL_BOTTOM_THRESHOLD = 100
SEARCH_CACHE_SIZE = 21
LAZY_RENDER_THRESHOLD = 100
LAZY_RENDER_BATCH_SIZE = 28


def _downloaded_db_change_token(db_manager):
    with db_manager._lock:
        connection = db_manager.conn
        data_version = connection.execute("PRAGMA data_version").fetchone()[0]
        return connection.total_changes, data_version


class DownloadedModelsWorker(QThread):
    loaded = pyqtSignal(object, object)
    failed = pyqtSignal(str)

    def __init__(self, db_manager, parent=None):
        super().__init__(parent)
        self.db_manager = db_manager

    def run(self):
        try:
            with self.db_manager._lock:
                revision = _downloaded_db_change_token(self.db_manager)
                models = self.db_manager.get_downloaded_models() or []
                get_versions = getattr(self.db_manager, 'get_model_versions', None)
                aggregated = aggregate_downloaded(models, get_versions)
            self.loaded.emit(revision, aggregated)
        except Exception as error:
            LOGGER.exception("Error loading downloaded models")
            self.failed.emit(str(error))


class DownloadedModelsLoadReceiver(QObject):
    def __init__(self, manager, parent=None):
        super().__init__(parent if isinstance(parent, QObject) else None)
        self.manager = manager

    @pyqtSlot(object, object)
    def loaded(self, revision, aggregated):
        self.manager._on_downloaded_models_loaded(revision, aggregated)

    @pyqtSlot(str)
    def failed(self, error):
        self.manager._on_downloaded_models_load_failed(error)

    @pyqtSlot()
    def finished(self):
        self.manager._on_downloaded_models_worker_finished()


def _log_errors(fallback=None):
    def decorate(method):
        @wraps(method)
        def wrapped(self, *args, **kwargs):
            try:
                return method(self, *args, **kwargs)
            except Exception:
                LOGGER.exception("%s failed", method.__name__)
                return fallback

        return wrapped

    return decorate


class DownloadedManager:
    """Manages downloaded models functionality."""
    
    def __init__(self, main_window):
        self.main_window = main_window
        self.filter_utils = ModelFilterUtils()
        self._downloaded_worker = None
        self._downloaded_load_receiver = DownloadedModelsLoadReceiver(
            self, main_window
        )
        self._pending_apply_downloaded_filters = True
        self._pending_configure_downloaded_filters = False
        self._reload_downloaded_after_worker = False

    @staticmethod
    def _clear_grid(grid_layout):
        while grid_layout.count():
            item = grid_layout.takeAt(0)
            widget = item.widget() if item else None
            if widget:
                widget.setParent(None)

    def _show_summary_status(self, filtered_count):
        main = self.main_window
        query = main.search_input.text().strip()
        total_count = len(main._left_agg_downloaded) if hasattr(main, '_left_agg_downloaded') else 0

        if query:
            main.status_bar.showMessage(
                f"Showing {filtered_count} of {total_count} downloaded models (filtered)"
            )
        else:
            main.status_bar.showMessage(f"Showing {total_count} downloaded models")
    
    def show_downloaded_explorer(self):
        """Show downloaded models in the left grid panel."""
        LOGGER.debug("Switching to downloaded explorer")
        main = self.main_window
        
        # Record previous view for caching and selection preservation
        prev_view = getattr(main, 'current_left_view', 'search')
        LOGGER.debug("Previous view was %s", prev_view)
        
        # Save current model selection for restoration later
        current_model_id = None
        current_version_id = None
        try:
            if hasattr(main, 'current_model') and main.current_model:
                current_model_id = main.current_model.get('id')
            if hasattr(main, 'current_version') and main.current_version:
                current_version_id = main.current_version.get('id')
            main._saved_selection = {
                'model_id': current_model_id,
                'version_id': current_version_id,
                'view': prev_view
            }
        except Exception:
            LOGGER.debug("Could not save the current selection", exc_info=True)
        
        # Cache search results when switching away
        try:
            if prev_view == 'search' and getattr(main, 'model_cards', None):
                cached = []
                for c in main.model_cards[:SEARCH_CACHE_SIZE]:
                    try:
                        md = getattr(c, 'model_data', None) or {}
                        cached.append(md)
                    except Exception:
                        LOGGER.debug("Could not cache a model card", exc_info=True)
                        continue
                main._search_cache = cached
        except Exception:
            LOGGER.debug("Could not cache search results", exc_info=True)
        
        # Update current view
        LOGGER.debug("Setting current_left_view to downloaded")
        try:
            if hasattr(main, 'custom_tags_input'):
                main._saved_custom_tags = main.custom_tags_input.text()
        except Exception:
            LOGGER.debug("Could not save custom tags", exc_info=True)
        try:
            if hasattr(main, 'enter_downloaded_mode'):
                main.enter_downloaded_mode()
            else:
                main.current_left_view = 'downloaded'
        except Exception:
            LOGGER.exception("Could not enter downloaded mode; setting the view directly")
            main.current_left_view = 'downloaded'
        
        # UI appearance is now centralized by mode controller
        LOGGER.debug("Updating UI appearance for downloaded mode")
        
        # Load downloaded models first
        LOGGER.debug("Loading downloaded models")
        try:
            # Disable search pagination
            LOGGER.debug("Disabling search pagination")
            try:
                main.model_has_more = False
                main.search_cursor = None
                main.model_page = 0
            except Exception:
                LOGGER.debug("Could not reset search pagination", exc_info=True)
            
            LOGGER.debug("Loading left-panel downloaded models")
            self.load_downloaded_models_left(
                apply_filters=True, configure_filters=True
            )

        except Exception as e:
            LOGGER.exception("Error showing downloaded explorer")
            main.status_bar.showMessage(f"Error showing downloaded models: {e}")
    
    @_log_errors()
    def setup_downloaded_filters(self):
        """Configure filter options for downloaded explorer mode."""
        DownloadedFilterProfile(self.get_available_tags).apply(self.main_window)
    
    def get_available_tags(self, models=None):
        """Get available main tags from downloaded model data."""
        main = self.main_window
        
        try:
            if models is None:
                models = main.db_manager.get_downloaded_models() or []
            
            # Collect unique main tags from downloaded models
            main_tags = set()
            for item in models:
                main_tag = self._resolve_main_tag_alias(item.get('main_tag'))
                if main_tag and main_tag.strip():
                    main_tags.add(main_tag.strip())
            
            # Convert to sorted list
            available_tags = sorted(list(main_tags))
            return available_tags
            
        except Exception:
            LOGGER.exception("Error getting main tags from downloaded models")
            # Fallback to all MainTag enum values if there's an error
            from constants import MainTag
            return [tag.value for tag in MainTag]

    def _resolve_main_tag_alias(self, tag):
        settings_manager = getattr(self.main_window, "settings_manager", None)
        if settings_manager and tag:
            return settings_manager.resolve_main_tag(tag)
        return tag
    
    @_log_errors()
    def restore_search_filters(self):
        """Restore original filter options when returning to search explorer."""
        snapshot = getattr(self.main_window, '_original_filter_snapshot', None)
        if snapshot is not None:
            SearchFilterProfile(snapshot).apply(self.main_window)
    
    def load_downloaded_models_left(self, apply_filters=True, configure_filters=False):
        """Load downloaded models into the left-hand model grid."""
        main = self.main_window

        main._last_downloaded_file_path = None
        if hasattr(main, '_update_show_in_folder_state'):
            main._update_show_in_folder_state()

        if not getattr(main, '_downloaded_lazy_scroll_connected', False):
            main.scroll_area.verticalScrollBar().valueChanged.connect(
                self.load_more_downloaded_models_if_needed
            )
            main._downloaded_lazy_scroll_connected = True

        self._pending_apply_downloaded_filters = apply_filters
        self._pending_configure_downloaded_filters = configure_filters
        try:
            self._clear_grid(main.model_grid_layout)
            main.model_cards = []
            revision = self._downloaded_db_change_token()
        except Exception:
            LOGGER.exception("Could not prepare downloaded models load")
            main.status_bar.showMessage("Error fetching downloaded models")
            return

        if (
            hasattr(main, '_left_agg_downloaded')
            and getattr(main, '_left_agg_downloaded_revision', None) == revision
        ):
            self._finish_downloaded_models_load()
            return

        worker = self._downloaded_worker
        if worker is not None and worker.isRunning():
            return

        main.status_bar.showMessage("Loading downloaded models...")
        worker = DownloadedModelsWorker(main.db_manager, main)
        self._downloaded_worker = worker
        worker.loaded.connect(self._downloaded_load_receiver.loaded)
        worker.failed.connect(self._downloaded_load_receiver.failed)
        worker.finished.connect(self._downloaded_load_receiver.finished)
        worker.finished.connect(worker.deleteLater)
        worker.start()

    def _downloaded_db_change_token(self):
        return _downloaded_db_change_token(self.main_window.db_manager)

    def _on_downloaded_models_loaded(self, revision, aggregated):
        if revision != self._downloaded_db_change_token():
            self._reload_downloaded_after_worker = True
            return

        for model in aggregated.values():
            model["main_tag"] = self._resolve_main_tag_alias(
                model.get("main_tag")
            )
        self.main_window._left_agg_downloaded = aggregated
        self.main_window._left_agg_downloaded_revision = revision
        self._finish_downloaded_models_load()

    def _on_downloaded_models_load_failed(self, error):
        LOGGER.error("Could not fetch downloaded models: %s", error)
        self.main_window.status_bar.showMessage(
            f"Error fetching downloaded models: {error}"
        )

    def _on_downloaded_models_worker_finished(self):
        self._downloaded_worker = None
        if self._reload_downloaded_after_worker:
            self._reload_downloaded_after_worker = False
            self.load_downloaded_models_left(
                self._pending_apply_downloaded_filters,
                self._pending_configure_downloaded_filters,
            )

    def _finish_downloaded_models_load(self):
        if self._pending_configure_downloaded_filters:
            self.setup_downloaded_filters()
        if self._pending_apply_downloaded_filters:
            self.filter_downloaded_models()
        if self._pending_configure_downloaded_filters:
            saved_selection = getattr(self.main_window, '_saved_selection', {})
            if (
                saved_selection.get('view') == 'search'
                and saved_selection.get('model_id')
            ):
                self.restore_downloaded_selection(
                    saved_selection.get('model_id'),
                    saved_selection.get('version_id'),
                )
    
    @_log_errors()
    def restore_downloaded_selection(self, target_model_id, target_version_id=None):
        """Try to restore model selection in downloaded explorer."""
        main = self.main_window
        if not hasattr(main, 'model_cards') or not main.model_cards:
            return

        for card in main.model_cards:
            card_model_data = getattr(card, 'model_data', {})
            if (card_model_data.get('id') == target_model_id or
                card_model_data.get('model_id') == target_model_id):
                # Found the matching model card, simulate click
                if hasattr(card, 'clicked'):
                    card.clicked.emit(card_model_data)
                break
    
    def load_downloaded_models(self):
        """Load downloaded models into the right panel grid (original functionality)."""
        main = self.main_window
        
        # Clear existing
        self._clear_grid(main.downloaded_grid_layout)
        
        models = []
        try:
            models = main.db_manager.get_downloaded_models()
        except Exception:
            LOGGER.exception("Could not fetch downloaded models for the right panel")
            models = []

        get_versions = getattr(
            getattr(main, 'db_manager', None), 'get_model_versions', None
        )
        aggregated = aggregate_downloaded(models, get_versions)
        for model in aggregated.values():
            model["main_tag"] = self._resolve_main_tag_alias(
                model.get("main_tag")
            )
        
        selected_types = (
            None if main.model_type_combo.is_all_selected()
            else main.model_type_combo.selected_values()
        )
        selected_bases = (
            None if main.base_model_combo.is_all_selected()
            else main.base_model_combo.selected_values()
        )
        filtered_models = [
            md for md in aggregated.values()
            if self._matches_selected_model_type(md, selected_types)
            and self._matches_selected_base_model(md, selected_bases)
        ]

        # Render aggregated cards
        for md in filtered_models:
            self.create_and_add_card(
                md, {}, grid_layout=main.downloaded_grid_layout
            )
    
    @_log_errors()
    def show_downloaded_model_details(self, model_data):
        """Show downloaded model details in details panel."""
        main = self.main_window

        # Mark that we're routing through downloaded-explorer
        try:
            main._incoming_show_from_downloaded = True
        except Exception:
            LOGGER.debug("Could not set the downloaded detail routing flag", exc_info=True)

        # Suppress initial API image loading
        try:
            main._suppress_details_initial_load = True
        except Exception:
            LOGGER.debug("Could not suppress the initial details image load", exc_info=True)

        main.current_version = None
        main.show_model_details(model_data)

        downloaded_versions = {
            str(version_id)
            for version_id in (model_data.get('_downloaded_versions') or [])
            if version_id
        }
        selected_row = -1
        for index in range(main.version_list.count()):
            item = main.version_list.item(index)
            version = item.data(Qt.UserRole) or {}
            version_id = version.get('id') or version.get('version_id')
            if str(version_id) in downloaded_versions:
                selected_row = index
                break
        if selected_row < 0 and main.version_list.count():
            selected_row = 0
        if selected_row >= 0:
            main.version_list.setCurrentRow(selected_row)

        main._last_downloaded_file_path = None

        try:
            main._suppress_details_initial_load = False
            main._incoming_show_from_downloaded = False
        except Exception:
            LOGGER.debug("Could not reset downloaded detail routing flags", exc_info=True)

        # Disable download button (already downloaded)
        main.download_btn.setEnabled(False)
        main.download_btn.setVisible(False)

        try:
            if hasattr(main, 'show_in_folder_btn'):
                main.show_in_folder_btn.setVisible(True)
                try:
                    main._update_show_in_folder_state()
                except Exception:
                    LOGGER.exception("Could not update the show-in-folder button state")
                    main.show_in_folder_btn.setEnabled(False)
        except Exception:
            LOGGER.debug("Could not configure the show-in-folder button", exc_info=True)

        try:
            if hasattr(main, 'downloaded_filename_group'):
                main.downloaded_filename_group.setVisible(False)
        except Exception:
            LOGGER.debug("Could not hide the downloaded filename group", exc_info=True)

    def filter_downloaded_models(self):
        """Filter downloaded models by search text and filters, with progressive rendering."""
        main = self.main_window
        if not hasattr(main, '_left_agg_downloaded'):
            return

        active_filters = self._read_filters()

        try:
            main.progressive_render_timer.stop()
        except Exception:
            LOGGER.debug("Could not stop progressive rendering before filtering", exc_info=True)

        main.lazy_downloaded_rendering = False
        main.filtered_models_queue = []
        main.rendered_count = 0

        try:
            self._clear_grid(main.model_grid_layout)
            main.model_cards = []
            main.scroll_area.verticalScrollBar().setValue(0)
        except Exception:
            LOGGER.exception("Could not clear the downloaded model grid")

        filtered_models = []
        for k, md in main._left_agg_downloaded.items():
            if active_filters.matches(md):
                filtered_models.append((k, md))

        filtered_models = self.filter_utils.sort_downloaded_models(
            filtered_models, active_filters.sort
        )

        main.filtered_models_queue = filtered_models
        main.render_batch_size = RENDER_BATCH_SIZE
        main.rendered_count = 0

        total_count = len(main._left_agg_downloaded)
        filtered_count = len(filtered_models)
        main.lazy_downloaded_rendering = total_count > LAZY_RENDER_THRESHOLD
        main.lazy_render_target = min(LAZY_RENDER_BATCH_SIZE, filtered_count)

        filter_parts = active_filters.describe()

        if filter_parts:
            filter_desc = ", ".join(filter_parts)
            main.status_bar.showMessage(
                f"Filtering by {filter_desc}... (found {filtered_count} of {total_count} models)"
            )
        else:
            main.status_bar.showMessage(f"Loading {total_count} downloaded models...")

        if filtered_models:
            if len(filtered_models) <= IMMEDIATE_RENDER_THRESHOLD:
                main.lazy_downloaded_rendering = False
                main.filtered_models_queue = []
                self.render_all_immediately(filtered_models)
            else:
                main.progressive_render_timer.start(RENDER_TIMER_INTERVAL_MS)
        else:
            if filter_parts:
                main.status_bar.showMessage("No downloaded models match the selected filters")
            else:
                main.status_bar.showMessage("No downloaded models found")

    def _read_filters(self):
        main = self.main_window
        query = main.search_input.text().strip().lower()
        selected_types = (
            None if main.model_type_combo.is_all_selected()
            else tuple(main.model_type_combo.selected_values())
        )
        selected_bases = (
            None if main.base_model_combo.is_all_selected()
            else tuple(main.base_model_combo.selected_values())
        )
        selected_tags = (
            None if main.tag_filter.is_all_selected()
            else tuple(main.tag_filter.selected_values())
        )

        return ActiveFilters(
            query=query,
            types=selected_types,
            bases=selected_bases,
            tags=selected_tags,
            sort=main.sort_combo.currentData(),
            predicates=(
                lambda model_data: (
                    not query
                    or query in (model_data.get('name') or '').lower()
                ),
                lambda model_data: self._matches_selected_model_type(
                    model_data, selected_types
                ),
                lambda model_data: self._matches_selected_base_model(
                    model_data, selected_bases
                ),
                lambda model_data: self._matches_selection(
                    selected_tags,
                    lambda data, tag: self.filter_utils.has_tag(data, tag),
                    model_data,
                ),
            ),
            type_labels=(
                tuple(main.model_type_combo.selected_labels())
                if selected_types is not None else ()
            ),
            base_labels=(
                tuple(main.base_model_combo.selected_labels())
                if selected_bases is not None else ()
            ),
            tag_labels=(
                tuple(main.tag_filter.selected_labels())
                if selected_tags is not None else ()
            ),
        )

    @staticmethod
    def _matches_selection(selected, predicate, item):
        if selected is None:
            return True
        return bool(selected) and any(
            predicate(item, value) for value in selected
        )

    @_log_errors()
    def load_more_downloaded_models_if_needed(self, value=None):
        """Resume lazy card rendering when the downloaded grid is near its bottom."""
        main = self.main_window
        if (
            getattr(main, '_relayout_in_progress', False)
            or getattr(main, 'current_left_view', 'search') != 'downloaded'
            or not getattr(main, 'lazy_downloaded_rendering', False)
            or not getattr(main, 'filtered_models_queue', None)
            or main.progressive_render_timer.isActive()
        ):
            return

        scrollbar = main.scroll_area.verticalScrollBar()
        if (
            scrollbar.maximum() > 0
            and scrollbar.value()
            < scrollbar.maximum() - SCROLL_BOTTOM_THRESHOLD
        ):
            return

        remaining = len(main.filtered_models_queue)
        main.lazy_render_target = main.rendered_count + min(
            LAZY_RENDER_BATCH_SIZE, remaining
        )
        main.progressive_render_timer.start(RENDER_TIMER_INTERVAL_MS)

    @_log_errors(True)
    def _matches_downloaded_base_model(self, model_data, filter_base):
        if not filter_base:
            return True

        downloaded_versions = model_data.get('_downloaded_versions') or []
        versions = model_data.get('modelVersions') or model_data.get('versions') or []

        if downloaded_versions and versions:
            for version in versions:
                if not isinstance(version, dict):
                    continue
                version_id = version.get('id') or version.get('version_id')
                if version_id in downloaded_versions:
                    base_model = version.get('baseModel') or version.get('base_model')
                    if base_model and self.filter_utils.matches_base_model(
                        str(base_model), filter_base
                    ):
                        return True

        base_model = self.filter_utils.get_base_model(model_data)
        return self.filter_utils.matches_base_model(base_model, filter_base)
    def _matches_selected_model_type(self, model_data, selected_types):
        model_type = self.filter_utils.get_model_type(model_data)
        return self._matches_selection(
            selected_types,
            lambda _data, filter_type: self.filter_utils.matches_model_type(
                model_type, filter_type
            ),
            model_data,
        )

    def _matches_selected_base_model(self, model_data, selected_bases):
        return self._matches_selection(
            selected_bases,
            lambda data, filter_base: self._matches_downloaded_base_model(
                data, filter_base
            ),
            model_data,
        )

    def render_all_immediately(self, models_list):
        """Render all cards immediately for small result sets."""
        main = self.main_window
        try:
            missing_map = {}
            if hasattr(main, 'db_manager'):
                missing_map = main.db_manager.get_missing_status_map() or {}
        except Exception:
            LOGGER.exception("Could not load missing-file status for downloaded models")
            missing_map = {}

        for k, md in models_list:
            self.create_and_add_card(md, missing_map)

        try:
            main.relayout_model_cards()
        except Exception:
            LOGGER.exception("Could not relayout downloaded model cards")

        self._show_summary_status(len(models_list))

    def render_next_batch(self):
        """Render the next batch of filtered models progressively."""
        main = self.main_window
        try:
            main._ensure_model_grid_layout()
            if not hasattr(main, 'filtered_models_queue') or not main.filtered_models_queue:
                main.progressive_render_timer.stop()
                self.finish_progressive_rendering()
                return

            missing_map = {}
            try:
                if hasattr(main, 'db_manager'):
                    missing_map = main.db_manager.get_missing_status_map() or {}
            except Exception:
                LOGGER.exception("Could not load missing-file status for downloaded models")

            batch_count = 0
            first_new_card = len(main.model_cards)
            while (
                batch_count < main.render_batch_size
                and main.filtered_models_queue
                and (
                    not getattr(main, 'lazy_downloaded_rendering', False)
                    or main.rendered_count < main.lazy_render_target
                )
            ):
                k, md = main.filtered_models_queue.pop(0)
                self.create_and_add_card(md, missing_map)
                batch_count += 1
                main.rendered_count += 1

            columns = main.compute_columns()
            for index in range(first_new_card, len(main.model_cards)):
                card = main.model_cards[index]
                main.model_grid_layout.addWidget(
                    card, index // columns, index % columns
                )

            total_to_render = main.rendered_count + len(main.filtered_models_queue)
            main.status_bar.showMessage(
                f"Loading... ({main.rendered_count}/{total_to_render} models)"
            )

            if not main.filtered_models_queue:
                main.progressive_render_timer.stop()
                self.finish_progressive_rendering()
            elif (
                getattr(main, 'lazy_downloaded_rendering', False)
                and main.rendered_count >= main.lazy_render_target
            ):
                main.progressive_render_timer.stop()
                main.status_bar.showMessage(
                    f"Showing {main.rendered_count} of {total_to_render} downloaded models; "
                    "scroll to load more"
                )
                self.load_more_downloaded_models_if_needed()

        except Exception:
            main.progressive_render_timer.stop()
            LOGGER.exception("Error in progressive rendering")

    @_log_errors()
    def create_and_add_card(self, model_data, missing_map, grid_layout=None):
        """Create and add a single model card."""
        main = self.main_window
        card = ModelCard(model_data)
        card.clicked.connect(main.show_downloaded_model_details)

        imgs = model_data.get('_images') or []
        if imgs:
            try:
                pix = QPixmap(imgs[0])
                if not pix.isNull():
                    card.set_image(pix)
            except Exception:
                LOGGER.exception("Could not load downloaded model thumbnail")

        try:
            model_id = (
                model_data.get('id')
                or model_data.get('model_id')
                or model_data.get('_db_id')
            )
            if model_id in missing_map:
                card.setStyleSheet(
                    card.styleSheet()
                    + '\nModelCard { background-color: #664; border: 2px solid #ffeb3b; }'
                )
        except Exception:
            LOGGER.exception("Could not apply the missing-file highlight")

        if grid_layout is None:
            main.model_cards.append(card)
        else:
            card_index = grid_layout.count()
            grid_layout.addWidget(
                card,
                card_index // GRID_COLUMNS,
                card_index % GRID_COLUMNS,
            )

    @_log_errors()
    def finish_progressive_rendering(self):
        """Complete the progressive rendering process."""
        main = self.main_window
        main.relayout_model_cards()
        self._show_summary_status(len(main.model_cards))

        if hasattr(main, 'filtered_models_queue'):
            del main.filtered_models_queue
        main.rendered_count = 0
        main.lazy_downloaded_rendering = False
