import sys
from pathlib import Path

sys.path.insert(
    0, str(Path(__file__).resolve().parent / "civitai-manager")
)

from window_parts.downloaded_manager import DownloadedManager


class FakeSignal:
    def __init__(self):
        self.disconnect_count = 0
        self.callbacks = []

    def disconnect(self):
        self.disconnect_count += 1

    def connect(self, callback):
        self.callbacks.append(callback)


class FakeCheckableFilter:
    def __init__(self, items, selected=(), all_selected=True):
        self.items = list(items)
        self.selected = list(selected)
        self.all_selected = all_selected
        self.title = None
        self.visible = True

    def get_items(self):
        return list(self.items)

    def selected_values(self):
        return list(self.selected)

    def selected_labels(self):
        return list(self.selected)

    def is_all_selected(self):
        return self.all_selected

    def set_items(self, title, items, selected_values=None):
        self.title = title
        self.items = list(items)
        self.all_selected = selected_values is None
        self.selected = list(selected_values or [])

    def setVisible(self, visible):
        self.visible = visible


class FakeCombo:
    def __init__(self, items):
        self.items = list(items)
        self.currentIndexChanged = FakeSignal()
        self.visible = True

    def count(self):
        return len(self.items)

    def itemText(self, index):
        return self.items[index][0]

    def itemData(self, index):
        return self.items[index][1]

    def clear(self):
        self.items.clear()

    def addItem(self, text, data):
        self.items.append((text, data))

    def setVisible(self, visible):
        self.visible = visible


class FakeDatabase:
    def get_downloaded_model_types(self):
        return ['LORA']

    def get_downloaded_base_models(self):
        return ['SDXL']


def test_search_and_downloaded_filter_profiles_restore_widgets_and_signals():
    main = type('Main', (), {})()
    main.model_type_combo = FakeCheckableFilter(
        [('Checkpoint', 'Checkpoint')], ['Checkpoint'], all_selected=False
    )
    main.base_model_combo = FakeCheckableFilter(
        [('SD 1.5', 'SD 1.5')], ['SD 1.5'], all_selected=False
    )
    main.tag_filter = FakeCheckableFilter([], all_selected=True)
    main.sort_combo = FakeCombo([('Relevance', None), ('Newest', 'Newest')])
    main.period_combo = FakeCombo([('Week', 'week')])
    main.nsfw_checkbox = FakeCheckableFilter([])
    main.db_manager = FakeDatabase()
    main._left_agg_downloaded = {'m_1': {'main_tag': 'style'}}
    main.handle_filter_change = lambda: None

    manager = DownloadedManager(main)
    manager.setup_downloaded_filters()

    assert [item[0] for item in main.model_type_combo.items] == ['LORA']
    assert [item[0] for item in main.sort_combo.items] == [
        'Newest', 'Oldest', 'Title Name'
    ]
    assert not main.nsfw_checkbox.visible
    assert not main.period_combo.visible
    assert main.tag_filter.visible
    assert len(main.sort_combo.currentIndexChanged.callbacks) == 1
    assert not main.period_combo.currentIndexChanged.callbacks

    manager.restore_search_filters()

    assert main.model_type_combo.items == [('Checkpoint', 'Checkpoint')]
    assert main.model_type_combo.selected == ['Checkpoint']
    assert main.base_model_combo.items == [('SD 1.5', 'SD 1.5')]
    assert main.base_model_combo.selected == ['SD 1.5']
    assert main.sort_combo.items == [('Relevance', None), ('Newest', 'Newest')]
    assert main.period_combo.items == [('Week', 'week')]
    assert main.nsfw_checkbox.visible
    assert main.period_combo.visible
    assert not main.tag_filter.visible
    assert len(main.sort_combo.currentIndexChanged.callbacks) == 2
    assert len(main.period_combo.currentIndexChanged.callbacks) == 1
    assert hasattr(main, '_original_filter_snapshot')
    assert not hasattr(main, '_original_model_type_items')
