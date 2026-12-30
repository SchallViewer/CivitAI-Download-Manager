from unittest.mock import patch

from testing_scripts.test_explorer_design import explorer_window
from window_parts.downloaded_manager import LAZY_RENDER_BATCH_SIZE, RENDER_BATCH_SIZE
from new_style.components import ModelCard


def test_moving_a_full_window_yields_between_card_batches(explorer_window):
    w = explorer_window
    w.enter_downloaded_mode()
    manager = w.downloaded_manager
    manager.reset_card_window()
    manager._missing_map = {}
    size = LAZY_RENDER_BATCH_SIZE
    manager._window_models = [(i, dict(id=i, baseModel="Anima")) for i in range(910)]
    w.rendered_count = 2 * size
    w.render_batch_size = RENDER_BATCH_SIZE
    w.filtered_models_queue = manager._window_models[w.rendered_count:]
    w.model_cards.extend(ModelCard(data) for _, data in manager._window_models[len(w.model_cards):w.rendered_count])
    w.relayout_model_cards()
    with patch.object(w, 'model_card_class', wraps=ModelCard) as factory:
        manager._shift_card_window(size)
        assert factory.call_count <= RENDER_BATCH_SIZE
        for _ in range(2 * size):
            if not w.progressive_render_timer.isActive():
                break
            before = factory.call_count
            manager.render_next_batch()
            assert factory.call_count - before <= RENDER_BATCH_SIZE
    assert not w.progressive_render_timer.isActive()
    assert manager._window_start == size
    assert len(w.model_cards) == 2 * size
    assert w.model_cards[-1].model_data['id'] == 3 * size - 1


def test_reset_stops_pending_work_before_the_next_filter(explorer_window):
    w = explorer_window
    w.enter_downloaded_mode()
    manager = w.downloaded_manager
    manager.reset_card_window()
    manager._missing_map = {}
    manager._window_models = [(i, dict(id=i)) for i in range(100)]
    w.render_batch_size = RENDER_BATCH_SIZE
    manager._shift_card_window(LAZY_RENDER_BATCH_SIZE)
    assert w.progressive_render_timer.isActive()
    manager.reset_card_window()
    assert not w.progressive_render_timer.isActive()
    assert not manager._prepared_cards
    assert manager._pending_window_start is None
