# downloaded_manager.py - Downloaded models functionality
import logging
from functools import wraps

from PyQt5.QtGui import QPixmap
from PyQt5.QtCore import Qt
from ui_components import ModelCard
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
            self.load_downloaded_models_left(apply_filters=False)
            main.status_bar.showMessage("Showing downloaded models")
            
            # Update filter options for downloaded explorer (after models are loaded)
            LOGGER.debug("Setting up downloaded filters")
            self.setup_downloaded_filters()
            self.filter_downloaded_models()
            
            # Try to restore previous model selection if switching from search
            LOGGER.debug("Restoring previous model selection when available")
            try:
                saved_selection = getattr(main, '_saved_selection', {})
                if (saved_selection.get('view') == 'search' and 
                    saved_selection.get('model_id')):
                    # Try to find and select the same model in downloaded results
                    LOGGER.debug(
                        "Restoring selection for model ID %s",
                        saved_selection.get('model_id'),
                    )
                    self.restore_downloaded_selection(saved_selection.get('model_id'), saved_selection.get('version_id'))
                else:
                    LOGGER.debug("No previous selection to restore")
            except Exception:
                LOGGER.exception("Could not restore the previous model selection")

        except Exception as e:
            LOGGER.exception("Error showing downloaded explorer")
            main.status_bar.showMessage(f"Error showing downloaded models: {e}")
    
    def setup_downloaded_filters(self):
        """Configure filter options for downloaded explorer mode."""
        LOGGER.debug("Setting up downloaded explorer filters")
        main = self.main_window
        
        try:
            # Store original filter states if not already stored
            if not hasattr(main, '_original_filters_saved'):
                LOGGER.debug("Saving original filter states")
                main._original_model_type_items = main.model_type_combo.get_items()
                main._original_model_type_selection = main.model_type_combo.selected_values()
                main._original_model_type_all = main.model_type_combo.is_all_selected()
                main._original_sort_items = []
                main._original_period_items = []
                main._original_base_model_items = main.base_model_combo.get_items()
                main._original_base_model_selection = main.base_model_combo.selected_values()
                main._original_base_model_all = main.base_model_combo.is_all_selected()
                
                # Save original sort combo items
                for i in range(main.sort_combo.count()):
                    text = main.sort_combo.itemText(i)
                    data = main.sort_combo.itemData(i)
                    main._original_sort_items.append((text, data))
                
                # Save original period combo items
                for i in range(main.period_combo.count()):
                    text = main.period_combo.itemText(i)
                    data = main.period_combo.itemData(i)
                    main._original_period_items.append((text, data))

                main._original_filters_saved = True
            
            # Temporarily disconnect signals to prevent triggering searches during setup
            LOGGER.debug("Disconnecting filter signals for setup")
            try:
                main.sort_combo.currentIndexChanged.disconnect()
                main.period_combo.currentIndexChanged.disconnect()
            except (TypeError, RuntimeError):
                LOGGER.debug("Filter signals were not connected")

            # Update model type combo from downloaded model types
            LOGGER.debug("Updating model type combo with downloaded model types")
            model_types = []
            try:
                if hasattr(main, 'db_manager'):
                    model_types = main.db_manager.get_downloaded_model_types() or []
            except Exception:
                LOGGER.exception("Could not load downloaded model types")
                model_types = []
            selected_types = main.model_type_combo.selected_values()
            all_types_selected = main.model_type_combo.is_all_selected()
            main.model_type_combo.set_items(
                "All Models",
                [(mt, mt) for mt in model_types],
                None if all_types_selected else selected_types,
            )
            
            # Hide NSFW checkbox for downloaded explorer
            LOGGER.debug("Hiding NSFW checkbox for downloaded explorer")
            if hasattr(main, 'nsfw_checkbox'):
                main.nsfw_checkbox.setVisible(False)
            
            # Update sort combo for downloaded explorer
            LOGGER.debug("Updating sort combo for downloaded explorer")
            main.sort_combo.clear()
            main.sort_combo.addItem("Newest", "newest")
            main.sort_combo.addItem("Oldest", "oldest")
            main.sort_combo.addItem("Title Name", "title")

            # Update base model combo from downloaded versions
            LOGGER.debug("Updating base model combo with downloaded base models")
            base_models = []
            try:
                if hasattr(main, 'db_manager'):
                    base_models = main.db_manager.get_downloaded_base_models() or []
            except Exception:
                LOGGER.exception("Could not load downloaded base models")
                base_models = []
            selected_bases = main.base_model_combo.selected_values()
            all_bases_selected = main.base_model_combo.is_all_selected()
            main.base_model_combo.set_items(
                "All Base Models",
                [(bm, bm) for bm in base_models],
                None if all_bases_selected else selected_bases,
            )
            
            # Collect available tags from downloaded models
            LOGGER.debug("Collecting available tags from downloaded models")
            available_tags = self.get_available_tags(
                main._left_agg_downloaded.values()
            )
            LOGGER.debug("Found %d available tags", len(available_tags))
            selected_tags = main.tag_filter.selected_values()
            all_tags_selected = main.tag_filter.is_all_selected()
            main.tag_filter.set_items(
                "All Tags",
                [(tag, tag.lower()) for tag in available_tags],
                None if all_tags_selected else selected_tags,
            )
            main.period_combo.setVisible(False)
            main.tag_filter.setVisible(True)
            
            # Reconnect signals after setup
            LOGGER.debug("Reconnecting filter signals after setup")
            try:
                main.sort_combo.currentIndexChanged.connect(main.handle_filter_change)
            except (TypeError, RuntimeError):
                LOGGER.debug("Could not reconnect the sort filter signal", exc_info=True)
                
        except Exception:
            LOGGER.exception("Error setting up downloaded filters")
    
    def get_available_tags(self, models=None):
        """Get available main tags from downloaded model data."""
        main = self.main_window
        
        try:
            if models is None:
                models = main.db_manager.get_downloaded_models() or []
            
            # Collect unique main tags from downloaded models
            main_tags = set()
            for item in models:
                main_tag = item.get('main_tag')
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
    
    def restore_search_filters(self):
        """Restore original filter options when returning to search explorer."""
        LOGGER.debug("Restoring search explorer filters")
        main = self.main_window
        
        try:
            if hasattr(main, '_original_filters_saved'):
                LOGGER.debug("Restoring original filters from saved state")
                
                # Temporarily disconnect signals to prevent triggering searches during restore
                LOGGER.debug("Disconnecting filter signals for restore")
                try:
                    main.sort_combo.currentIndexChanged.disconnect()
                    main.period_combo.currentIndexChanged.disconnect()
                except (TypeError, RuntimeError):
                    LOGGER.debug("Filter signals were not connected")

                # Restore model type combo
                LOGGER.debug("Restoring model type combo")
                main.model_type_combo.set_items(
                    "All Models",
                    main._original_model_type_items,
                    None if main._original_model_type_all
                    else main._original_model_type_selection,
                )
                main.base_model_combo.set_items(
                    "All Base Models",
                    main._original_base_model_items,
                    None if main._original_base_model_all
                    else main._original_base_model_selection,
                )
                
                # Show NSFW checkbox for search explorer
                LOGGER.debug("Showing NSFW checkbox for search explorer")
                if hasattr(main, 'nsfw_checkbox'):
                    main.nsfw_checkbox.setVisible(True)
                
                # Restore sort combo
                LOGGER.debug("Restoring sort combo")
                main.sort_combo.clear()
                for text, data in main._original_sort_items:
                    main.sort_combo.addItem(text, data)
                
                # Restore period combo
                LOGGER.debug("Restoring period combo")
                main.period_combo.clear()
                for text, data in main._original_period_items:
                    main.period_combo.addItem(text, data)

                main.period_combo.setVisible(True)
                main.tag_filter.setVisible(False)
                
                # Reconnect signals after restore
                LOGGER.debug("Reconnecting filter signals")
                try:
                    main.sort_combo.currentIndexChanged.connect(main.handle_filter_change)
                    main.period_combo.currentIndexChanged.connect(main.handle_filter_change)
                except (TypeError, RuntimeError):
                    LOGGER.debug("Could not reconnect filter signals", exc_info=True)
                    
        except Exception:
            LOGGER.exception("Error restoring search filters")
    
    def load_downloaded_models_left(self, apply_filters=True):
        """Load downloaded models into the left-hand model grid."""
        main = self.main_window

        if not getattr(main, '_downloaded_lazy_scroll_connected', False):
            main.scroll_area.verticalScrollBar().valueChanged.connect(
                self.load_more_downloaded_models_if_needed
            )
            main._downloaded_lazy_scroll_connected = True
        
        # Clear existing grid
        try:
            self._clear_grid(main.model_grid_layout)
            main.model_cards = []
            
            models = main.db_manager.get_downloaded_models() or []
        except Exception:
            LOGGER.exception("Error fetching downloaded models")
            models = []
        
        # Aggregate by model to avoid duplicate cards
        if not hasattr(main, '_left_agg_downloaded'):
            main._left_agg_downloaded = {}
        
        main._left_agg_downloaded.clear()
        
        for item in models:
            model_data = item.get('metadata') or {}
            try:
                if item.get('model_id') and (not model_data.get('id')):
                    model_data['id'] = item.get('model_id')
                if item.get('model_name') and (not model_data.get('name')):
                    model_data['name'] = item.get('model_name')
            except Exception:
                LOGGER.debug("Could not fill missing model metadata", exc_info=True)
            
            model_id = item.get('model_id') or model_data.get('id')
            key = f"m_{model_id}" if model_id is not None else f"db_{item.get('id')}"
            
            if key not in main._left_agg_downloaded:
                md = dict(model_data)
                # Attach versions list for offline entries
                try:
                    if model_id and 'modelVersions' not in md and hasattr(main, 'db_manager'):
                        md['modelVersions'] = main.db_manager.get_model_versions(model_id)
                except Exception:
                    LOGGER.exception("Could not load versions for model %s", model_id)
                
                md['_db_id'] = item.get('id')
                md['_downloaded_at'] = item.get('download_date')
                md['_downloaded_versions'] = [item.get('version_id')] if item.get('version_id') else []
                md['_images'] = item.get('images') or []
                md['main_tag'] = item.get('main_tag')  # Include main_tag from database
                main._left_agg_downloaded[key] = md
            else:
                downloaded_at = item.get('download_date')
                existing_downloaded_at = main._left_agg_downloaded[key].get('_downloaded_at')
                if downloaded_at and (
                    not existing_downloaded_at or downloaded_at > existing_downloaded_at
                ):
                    main._left_agg_downloaded[key]['_downloaded_at'] = downloaded_at
                if item.get('version_id'):
                    main._left_agg_downloaded[key]['_downloaded_versions'].append(item.get('version_id'))
                for im in (item.get('images') or []):
                    if im not in main._left_agg_downloaded[key]['_images']:
                        main._left_agg_downloaded[key]['_images'].append(im)
                # Update main_tag if not already set or if this item has a main_tag
                if item.get('main_tag') and not main._left_agg_downloaded[key].get('main_tag'):
                    main._left_agg_downloaded[key]['main_tag'] = item.get('main_tag')
        
        if apply_filters:
            self.filter_downloaded_models()
    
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
                    card.clicked.emit()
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
        
        # Aggregate by model_id
        agg = {}
        for item in models:
            model_data = item.get('metadata') or {}
            try:
                if item.get('model_id') and (not model_data.get('id')):
                    model_data['id'] = item.get('model_id')
                if item.get('model_name') and (not model_data.get('name')):
                    model_data['name'] = item.get('model_name')
            except Exception:
                LOGGER.debug("Could not fill missing model metadata", exc_info=True)
            
            model_id = item.get('model_id') or model_data.get('id')
            key = f"m_{model_id}" if model_id is not None else f"db_{item.get('id')}"
            
            if key not in agg:
                md = dict(model_data)
                try:
                    if model_id and 'modelVersions' not in md and hasattr(main, 'db_manager'):
                        md['modelVersions'] = main.db_manager.get_model_versions(model_id)
                except Exception:
                    LOGGER.exception("Could not load versions for model %s", model_id)
                
                md['_db_id'] = item.get('id')
                md['_downloaded_versions'] = [item.get('version_id')] if item.get('version_id') else []
                md['_images'] = item.get('images') or []
                agg[key] = md
            else:
                if item.get('version_id'):
                    agg[key]['_downloaded_versions'].append(item.get('version_id'))
                for im in (item.get('images') or []):
                    if im not in agg[key]['_images']:
                        agg[key]['_images'].append(im)
        
        selected_types = (
            None if main.model_type_combo.is_all_selected()
            else main.model_type_combo.selected_values()
        )
        selected_bases = (
            None if main.base_model_combo.is_all_selected()
            else main.base_model_combo.selected_values()
        )
        filtered_models = [
            md for md in agg.values()
            if self._matches_selected_model_type(md, selected_types)
            and self._matches_selected_base_model(md, selected_bases)
        ]

        # Render aggregated cards
        for i, md in enumerate(filtered_models):
            card = ModelCard(md)
            card.clicked.connect(main.show_downloaded_model_details)
            
            imgs = md.get('_images') or []
            if imgs:
                try:
                    pix = QPixmap(imgs[0])
                    if not pix.isNull():
                        card.set_image(pix)
                except Exception:
                    LOGGER.exception("Could not load downloaded model thumbnail")
            
            row = i // GRID_COLUMNS
            col = i % GRID_COLUMNS
            main.downloaded_grid_layout.addWidget(card, row, col)
    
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

        try:
            if hasattr(main, 'show_in_folder_btn'):
                main.show_in_folder_btn.setVisible(True)
                main.show_in_folder_btn.setEnabled(False)
        except Exception:
            LOGGER.debug("Could not disable the show-in-folder button", exc_info=True)

    def filter_downloaded_models(self):
        """Filter downloaded models by search text and filters, with progressive rendering."""
        main = self.main_window
        if not hasattr(main, '_left_agg_downloaded'):
            return

        try:
            main.progressive_render_timer.stop()
        except Exception:
            LOGGER.debug("Could not stop progressive rendering before filtering", exc_info=True)

        main.lazy_downloaded_rendering = False
        main.filtered_models_queue = []
        main.rendered_count = 0

        query = main.search_input.text().strip().lower()
        selected_model_types = (
            None if main.model_type_combo.is_all_selected()
            else main.model_type_combo.selected_values()
        )
        selected_base_models = (
            None if main.base_model_combo.is_all_selected()
            else main.base_model_combo.selected_values()
        )
        selected_sort = main.sort_combo.currentData()
        selected_tags = (
            None if main.tag_filter.is_all_selected()
            else main.tag_filter.selected_values()
        )

        try:
            self._clear_grid(main.model_grid_layout)
            main.model_cards = []
            main.scroll_area.verticalScrollBar().setValue(0)
        except Exception:
            LOGGER.exception("Could not clear the downloaded model grid")

        filtered_models = []
        for k, md in main._left_agg_downloaded.items():
            model_name = (md.get('name') or '').lower()
            if query and query not in model_name:
                continue

            if not self._matches_selected_model_type(md, selected_model_types):
                continue

            if not self._matches_selected_base_model(md, selected_base_models):
                continue

            if selected_tags is not None and not any(
                self.filter_utils.has_tag(md, tag) for tag in selected_tags
            ):
                continue

            filtered_models.append((k, md))

        filtered_models = self.filter_utils.sort_downloaded_models(filtered_models, selected_sort)

        main.filtered_models_queue = filtered_models
        main.render_batch_size = RENDER_BATCH_SIZE
        main.rendered_count = 0

        total_count = len(main._left_agg_downloaded)
        filtered_count = len(filtered_models)
        main.lazy_downloaded_rendering = total_count > LAZY_RENDER_THRESHOLD
        main.lazy_render_target = min(LAZY_RENDER_BATCH_SIZE, filtered_count)

        filter_parts = []
        if query:
            filter_parts.append(f"name: '{query}'")
        if selected_model_types is not None:
            filter_parts.append(
                f"type: {', '.join(main.model_type_combo.selected_labels()) or 'none'}"
            )
        if selected_base_models is not None:
            filter_parts.append(
                f"base: {', '.join(main.base_model_combo.selected_labels()) or 'none'}"
            )
        if selected_tags is not None:
            filter_parts.append(
                f"tag: {', '.join(main.tag_filter.selected_labels()) or 'none'}"
            )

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

    @_log_errors()
    def load_more_downloaded_models_if_needed(self, value=None):
        """Resume lazy card rendering when the downloaded grid is near its bottom."""
        main = self.main_window
        if (
            getattr(main, 'current_left_view', 'search') != 'downloaded'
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
        if selected_types is None:
            return True
        if not selected_types:
            return False
        model_type = self.filter_utils.get_model_type(model_data)
        return any(
            self.filter_utils.matches_model_type(model_type, filter_type)
            for filter_type in selected_types
        )

    def _matches_selected_base_model(self, model_data, selected_bases):
        if selected_bases is None:
            return True
        if not selected_bases:
            return False
        return any(
            self._matches_downloaded_base_model(model_data, filter_base)
            for filter_base in selected_bases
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

            for index in range(first_new_card, len(main.model_cards)):
                card = main.model_cards[index]
                main.model_grid_layout.addWidget(
                    card, index // GRID_COLUMNS, index % GRID_COLUMNS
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
    def create_and_add_card(self, model_data, missing_map):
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

        main.model_cards.append(card)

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
