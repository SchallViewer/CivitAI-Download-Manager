from unittest.mock import Mock, patch

import pytest
import requests

from api import CivitaiAPI
from download_manager import DownloadTask
from window_parts.main_window_mixins.image_mixin import ImageMixin


@pytest.mark.parametrize("url", ["https://civitai.com.example.org/file", "http://civitai.com/file"])
def test_untrusted_download_never_receives_key(tmp_path, url):
    response = Mock(status_code=401)
    response.raise_for_status.side_effect = requests.HTTPError()
    with patch("requests.get", return_value=response) as get:
        DownloadTask("file", url, str(tmp_path / "file"), "secret").run()
    get.assert_called_once()
    assert "Authorization" not in get.call_args.kwargs.get("headers", {})


def test_card_preview_never_receives_key():
    host = ImageMixin()
    host.api = CivitaiAPI("secret")
    host.image_loader_threads = []
    with patch("ui_helpers.ImageLoaderThread.start", lambda thread: thread.run()), \
            patch("requests.get", return_value=Mock(status_code=401)) as get:
        host.load_model_image(Mock(), "https://example.org/preview.png")
    get.assert_called_once()
    assert "Authorization" not in get.call_args.kwargs["headers"]
