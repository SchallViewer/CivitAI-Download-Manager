# toolbar_builder.py
import os
from PyQt5.QtWidgets import QToolBar, QAction, QActionGroup
from PyQt5.QtGui import QIcon
from PyQt5.QtCore import QSize
from constants import PRIMARY_COLOR, BACKGROUND_COLOR
from theme import TOKENS


class ToolbarBuilder:
    def __init__(self, host):
        self.host = host

    def build(self):
        host = self.host
        toolbar = QToolBar("Main Toolbar")
        toolbar.setIconSize(QSize(24, 24))
        toolbar.setStyleSheet(
            f"""
            QToolBar {{
                background-color: {BACKGROUND_COLOR.name()};
                border-bottom: 1px solid {TOKENS.border};
                padding: 5px;
            }}
            QToolButton {{
                background: transparent;
                border: none;
                border-bottom: 3px solid transparent;
                border-radius: 4px;
                padding: 6px;
            }}
            QToolButton:hover {{
                background: {TOKENS.surface_2};
            }}
            QToolButton:checked {{
                background: {TOKENS.surface_2};
                border-bottom: 3px solid {TOKENS.primary_text};
            }}
            """
        )
        host.addToolBar(toolbar)

        script_dir = os.path.dirname(os.path.abspath(__file__))
        icons_dir = os.path.join(os.path.dirname(script_dir), "icons")
        host.search_action = QAction(QIcon(os.path.join(icons_dir, "search.png")), "Search", host)
        host.downloads_action = QAction(QIcon(os.path.join(icons_dir, "downloads.png")), "Downloads", host)
        host.history_action = QAction(QIcon(os.path.join(icons_dir, "history.png")), "History", host)
        host.settings_action = QAction(QIcon(os.path.join(icons_dir, "setting.png")), "Settings", host)
        host.debugging_action = QAction(QIcon(os.path.join(icons_dir, "debug.png")), "", host)
        host.debugging_action.setToolTip("Debugging")
        host.downloaded_explorer_action = QAction(
            QIcon(os.path.join(icons_dir, "donwloads_explorer.png")),
            "Downloaded Explorer",
            host,
        )
        host.downloaded_explorer_action.setToolTip("Switch to Downloaded Model Explorer")

        view_actions = QActionGroup(host)
        view_actions.setExclusive(True)
        for action in (
            host.search_action,
            host.downloads_action,
            host.downloaded_explorer_action,
            host.history_action,
        ):
            action.setCheckable(True)
            view_actions.addAction(action)
        host.search_action.setChecked(True)

        toolbar.addAction(host.search_action)
        toolbar.addAction(host.downloads_action)
        toolbar.addAction(host.downloaded_explorer_action)
        toolbar.addAction(host.history_action)
        toolbar.addSeparator()
        toolbar.addAction(host.settings_action)
        toolbar.addAction(host.debugging_action)

        return toolbar
