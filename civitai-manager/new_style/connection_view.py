"""Select local checkpoint and LoRA versions from the downloaded gallery."""


from PyQt5.QtGui import QIcon, QTransform

from .connection_catalog import connection_kind
from .preview_overlay import PreviewOverlay
from .explorer_style import light_icon


class ConnectionViewMixin:
    connection_active = False
    _connection_collapsed = False
    preview_overlay = None

    def _preview_model(self, model):
        if self.preview_overlay is None:
            self.preview_overlay = PreviewOverlay(self)
        self.preview_overlay.open_model(model)

    def _toggle_connection_panel(self):
        self._connection_collapsed = not self._connection_collapsed
        self._size_connection_panel()

    def _size_connection_panel(self):
        width = 0 if self._connection_collapsed else self.connection_panel.minimumWidth()
        self.connection_splitter.setSizes([width, self.connection_splitter.width() - width])
        self._update_connection_toggle()
        self.relayout_model_cards()

    def _connection_panel_moved(self, position, index):
        if self.connection_active:
            self._connection_collapsed = self.connection_splitter.sizes()[0] == 0
            self._update_connection_toggle()
            self._splitter_relayout_timer.start()

    def _update_connection_toggle(self):
        label = "Show active models" if self._connection_collapsed else "Hide active models"
        angle = -90 if self._connection_collapsed else 90
        arrow = light_icon("head_arrow_down.svg").pixmap(22, 22)
        self.connection_toggle.setIcon(QIcon(arrow.transformed(QTransform().rotate(angle))))
        self.connection_toggle.setToolTip(label)
        self.connection_toggle.setAccessibleName(label)

    def show_connection(self):
        if self.connection_active:
            return

        self.connection_active = True
        self.connection_panel.show()
        self.connection_toggle.show()
        self.right_panel.hide()
        self.details_panel_reopen_button.hide()
        self.model_id_toggle.hide()
        self.model_id_container.hide()
        self.right_panel.setCurrentIndex(0)
        super().show_downloaded_explorer()
        self.title_label.setText("Connection")
        self._sync_connection_cards()
        self._size_connection_panel()

    def _leave_connection(self):
        if not self.connection_active:
            return

        self.connection_active = False
        if self.preview_overlay is not None:
            self.preview_overlay.dismiss()
        self.connection_panel.hide()
        self.connection_toggle.hide()
        self._sync_connection_cards()
        self.title_label.setText("Downloaded Models")
        self.model_id_toggle.show()
        self.model_id_container.setVisible(self.model_id_toggle.isChecked())
        self.right_panel.show()
        if self._details_panel_hidden:
            self.splitter.setSizes([self.splitter.width(), 0])
            self.details_panel_reopen_button.show()
        self.relayout_model_cards()

    def show_search_panel(self):
        self._leave_connection()
        super().show_search_panel()

    def show_downloaded_explorer(self):
        self._leave_connection()
        super().show_downloaded_explorer()

    def show_downloads_panel(self):
        self._leave_connection()
        super().show_downloads_panel()

    def show_history_panel(self):
        self._leave_connection()
        super().show_history_panel()

    def show_downloaded_model_details(self, model_data):
        if not self.connection_active:
            return super().show_downloaded_model_details(model_data)
        self.status_bar.showMessage(self.connection_panel.select(model_data), 4500)

    def _browse_resources(self, kind):
        combo = self.model_type_combo
        items = combo.get_items()
        matching = [value for _, value in items if connection_kind(value) == kind.casefold()]
        if not matching:
            self.status_bar.showMessage(f"No downloaded {kind} models found.", 4000)
            return
        combo.set_items(combo.parent_label, items, matching)
        self.search_input.clear()
        self.download_filter_timer.stop()
        self.handle_filter_change()
        self.search_input.setFocus()

    def _sync_connection_card(self, card):
        current = self.current_model or {}
        if self.connection_active:
            current = card.model_data if self.connection_panel.is_active(card.model_data) else {}
        card.sync_selection(current, self.connection_panel.unselect if self.connection_active else None,
                            self._preview_model if self.connection_active else None)

    def _sync_connection_cards(self):
        self.downloaded_manager.refresh_connection_order()
        for card in self.model_cards:
            self._sync_connection_card(card)
