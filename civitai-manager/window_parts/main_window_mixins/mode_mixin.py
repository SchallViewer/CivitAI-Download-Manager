from constants import PRIMARY_COLOR, CARD_BACKGROUND


class ModeMixin:
    MODE_SEARCH = 'search'
    MODE_DOWNLOADED = 'downloaded'

    def is_downloaded_mode(self):
        return getattr(self, 'current_left_view', self.MODE_SEARCH) == self.MODE_DOWNLOADED

    def _bump_ui_generation(self):
        try:
            self._ui_generation = int(getattr(self, '_ui_generation', 0)) + 1
        except Exception:
            self._ui_generation = 1

    def enter_search_mode(self):
        if getattr(self, '_model_name_editing', False):
            self.cancel_model_name_edit()
        if getattr(self, '_filename_editing', False):
            self.cancel_filename_edit()
        self._bump_ui_generation()
        self.current_left_view = self.MODE_SEARCH
        self.title_label.setText("Model Explorer")
        self.search_input.setPlaceholderText("Search models...")
        self._apply_detail_controls_for_mode()

    def enter_downloaded_mode(self):
        if getattr(self, '_model_name_editing', False):
            self.cancel_model_name_edit()
        if getattr(self, '_filename_editing', False):
            self.cancel_filename_edit()
        search_filter_timer = getattr(self, 'search_filter_timer', None)
        if search_filter_timer:
            search_filter_timer.stop()
        self._bump_ui_generation()
        self.current_left_view = self.MODE_DOWNLOADED
        self.title_label.setText("Downloaded Models")
        self.search_input.setPlaceholderText("Filter downloaded models...")
        self._apply_detail_controls_for_mode()

    def _update_explorer_header(self, downloaded_detail):
        color = CARD_BACKGROUND if self.is_downloaded_mode() else PRIMARY_COLOR
        self.title_container.setStyleSheet(
            f"background-color: {color.name()}; border-radius: 6px; padding: 10px;"
        )

    def _apply_detail_controls_for_mode(self):
        downloaded_detail = (
            self.is_downloaded_mode()
            and getattr(self, '_last_details_from_downloaded', False)
        )
        self._update_explorer_header(downloaded_detail)
        for control_name in ('manage_images_btn', 'edit_main_tag_btn'):
            control = getattr(self, control_name, None)
            if control:
                control.setVisible(downloaded_detail)
        filename_edit_btn = getattr(self, 'filename_edit_btn', None)
        if filename_edit_btn:
            filename_edit_btn.setVisible(
                downloaded_detail and bool(getattr(self, '_current_download_info', None))
            )

        if self.is_downloaded_mode():
            try:
                self.download_btn.setVisible(False)
                self.download_btn.setEnabled(False)
            except Exception as e:
                self._log_exception('mode:apply downloaded download_btn', e)
            try:
                if hasattr(self, 'custom_tags_input'):
                    self.custom_tags_input.setReadOnly(True)
                    self.custom_tags_input.setPlaceholderText("Select a version to view filename")
                    self.custom_tags_input.setText("")
            except Exception as e:
                self._log_exception('mode:apply downloaded custom_tags_input', e)
        else:
            try:
                self.download_btn.setVisible(True)
                warning = getattr(self, 'security_warning_label', None)
                self.download_btn.setEnabled(bool(getattr(self, 'current_version', None))
                                             and (warning is None or warning.isHidden()))
            except Exception as e:
                self._log_exception('mode:apply search download_btn', e)
            try:
                if hasattr(self, 'custom_tags_input'):
                    self.custom_tags_input.setReadOnly(False)
                    self.custom_tags_input.setPlaceholderText(
                        "Add custom tags (comma separated) to append to filename"
                    )
                    if hasattr(self, '_saved_custom_tags'):
                        self.custom_tags_input.setText(self._saved_custom_tags or "")
            except Exception as e:
                self._log_exception('mode:apply search custom_tags_input', e)
            try:
                self.delete_version_btn.setVisible(False)
            except Exception as e:
                self._log_exception('mode:apply search delete_version_btn', e)
            try:
                if hasattr(self, 'show_in_folder_btn'):
                    self.show_in_folder_btn.setVisible(False)
                    self.show_in_folder_btn.setEnabled(False)
            except Exception as e:
                self._log_exception('mode:apply search show_in_folder_btn', e)
            try:
                if hasattr(self, 'downloaded_filename_group'):
                    self.downloaded_filename_group.setVisible(False)
            except Exception as e:
                self._log_exception('mode:apply search downloaded_filename_group', e)
