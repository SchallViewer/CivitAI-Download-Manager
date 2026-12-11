import logging
from dataclasses import dataclass
from typing import Any, Tuple

from window_parts.model_filter_utils import SORT_STRATEGIES


LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True)
class FilterSnapshot:
    model_type_items: Tuple[Any, ...]
    sort_items: Tuple[Tuple[str, Any], ...]
    period_items: Tuple[Tuple[str, Any], ...]
    base_model_items: Tuple[Any, ...]

    @classmethod
    def capture(cls, main):
        return cls(
            model_type_items=tuple(main.model_type_combo.get_items()),
            sort_items=tuple(
                (main.sort_combo.itemText(index), main.sort_combo.itemData(index))
                for index in range(main.sort_combo.count())
            ),
            period_items=tuple(
                (main.period_combo.itemText(index), main.period_combo.itemData(index))
                for index in range(main.period_combo.count())
            ),
            base_model_items=tuple(main.base_model_combo.get_items()),
        )


class FilterProfile:
    def apply(self, main):
        raise NotImplementedError


def _disconnect_filter_signals(main):
    try:
        main.sort_combo.currentIndexChanged.disconnect()
        main.period_combo.currentIndexChanged.disconnect()
    except (TypeError, RuntimeError):
        LOGGER.debug("Filter signals were not connected")


def _connect_search_filter_signals(main):
    try:
        main.sort_combo.currentIndexChanged.connect(main.handle_filter_change)
        main.period_combo.currentIndexChanged.connect(main.handle_filter_change)
    except (TypeError, RuntimeError):
        LOGGER.debug("Could not reconnect filter signals", exc_info=True)


class DownloadedFilterProfile(FilterProfile):
    def __init__(self, get_available_tags):
        self.get_available_tags = get_available_tags

    def apply(self, main):
        if not hasattr(main, '_original_filter_snapshot'):
            main._original_filter_snapshot = FilterSnapshot.capture(main)

        _disconnect_filter_signals(main)

        try:
            model_types = (
                main.db_manager.get_downloaded_model_types() or []
                if hasattr(main, 'db_manager') else []
            )
        except Exception:
            LOGGER.exception("Could not load downloaded model types")
            model_types = []

        main.model_type_combo.set_items(
            "All Models",
            [(model_type, model_type) for model_type in model_types],
            None,
        )

        if hasattr(main, 'nsfw_checkbox'):
            main.nsfw_checkbox.setVisible(False)

        main.sort_combo.clear()
        for sort_name, strategy in SORT_STRATEGIES.items():
            main.sort_combo.addItem(strategy.label, sort_name)

        try:
            base_models = (
                main.db_manager.get_downloaded_base_models() or []
                if hasattr(main, 'db_manager') else []
            )
        except Exception:
            LOGGER.exception("Could not load downloaded base models")
            base_models = []

        main.base_model_combo.set_items(
            "All Base Models",
            [(base_model, base_model) for base_model in base_models],
            None,
        )

        available_tags = self.get_available_tags(
            main._left_agg_downloaded.values()
        )
        main.tag_filter.set_items(
            "All Tags",
            [(tag, tag.lower()) for tag in available_tags],
            None,
        )
        main.period_combo.setVisible(False)
        main.tag_filter.setVisible(True)

        try:
            main.sort_combo.currentIndexChanged.connect(main.handle_filter_change)
        except (TypeError, RuntimeError):
            LOGGER.debug("Could not reconnect the sort filter signal", exc_info=True)


class SearchFilterProfile(FilterProfile):
    def __init__(self, snapshot):
        self.snapshot = snapshot

    def apply(self, main):
        _disconnect_filter_signals(main)

        snapshot = self.snapshot
        main.model_type_combo.set_items(
            "All Models",
            snapshot.model_type_items,
            None,
        )
        main.base_model_combo.set_items(
            "All Base Models",
            snapshot.base_model_items,
            None,
        )

        if hasattr(main, 'nsfw_checkbox'):
            signals_blocked = main.nsfw_checkbox.blockSignals(True)
            main.nsfw_checkbox.setChecked(False)
            main.nsfw_checkbox.blockSignals(signals_blocked)
            main.nsfw_checkbox.setVisible(True)

        main.sort_combo.clear()
        for text, data in snapshot.sort_items:
            main.sort_combo.addItem(text, data)

        main.period_combo.clear()
        for text, data in snapshot.period_items:
            main.period_combo.addItem(text, data)

        main.period_combo.setVisible(True)
        main.tag_filter.setVisible(False)
        _connect_search_filter_signals(main)
