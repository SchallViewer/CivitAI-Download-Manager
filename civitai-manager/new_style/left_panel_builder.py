# left_panel_builder.py
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QComboBox, QScrollArea,
    QGridLayout, QCheckBox, QPushButton, QSlider, QButtonGroup, QSizePolicy, QSplitter, QToolButton,
)
from PyQt5.QtCore import Qt, QSize
from constants import BASE_MODEL_FILTER_OPTIONS, TEXT_COLOR
from .badge_colors import Badge
from .connection_panel import ConnectionPanel
from window_parts.model_labels import primary_tag
from .components import CheckableTreeFilter, SortCombo
from .explorer_style import CONTROLS, light_icon, style_button


class ModelGrid(QGridLayout):
    """Apply the current display to new cards and those returning from the lazy cache."""
    def __init__(self, host):
        super().__init__(host.model_grid_container)
        self.host = host

    def addWidget(self, card, row, column):
        host = self.host
        compact = host.list_button.isChecked()
        card.set_display(host.thumbnail_size.value(), compact)
        if not card.property('tagResolved'):
            card.main_tag_label.setText(primary_tag(card.model_data, host.settings_manager))
            card.setProperty('tagResolved', True)
        host._sync_connection_card(card)
        super().addWidget(card, row, column)


class LeftPanelBuilder:
    def __init__(self, host):
        self.host = host

    def build(self, splitter):
        host = self.host

        host.model_list_container = QWidget()
        model_list_layout = QVBoxLayout(host.model_list_container)
        model_list_layout.setContentsMargins(15, 15, 15, 15)
        model_list_layout.setSpacing(12)
        host.model_list_container.setStyleSheet(CONTROLS)
        aliases = host.settings_manager.get('main_tag_aliases', []) or []
        Badge.wheels['tag'].register(row.get('alias') or row.get('tag') for row in aliases)
        host.title_container = QWidget()
        title_layout = QHBoxLayout(host.title_container)
        title_layout.setContentsMargins(0, 0, 0, 0)
        host.title_label = QLabel("Model Explorer")
        host.title_label.setStyleSheet("font: bold 22px 'Segoe UI'; color: #fafafa;")
        host.connection_toggle = QToolButton()
        host.connection_toggle.setFixedSize(32, 32)
        host.connection_toggle.setCursor(Qt.PointingHandCursor)
        host.connection_toggle.setStyleSheet("""
            QToolButton { background: #303035; border: none; border-radius: 6px; }
            QToolButton:hover { background: #514168; }
        """)
        host.connection_toggle.clicked.connect(host._toggle_connection_panel)
        host.connection_toggle.hide()
        title_layout.addWidget(host.connection_toggle)
        title_layout.addWidget(host.title_label)
        host.library_count = QLabel()
        host.library_count.setStyleSheet("color: #aaaab1; font: 600 18px 'Segoe UI';")
        title_layout.addWidget(host.library_count)
        title_layout.addStretch()
        host.model_id_toggle = id_toggle = QPushButton("Load by ID")
        id_toggle.setCheckable(True)
        title_layout.addWidget(style_button(id_toggle, 'primary'))
        views = QButtonGroup(host.title_container)
        host.grid_button = QPushButton()
        host.list_button = QPushButton()
        for button, title, icon in (
            (host.grid_button, 'Grid', 'grid.svg'),
            (host.list_button, 'List', 'list.svg'),
        ):
            button.setIcon(light_icon(icon))
            button.setIconSize(QSize(18, 18))
            button.setCheckable(True)
            button.setToolTip(title)
            button.setAccessibleName(title)
            button.setFixedSize(38, 36)
            style_button(button, 'icon')
            views.addButton(button)
            title_layout.addWidget(button)
        host.grid_button.setChecked(True)
        model_list_layout.addWidget(host.title_container)

        host.search_input = QLineEdit()
        host.search_input.setPlaceholderText("Search models...")
        host.search_input.addAction(light_icon("search.svg"), QLineEdit.LeadingPosition)
        host.search_input.setClearButtonEnabled(True)
        host.search_input.setMinimumHeight(40)
        model_list_layout.addWidget(host.search_input)

        filters_container = QWidget()
        filters_layout = QHBoxLayout(filters_container)
        filters_layout.setContentsMargins(0, 0, 0, 0)
        filters_layout.setSpacing(12)
        filters_container.setStyleSheet("""
            QPushButton, QComboBox { background: #3d3d40; color: #fafafa;
                border: 1px solid #515156; border-radius: 7px; }
            QPushButton { text-align: left; padding: 0 32px 0 13px; }
            QPushButton:hover, QComboBox:hover { background: #49494e; }
            QPushButton:focus, QComboBox:focus { border-color: #03dac5; }
            QPushButton:pressed { background: #303034; }
            QComboBox#sortOrder { padding: 0 32px 0 37px; }
            QComboBox#sortOrder::drop-down { width: 0; border: none; }
        """)

        host.model_type_combo = CheckableTreeFilter("Model")
        host.model_type_combo.set_items("All Models", [
            ("Checkpoints", "Checkpoint"),
            ("LoRAs", "LORA"),
            ("Hypernetworks", "Hypernetwork"),
            ("Embeddings", "TextualInversion"),
            ("Aesthetic Gradients", "AestheticGradient"),
        ])

        host.base_model_combo = CheckableTreeFilter("Base")
        host.base_model_combo.set_items(
            "All Base Models", BASE_MODEL_FILTER_OPTIONS
        )

        host.tag_filter = CheckableTreeFilter("Tag")
        host.tag_filter.set_items("All Tags", [])
        host.tag_filter.setVisible(False)
        filters_layout.addWidget(host.model_type_combo)
        filters_layout.addWidget(host.base_model_combo)

        filters_layout.addWidget(host.tag_filter)
        filters_layout.addStretch()
        host.sort_combo = SortCombo()
        host.sort_combo.setObjectName("sortOrder")
        host.sort_combo.setAccessibleName("Sort order")
        host.sort_combo.setFixedHeight(44)
        host.sort_combo.addItem("Relevance", None)
        host.sort_combo.addItem("Newest", "Newest")
        host.sort_combo.addItem("Most Downloaded", "Most Downloaded")
        host.sort_combo.addItem("Most Liked", "MostLiked")
        host.sort_combo.setMinimumWidth(125)
        host.sort_combo.setMaximumWidth(180)
        host.sort_combo.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        host.sort_combo.currentTextChanged.connect(host.sort_combo.setToolTip)
        host.sort_combo.setToolTip(host.sort_combo.currentText())
        filters_layout.addWidget(host.sort_combo)

        host.period_combo = QComboBox()
        host.period_combo.addItem("Any", None)
        host.period_combo.addItem("Week", "Week")
        host.period_combo.addItem("Month", "Month")
        host.period_combo.addItem("Year", "Year")
        host.period_combo.setSizeAdjustPolicy(QComboBox.AdjustToContents)
        filters_layout.addWidget(host.period_combo)

        host.nsfw_checkbox = QCheckBox("Include NSFW")
        host.nsfw_checkbox.setStyleSheet(f"color: {TEXT_COLOR.name()}; padding: 6px;")
        filters_layout.addWidget(host.nsfw_checkbox)

        model_list_layout.addWidget(filters_container)

        host.model_id_container = id_container = QWidget()
        id_layout = QHBoxLayout(id_container)
        id_layout.setContentsMargins(0, 0, 0, 0)
        id_layout.setSpacing(8)
        host.model_id_input = QLineEdit()
        host.model_id_input.setPlaceholderText("Load by Model ID")
        id_container.hide()
        id_toggle.toggled.connect(id_container.setVisible)
        id_toggle.toggled.connect(lambda checked: host.model_id_input.setFocus() if checked else host.search_input.setFocus())
        host.model_id_input.returnPressed.connect(host.load_model_by_id)
        id_layout.addWidget(host.model_id_input)
        host.model_id_btn = QPushButton("Load")
        host.model_id_btn.setToolTip("Load model details by ID")
        host.model_id_btn.clicked.connect(host.load_model_by_id)
        id_layout.addWidget(host.model_id_btn)
        model_list_layout.addWidget(id_container)

        host.scroll_area = QScrollArea()
        host.scroll_area.setWidgetResizable(True)
        host.scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOn)
        host.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        host.scroll_area.verticalScrollBar().valueChanged.connect(host.check_scroll)

        host.model_grid_container = QWidget()
        host.model_grid_container.setObjectName("gallery")
        host.thumbnail_size = QSlider(Qt.Horizontal)
        host.thumbnail_size.setRange(200, 340)
        host.thumbnail_size.setValue(240)
        host.thumbnail_size.setTracking(False)
        host.thumbnail_size.setAccessibleName("Thumbnail size")
        host.thumbnail_size.setFixedWidth(145)
        host.model_grid_layout = ModelGrid(host)
        host.model_grid_layout.setAlignment(Qt.AlignTop)
        host.model_grid_layout.setContentsMargins(5, 5, 5, 5)
        host.model_grid_layout.setSpacing(15)

        host.scroll_area.setWidget(host.model_grid_container)
        model_list_layout.addWidget(host.scroll_area)

        host.model_cards = []
        host.status_bar.addPermanentWidget(QLabel("Thumbnail size"))
        host.status_bar.addPermanentWidget(host.thumbnail_size)
        host.list_button.toggled.connect(host.thumbnail_size.setDisabled)
        host.list_button.toggled.connect(host.relayout_model_cards)
        host.thumbnail_size.valueChanged.connect(host.relayout_model_cards)

        browser = host.connection_splitter = QSplitter(Qt.Horizontal)
        host.connection_panel = ConnectionPanel(host.db_manager)
        host.connection_panel.hide()
        host.connection_panel.browse.connect(host._browse_resources)
        host.connection_panel.selection_changed.connect(host._sync_connection_cards)
        browser.addWidget(host.connection_panel)
        browser.addWidget(host.model_list_container)
        browser.setCollapsible(0, True)
        browser.setCollapsible(1, False)
        browser.setStretchFactor(1, 1)
        browser.splitterMoved.connect(host._connection_panel_moved)
        splitter.addWidget(browser)
        return host.model_list_container
