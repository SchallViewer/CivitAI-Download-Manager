from unittest.mock import Mock, patch

import pytest

from api import CivitaiAPI
from window_parts.main_window_mixins.search_mixin import SearchMixin


@pytest.mark.parametrize("key", [None, "rejected-key"])
def test_unauthorized_model_id_shows_authentication_error(key):
    window = Mock(api=CivitaiAPI(key))
    window.model_id_input.text.return_value = "123"
    with patch("api.requests.get", return_value=Mock(status_code=401)):
        SearchMixin.load_model_by_id(window)
    message = window.model_name.setText.call_args.args[0]
    assert "401" in message
    assert "Settings" in message
    assert "rejected-key" not in message
