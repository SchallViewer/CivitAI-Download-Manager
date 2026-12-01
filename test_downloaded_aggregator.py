import sys
from pathlib import Path
from unittest.mock import patch

sys.path.insert(
    0, str(Path(__file__).resolve().parent / "civitai-manager")
)

from window_parts.downloaded_manager import DownloadedManager
from window_parts.downloaded_aggregator import aggregate_downloaded
from window_parts.downloaded_filters import ActiveFilters
from window_parts.model_filter_utils import SORT_STRATEGIES


class FakeSignal:
    def connect(self, callback):
        pass


class FakeCard:
    def __init__(self, model_data):
        self.model_data = model_data
        self.clicked = FakeSignal()


class FakeGrid:
    def __init__(self):
        self.widgets = []

    def count(self):
        return len(self.widgets)

    def addWidget(self, widget, row, column):
        self.widgets.append((widget, row, column))


class FakeSelection:
    def is_all_selected(self):
        return True


def test_aggregate_merges_versions_images_tags_and_latest_download_date():
    version_calls = []
    items = [
        {
            'id': 10,
            'model_id': 7,
            'model_name': 'Model',
            'version_id': 70,
            'download_date': '2025-01-01',
            'metadata': {'id': 7},
            'images': ['first.png'],
            'main_tag': None,
        },
        {
            'id': 11,
            'model_id': 7,
            'version_id': 71,
            'download_date': '2025-03-01',
            'metadata': {'name': 'Model'},
            'images': ['first.png', 'second.png'],
            'main_tag': 'style',
        },
    ]

    aggregated = aggregate_downloaded(
        items,
        lambda model_id: version_calls.append(model_id) or [{'id': 70}],
    )

    assert list(aggregated) == ['m_7']
    model = aggregated['m_7']
    assert model['_downloaded_versions'] == [70, 71]
    assert model['_images'] == ['first.png', 'second.png']
    assert model['_downloaded_at'] == '2025-03-01'
    assert model['main_tag'] == 'style'
    assert model['modelVersions'] == [{'id': 70}]
    assert version_calls == [7]


def test_aggregate_uses_database_row_key_when_model_id_is_missing():
    aggregated = aggregate_downloaded(
        [
            {
                'id': 42,
                'metadata': {'name': 'Offline model'},
                'images': [],
            }
        ],
        None,
    )

    assert list(aggregated) == ['db_42']
    assert aggregated['db_42']['name'] == 'Offline model'


def test_right_panel_load_uses_aggregated_cards_in_its_grid():
    main = type('Main', (), {})()
    main.downloaded_grid_layout = FakeGrid()
    main.db_manager = type(
        'Database',
        (),
        {
            'get_downloaded_models': lambda self: [
                {
                    'id': 42,
                    'model_id': 7,
                    'metadata': {'id': 7, 'name': 'Model'},
                    'images': [],
                }
            ],
            'get_model_versions': lambda self, model_id: [],
        },
    )()
    main.model_type_combo = FakeSelection()
    main.base_model_combo = FakeSelection()
    main.show_downloaded_model_details = lambda model: None
    manager = DownloadedManager(main)

    with patch('window_parts.downloaded_manager.ModelCard', FakeCard):
        manager.load_downloaded_models()

    assert len(main.downloaded_grid_layout.widgets) == 1
    card, row, column = main.downloaded_grid_layout.widgets[0]
    assert card.model_data['_downloaded_at'] is None
    assert (row, column) == (0, 0)


def test_active_filters_preserve_three_state_selection_and_descriptions():
    assert DownloadedManager._matches_selection(
        None, lambda item, value: value in item, {'selected'}
    )
    assert not DownloadedManager._matches_selection(
        (), lambda item, value: value in item, {'selected'}
    )
    assert DownloadedManager._matches_selection(
        ('other', 'selected'),
        lambda item, value: value in item,
        {'selected'},
    )

    filters = ActiveFilters(
        query='cat',
        types=(),
        bases=('SDXL',),
        tags=None,
        sort='oldest',
        predicates=(lambda model: model['name'] == 'cat',),
        type_labels=(),
        base_labels=('SDXL 1.0',),
        tag_labels=(),
    )

    assert filters.matches({'name': 'cat'})
    assert not filters.matches({'name': 'dog'})
    assert filters.describe() == [
        "name: 'cat'",
        'type: none',
        'base: SDXL 1.0',
    ]


def test_sort_registry_keeps_downloaded_menu_labels_and_order():
    assert [
        (name, strategy.label) for name, strategy in SORT_STRATEGIES.items()
    ] == [
        ('newest', 'Newest'),
        ('oldest', 'Oldest'),
        ('title', 'Title Name'),
    ]
