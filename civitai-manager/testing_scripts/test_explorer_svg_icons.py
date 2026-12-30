from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QLabel, QToolBar

from new_style.explorer_style import asset_icon, light_icon
from testing_scripts.test_explorer_design import explorer_window


def test_new_style_uses_supplied_svg_icons(explorer_window):
    window = explorer_window
    for control, filename in (
        (window.grid_button, "grid.svg"),
        (window.list_button, "list.svg"),
        (window.downloads_action, "queue.svg"),
        (window.downloaded_explorer_action, "files.svg"),
        (window.copy_words_btn, "copy.svg"),
        (window.open_browser_btn, "external_link.svg"),
    ):
        expected = light_icon(filename).pixmap(24, 24).toImage()
        assert not expected.isNull(), filename
        assert control.icon().pixmap(24, 24).toImage() == expected, filename

    toolbar = window.findChild(QToolBar, "explorerNavigation")
    assert window.toolBarArea(toolbar) == Qt.TopToolBarArea
    assert window.search_action in toolbar.actions()
    assert window.downloaded_explorer_action in toolbar.actions()
    assert window.downloads_action not in toolbar.actions()
    assert window.history_action not in toolbar.actions()
    logo = next(label for label in toolbar.findChildren(QLabel) if label.accessibleName())
    assert logo.pixmap().toImage() == asset_icon("logo_m.svg").pixmap(44, 44).toImage()

    check = light_icon("check.svg", "#101010").pixmap(16, 16)
    assert not check.isNull()
    assert window.model_cards[0].check.pixmap().toImage() == check.toImage()
