from PyQt5.QtWidgets import QToolBar, QAction, QActionGroup, QWidget, QLabel, QSizePolicy
from PyQt5.QtCore import QSize, Qt
from constants import PRIMARY_COLOR
from .explorer_style import asset_icon, light_icon


class ToolbarBuilder:
    def __init__(self, host):
        self.host = host

    def build(self):
        host = self.host
        toolbar = QToolBar("Main Toolbar", host)
        toolbar.setMovable(False)
        toolbar.setFloatable(False)
        toolbar.setFixedWidth(92)
        toolbar.setIconSize(QSize(24, 24))
        toolbar.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
        explorer_bar = QToolBar("Explorer Navigation", host)
        explorer_bar.setObjectName("explorerNavigation")
        explorer_bar.setMovable(False)
        explorer_bar.setFloatable(False)
        explorer_bar.setIconSize(QSize(22, 22))
        explorer_bar.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        navigation_style = """
            QToolBar#explorerNavigation { border-right: none; border-bottom: 1px solid #38383b; }
            QToolBar#explorerNavigation QToolButton { padding: 8px 12px; }
            QToolBar { background: #18181a; border-right: 1px solid #38383b; padding: 8px; spacing: 8px; }
            QToolButton { background: #272729; color: white; border: 2px solid transparent;
                border-radius: 8px; padding: 7px 3px; min-width: 62px; font: 13px 'Segoe UI'; }
            QToolButton:hover { background: #424248; }
            QToolButton:checked { background: %s; }
            QToolButton:pressed { background: #523584; }
            QToolButton:focus { border-color: #03dac5; }
        """ % PRIMARY_COLOR.name()
        toolbar.setStyleSheet(navigation_style)
        explorer_bar.setStyleSheet(navigation_style)
        host.addToolBar(Qt.TopToolBarArea, explorer_bar)
        host.addToolBar(Qt.LeftToolBarArea, toolbar)
        logo = QLabel()
        logo.setPixmap(asset_icon("logo_m.svg").pixmap(44, 44))
        logo.setFixedSize(74, 48)
        logo.setAlignment(Qt.AlignCenter)
        logo.setAccessibleName("Civitai Download Manager")
        explorer_bar.addWidget(logo)
        views = QActionGroup(explorer_bar)

        def action(bar, icon, title, tooltip, view=True):
            item = QAction(light_icon(icon), title, host)
            item.setToolTip(tooltip)
            if view:
                item.setCheckable(True)
                views.addAction(item)
            bar.addAction(item)
            bar.widgetForAction(item).setCursor(Qt.PointingHandCursor)
            return item

        host.search_action = action(explorer_bar, "search.png", "Model Explorer", "Search models")
        host.downloads_action = action(toolbar, "queue.svg", "Queue", "Downloads")
        host.downloaded_explorer_action = action(explorer_bar, "files.svg", "Downloaded Explorer", "Downloaded models")
        explorer_spacer = QWidget()
        explorer_spacer.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        explorer_bar.addWidget(explorer_spacer)
        host.connection_action = action(explorer_bar, "external_link.svg", "Connection", "Connection")
        host.connection_action.triggered.connect(host.show_connection)
        host.history_action = action(toolbar, "history.png", "History", "Download history")
        host.search_action.setChecked(True)
        spacer = QWidget()
        spacer.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Expanding)
        toolbar.addWidget(spacer)
        host.settings_action = action(toolbar, "setting.png", "Settings", "Settings", False)
        host.debugging_action = action(toolbar, "debug.png", "Debug", "Debugging", False)
        return toolbar
