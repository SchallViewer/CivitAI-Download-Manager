# details_mixin.py
import os
import re
import subprocess
from PyQt5.QtGui import QPixmap, QColor, QDesktopServices, QGuiApplication
from PyQt5.QtCore import Qt, QUrl, QPropertyAnimation, QSequentialAnimationGroup
from PyQt5.QtWidgets import (
    QGraphicsColorizeEffect,
    QListWidgetItem,
    QInputDialog,
    QMessageBox,
)
from ui_helpers import ImageLoaderThread
from ui_components import ModelCard
from window_parts.image_manager_dialog import ImageManagerDialog


class DetailsMixin:
    def _log_edit_error(self, message):
        try:
            self._log_warning(message)
        except Exception:
            import logging
            logging.getLogger(__name__).error("%s", message)

    def _model_id(self):
        model = getattr(self, "current_model", None) or {}
        return model.get("id") or model.get("model_id") or model.get("_db_id")

    def _is_downloaded_detail(self):
        return (
            getattr(self, "current_left_view", "search") == "downloaded"
            and getattr(self, "_last_details_from_downloaded", False)
        )

    def _set_model_name_display(self, name):
        suffix = "  (Downloaded)" if self._is_downloaded_detail() else ""
        self.model_name.setText(f"{name}{suffix}")

    def begin_model_name_edit(self):
        model = getattr(self, "current_model", None) or {}
        if not model:
            return
        self._model_name_editing = True
        self.model_name_error.clear()
        self.model_name_error.setVisible(False)
        self.model_name.setVisible(False)
        self.model_name_edit.setText(str(model.get("name") or ""))
        self.model_name_edit.setVisible(True)
        self.edit_model_name_btn.setVisible(False)
        self.model_name_edit.setFocus()
        self.model_name_edit.selectAll()

    def cancel_model_name_edit(self):
        if not getattr(self, "_model_name_editing", False):
            return
        self._model_name_editing = False
        model = getattr(self, "current_model", None) or {}
        self._set_model_name_display(str(model.get("name") or ""))
        self.model_name_edit.setVisible(False)
        self.model_name.setVisible(True)
        self.edit_model_name_btn.setVisible(True)
        self.model_name_error.clear()
        self.model_name_error.setVisible(False)

    def commit_model_name_edit(self):
        if not getattr(self, "_model_name_editing", False):
            return
        name = self.model_name_edit.text().strip()
        if not name:
            message = "Model name cannot be blank."
            self.model_name_error.setText(message)
            self.model_name_error.setVisible(True)
            self._log_edit_error(message)
            return

        model_id = self._model_id()
        try:
            if not self.db_manager.is_model_name_available(name, model_id):
                message = "That model name is already in use."
                self.model_name_error.setText(message)
                self.model_name_error.setVisible(True)
                self._log_edit_error(message)
                return

            if self._is_downloaded_detail():
                saved, error = self.db_manager.rename_model(model_id, name)
                if not saved:
                    message = error or "Model name could not be saved."
                    self.model_name_error.setText(message)
                    self.model_name_error.setVisible(True)
                    self._log_edit_error(message)
                    return
        except Exception as error:
            message = f"Model name could not be saved: {error}"
            self.model_name_error.setText(message)
            self.model_name_error.setVisible(True)
            self._log_edit_error(message)
            return

        self.current_model["name"] = name
        if isinstance(getattr(self, "_last_details_model_data", None), dict):
            self._last_details_model_data["name"] = name
        self._model_name_editing = False
        self.model_name_edit.setVisible(False)
        self.model_name.setVisible(True)
        self.edit_model_name_btn.setVisible(True)
        self._set_model_name_display(name)
        self._refresh_model_cards(name=name)
        if self._is_downloaded_detail() and getattr(self, "downloaded_manager", None):
            self.downloaded_manager.filter_downloaded_models()

    def _refresh_model_cards(self, name=None, main_tag=None, tags=None):
        model_id = self._model_id()
        if model_id is None:
            return

        cards = list(getattr(self, "model_cards", []) or [])
        cards.extend(self.findChildren(ModelCard))
        seen = set()
        for card in cards:
            if id(card) in seen:
                continue
            seen.add(id(card))
            card_model = getattr(card, "model_data", {}) or {}
            card_id = card_model.get("id") or card_model.get("model_id") or card_model.get("_db_id")
            if str(card_id) != str(model_id):
                continue
            if name is not None:
                card.set_model_name(name)
            if tags is not None:
                card.model_data["tags"] = list(tags)
            if main_tag is not None:
                card.set_main_tag(main_tag)

        for model_data in (getattr(self, "_left_agg_downloaded", {}) or {}).values():
            card_id = model_data.get("id") or model_data.get("model_id") or model_data.get("_db_id")
            if str(card_id) != str(model_id):
                continue
            if name is not None:
                model_data["name"] = name
            if tags is not None:
                model_data["tags"] = list(tags)
            if main_tag is not None:
                model_data["main_tag"] = main_tag

    def change_main_tag(self):
        if not self._is_downloaded_detail():
            return
        model_id = self._model_id()
        try:
            tags = self.db_manager.get_model_tags(model_id)
            current_tag = getattr(self, "_current_primary_tag", "")
            tag_name, accepted = QInputDialog.getItem(
                self,
                "Change main tag",
                "Select or enter a tag:",
                tags,
                max(0, tags.index(current_tag)) if current_tag in tags else 0,
                True,
            )
            if not accepted:
                return
            tag_name = tag_name.strip()
            if not tag_name:
                QMessageBox.warning(self, "Invalid tag", "Tag name cannot be blank.")
                return

            saved, error = self.db_manager.update_main_tag(model_id, tag_name)
            if not saved:
                raise RuntimeError(error or "Main tag could not be saved.")
            tags = self.db_manager.get_model_tags(model_id)
            main_tag = tags[0]
            self.current_model["tags"] = tags
            self.current_model["main_tag"] = main_tag
            self._current_primary_tag = main_tag
            self.model_primary_tag_label.setText(main_tag)
            self.model_primary_tag_label.setVisible(True)
            self._refresh_model_cards(main_tag=main_tag, tags=tags)
            if self._is_downloaded_detail() and getattr(self, "downloaded_manager", None):
                self.downloaded_manager.setup_downloaded_filters()
                self.downloaded_manager.filter_downloaded_models()
        except Exception as error:
            self._log_edit_error(f"Main tag could not be changed: {error}")
            QMessageBox.critical(self, "Main tag update failed", str(error))

    def open_image_manager(self):
        if not self._is_downloaded_detail():
            return
        model_id = self._model_id()
        version = getattr(self, "current_version", None) or {}
        version_id = version.get("id") or version.get("version_id")
        if not model_id or not version_id:
            QMessageBox.warning(self, "No version selected", "Select a downloaded version first.")
            return
        dialog = ImageManagerDialog(
            self,
            model_id,
            (getattr(self, "current_model", None) or {}).get("name") or "model",
            version_id,
            parent=self,
        )
        dialog.imagesChanged.connect(self._refresh_downloaded_images)
        dialog.exec_()

    def _refresh_downloaded_images(self):
        version = getattr(self, "current_version", None) or {}
        version_id = version.get("id") or version.get("version_id")
        if not version_id:
            return
        current_source = None
        old_index = int(getattr(self, "details_image_index", 0))
        old_urls = getattr(self, "details_images_urls", [])
        if 0 <= old_index < len(old_urls):
            current_source = old_urls[old_index]

        try:
            rows = self.db_manager.get_version_images(version_id)
            urls = [
                row["local_path"] if row.get("local_path") and os.path.isfile(row["local_path"])
                else row.get("url")
                for row in rows
            ]
            self.details_images_urls = [source for source in urls if source]
            if current_source in self.details_images_urls:
                self.details_image_index = self.details_images_urls.index(current_source)
            else:
                self.details_image_index = min(
                    old_index,
                    max(0, len(self.details_images_urls) - 1),
                )
            self._load_details_image_by_index(self.details_image_index)
        except Exception as error:
            self._log_edit_error(f"Showcase images could not be refreshed: {error}")

    def toggle_filename_edit(self):
        if not self._is_downloaded_detail():
            return
        if getattr(self, "_filename_editing", False):
            self.commit_filename_edit()
            return
        current_name = self.custom_tags_input.text().strip()
        if not current_name or current_name == "No file downloaded for this version":
            return
        self._filename_original = current_name
        self._filename_original_stem, self._filename_extension = os.path.splitext(current_name)
        self.custom_tags_input.setText(self._filename_original_stem)
        self.custom_tags_input.setReadOnly(False)
        self.filename_extension_label.setText(self._filename_extension)
        self.filename_extension_label.setVisible(True)
        self._filename_editing = True
        self._set_filename_confirm_enabled()
        self._set_filename_button_icon("yes.png", "Confirm filename")
        self.custom_tags_input.setFocus()
        self.custom_tags_input.selectAll()

    def _set_filename_button_icon(self, icon_name, tooltip):
        icons_dir = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "icons",
        )
        from PyQt5.QtGui import QIcon
        self.filename_edit_btn.setIcon(QIcon(os.path.join(icons_dir, icon_name)))
        self.filename_edit_btn.setToolTip(tooltip)

    def _set_filename_confirm_enabled(self):
        if not getattr(self, "_filename_editing", False):
            return
        stem = self.custom_tags_input.text().strip()
        self.filename_edit_btn.setEnabled(
            bool(stem) and stem != getattr(self, "_filename_original_stem", "")
        )

    def cancel_filename_edit(self):
        if not getattr(self, "_filename_editing", False):
            return
        self._filename_editing = False
        self.custom_tags_input.setText(self._filename_original)
        self.custom_tags_input.setReadOnly(True)
        self.filename_extension_label.clear()
        self.filename_extension_label.setVisible(False)
        self.filename_edit_btn.setEnabled(True)
        self._set_filename_button_icon("edit.png", "Edit filename")

    def commit_filename_edit(self):
        if not getattr(self, "_filename_editing", False):
            return
        stem = self.custom_tags_input.text().strip()
        if not stem or re.search(r'[<>:"/\\|?*\x00-\x1f]', stem) or stem.endswith((".", " ")):
            self._filename_error("Filename contains invalid characters or is empty.")
            return
        if stem.split(".", 1)[0].upper() in {
            "CON", "PRN", "AUX", "NUL",
            *(f"COM{index}" for index in range(1, 10)),
            *(f"LPT{index}" for index in range(1, 10)),
        }:
            self._filename_error("Filename is reserved by Windows.")
            return

        new_name = f"{stem}{self._filename_extension}"
        old_info = getattr(self, "_current_download_info", {}) or {}
        old_path = old_info.get("file_path")
        resolved_old_path = (
            old_path if old_path and os.path.isabs(old_path)
            else self._resolve_downloaded_file_path(old_path or old_info.get("original_file_name"))
        )
        if resolved_old_path:
            new_path = os.path.join(os.path.dirname(resolved_old_path), new_name)
        else:
            new_path = new_name

        moved_file = False
        try:
            file_exists = bool(resolved_old_path and os.path.isfile(resolved_old_path))
            same_path = bool(
                resolved_old_path
                and os.path.normcase(os.path.abspath(resolved_old_path))
                == os.path.normcase(os.path.abspath(new_path))
            )
            if os.path.exists(new_path) and not same_path:
                raise FileExistsError(f"A file already exists at {new_path}")
            if file_exists and not same_path:
                os.rename(resolved_old_path, new_path)
                moved_file = True

            model_id = self._model_id()
            version = getattr(self, "current_version", None) or {}
            version_id = version.get("id") or version.get("version_id")
            saved = self.db_manager.rename_downloaded_file(
                model_id,
                version_id,
                old_path,
                new_path,
                self._filename_original,
                new_name,
            )
            if not saved:
                raise RuntimeError("The matching download record could not be updated.")
        except Exception as error:
            if moved_file:
                try:
                    os.rename(new_path, resolved_old_path)
                except OSError as rollback_error:
                    self._log_edit_error(f"File rename rollback failed: {rollback_error}")
            self._filename_error(f"Filename could not be changed: {error}")
            return

        self._filename_editing = False
        self._current_download_info["file_path"] = new_path
        self._current_download_info["original_file_name"] = new_name
        self._last_downloaded_file_path = new_path
        self.custom_tags_input.setText(new_name)
        self.custom_tags_input.setReadOnly(True)
        self.filename_extension_label.clear()
        self.filename_extension_label.setVisible(False)
        self.filename_edit_btn.setEnabled(True)
        self._set_filename_button_icon("edit.png", "Edit filename")
        self._update_show_in_folder_state()

    def _filename_error(self, message):
        self._log_edit_error(message)
        QMessageBox.critical(self, "Filename update failed", message)
        self.cancel_filename_edit()

    def show_model_details(self, model_data):
        self.cancel_model_name_edit()
        self.cancel_filename_edit()
        model_data = self._normalize_model_payload(model_data)
        self.current_model = model_data
        self._last_downloaded_file_path = None
        try:
            self._last_details_model_data = model_data
            self._last_details_from_downloaded = bool(
                getattr(self, '_incoming_show_from_downloaded', False)
            )
        except Exception:
            pass
        self.right_panel.setCurrentIndex(0)
        try:
            self._showing_downloaded_details = False
        except Exception:
            pass
        try:
            self._update_show_in_folder_state()
        except Exception as e:
            self._log_exception('details:update show_in_folder state (show_model_details)', e)

        if not getattr(self, '_suppress_details_initial_load', False):
            self.details_images_urls = self._collect_details_images(model_data, max_images=5)
            self.details_image_index = 0
            self._load_details_image_by_index(self.details_image_index)

        self._set_model_name_display(model_data.get('name', 'Untitled Model'))
        self.model_name.setVisible(True)
        self.model_name_edit.setVisible(False)
        self.edit_model_name_btn.setVisible(True)
        self.manage_images_btn.setVisible(self._is_downloaded_detail())
        self.edit_main_tag_btn.setVisible(self._is_downloaded_detail())
        self.filename_edit_btn.setVisible(False)
        self.filename_edit_btn.setEnabled(False)
        self.filename_extension_label.clear()
        self.filename_extension_label.setVisible(False)
        self.custom_tags_input.setReadOnly(self._is_downloaded_detail())
        self._current_download_info = None
        creator_name = model_data.get('creator_name', 'Unknown')
        self.model_creator.setText(f"by {creator_name}")

        try:
            raw_type = model_data.get('type') or ''
            type_map = {
                'LORA': 'LoRA',
                'Embeddings': 'Embedding',
                'TextualInversion': 'Textual Inversion',
                'Hypernetwork': 'Hypernetwork',
                'Checkpoint': 'Checkpoint',
                'Aesthetic': 'Aesthetic Gradient',
                'Textures': 'Textures',
            }
            type_label = type_map.get(raw_type, str(raw_type)) if raw_type else ''
            try:
                self.model_type_label.setText(type_label)
                self.model_type_label.setVisible(bool(type_label))
            except Exception:
                pass

            tags = model_data.get('tags') or []
            primary_tag = str(model_data.get('main_tag') or '')
            if tags:
                names = []
                for t in tags:
                    if isinstance(t, dict):
                        n = t.get('name') or ''
                    else:
                        n = str(t or '')
                    if n:
                        names.append(n)
                try:
                    if hasattr(self, 'settings_manager'):
                        pri_raw = self.settings_manager.get('priority_tags', '') or ''
                        priority = [p.strip().lower() for p in pri_raw.split(',') if p.strip()]
                        if not priority:
                            priority = ['meme', 'concept', 'character', 'style', 'clothing', 'pose']
                    else:
                        priority = ['meme', 'concept', 'character', 'style', 'clothing', 'pose']
                except Exception:
                    priority = ['meme', 'concept', 'character', 'style', 'clothing', 'pose']
                if not primary_tag:
                    lower_map = {n.lower(): n for n in names}
                    chosen = None
                    for p in priority:
                        if p in lower_map:
                            chosen = lower_map[p]
                            break
                    if not chosen and names:
                        chosen = names[0]
                    primary_tag = chosen or ''
            self._current_primary_tag = primary_tag
            try:
                self.model_primary_tag_label.setText(primary_tag)
                self.model_primary_tag_label.setVisible(bool(primary_tag))
            except Exception:
                pass

            base_model_name = ''
            if isinstance(model_data.get('baseModel'), str):
                base_model_name = model_data.get('baseModel')
            else:
                versions = model_data.get('modelVersions') or []
                if versions and isinstance(versions[0], dict):
                    bm = versions[0].get('baseModel')
                    if isinstance(bm, str):
                        base_model_name = bm
            try:
                self.model_base_tag.setText(base_model_name)
                self.model_base_tag.setVisible(bool(base_model_name))
            except Exception:
                pass
        except Exception:
            pass

        try:
            model_id = str(model_data.get('id') or model_data.get('model_id') or '')
            if model_id:
                self.model_id_label.setText(f"ID: {model_id}")
                self.model_id_label.setVisible(True)

                def _on_id_click(event, mid=model_id):
                    try:
                        QGuiApplication.clipboard().setText(str(mid))
                    except Exception:
                        pass
                    try:
                        effect = QGraphicsColorizeEffect()
                        effect.setColor(QColor('#4caf50'))
                        effect.setStrength(0.0)
                        self.model_id_label.setGraphicsEffect(effect)
                        anim_in = QPropertyAnimation(effect, b"strength")
                        anim_in.setStartValue(0.0)
                        anim_in.setEndValue(1.0)
                        anim_in.setDuration(220)
                        anim_out = QPropertyAnimation(effect, b"strength")
                        anim_out.setStartValue(1.0)
                        anim_out.setEndValue(0.0)
                        anim_out.setDuration(700)
                        seq = QSequentialAnimationGroup(self)
                        seq.addAnimation(anim_in)
                        seq.addAnimation(anim_out)
                        seq.start()
                    except Exception:
                        pass

                try:
                    self.model_id_label.mousePressEvent = _on_id_click
                except Exception:
                    pass
            else:
                self.model_id_label.setVisible(False)
        except Exception:
            try:
                self.model_id_label.setVisible(False)
            except Exception:
                pass

        downloads = self._safe_get_number(
            model_data, ('downloadCount', 'downloads', 'download_count', 'downloadCount')
        )
        ratings = self._safe_get_number(
            model_data, ('ratingCount', 'rating_count', 'ratings', 'ratingsCount')
        )
        try:
            if (not downloads) or downloads == 0:
                stats = model_data.get('stats') or {}
                downloads = self._safe_get_number(stats, ('downloadCount', 'downloads')) or downloads
            if (not ratings) or ratings == 0:
                stats = model_data.get('stats') or {}
                ratings = self._safe_get_number(stats, ('ratingCount', 'ratings')) or ratings
        except Exception:
            pass
        try:
            if (not downloads) or downloads == 0:
                v_total = 0
                for v in model_data.get('modelVersions') or []:
                    sv = v.get('stats') or {}
                    v_total += self._safe_get_number(sv, ('downloadCount', 'downloads'))
                if v_total:
                    downloads = v_total
            if (not ratings) or ratings == 0:
                r_total = 0
                for v in model_data.get('modelVersions') or []:
                    sv = v.get('stats') or {}
                    r_total += self._safe_get_number(sv, ('ratingCount', 'ratings'))
                if r_total:
                    ratings = r_total
        except Exception:
            pass
        self.downloads_count.setText(str(downloads))
        self.ratings_count.setText(str(ratings))
        self.description.setHtml(model_data.get('description', 'No description available'))

        base_model_val = model_data.get('baseModel') or ''
        self.model_base_model.setText(f"Base model: {base_model_val}" if base_model_val else "")
        pub = self._extract_date(model_data, ('publishedAt',))
        upd = self._extract_date(model_data, ('updatedAt',))
        self.model_published.setText(f"Published: {pub}" if pub else "")
        self.model_updated.setText(f"Updated: {upd}" if upd else "")

        self.version_list.clear()
        versions = model_data.get('modelVersions', [])
        model_id = model_data.get('id') if isinstance(model_data, dict) else None
        for version in versions:
            vname = version.get('name', 'Unknown')
            version = self._normalize_version_payload(version)
            vb = version.get('baseModel') or ''
            extra = f" - base: {vb}" if vb else ''

            size_label = ''
            try:
                files = version.get('files') or []
                selected_file = None
                for f in files:
                    if isinstance(f, dict) and f.get('type') == 'Model':
                        selected_file = f
                        break
                if selected_file is None:
                    for f in files:
                        if isinstance(f, dict):
                            selected_file = f
                            break

                if isinstance(selected_file, dict):
                    size_kb = selected_file.get('sizeKB')
                    if isinstance(size_kb, (int, float)) and float(size_kb) > 0:
                        size_mib = float(size_kb) / 1024.0
                        size_label = f" ({size_mib:.2f} Mib)"
            except Exception:
                size_label = ''
            downloaded_flag = False
            try:
                vid = version.get('id')
                if model_id and vid and hasattr(self, 'db_manager'):
                    downloaded_flag = self.db_manager.is_model_downloaded(model_id, vid)
            except Exception:
                downloaded_flag = False

            label = f"Version {vname}{extra}{size_label}"
            if downloaded_flag:
                label = label + "  (Downloaded)"

            item = QListWidgetItem(label)
            item.setData(Qt.UserRole, version)
            try:
                item.setData(Qt.UserRole + 1, bool(downloaded_flag))
            except Exception:
                pass
            self.version_list.addItem(item)

        self.trigger_words.clear()
        try:
            self.download_btn.setVisible(True)
        except Exception:
            pass
        self.download_btn.setEnabled(False)

    def _collect_details_images(self, model_data, max_images=5):
        urls = []
        seen = set()

        def add_url(u):
            if not u or not isinstance(u, str):
                return
            low = u.lower()
            for ext in ('.mp4', '.webm', '.mov', '.mkv', '.avi'):
                if low.endswith(ext) or ext in low:
                    return
            if u in seen:
                return
            seen.add(u)
            urls.append(u)

        for key in ('images', 'gallery', 'modelImages'):
            imgs = model_data.get(key) or []
            for img in imgs:
                if isinstance(img, dict):
                    add_url(img.get('url') or img.get('thumbnail'))
                else:
                    add_url(str(img))
                if len(urls) >= max_images:
                    return urls

        for version in model_data.get('modelVersions', []):
            for img in (version.get('images') or []):
                if isinstance(img, dict):
                    add_url(img.get('url') or img.get('thumbnail'))
                else:
                    add_url(str(img))
                if len(urls) >= max_images:
                    return urls

        showcase = self._extract_image_url(model_data)
        add_url(showcase)
        return urls

    def _load_details_image_by_index(self, index):
        try:
            if not self.details_images_urls:
                self.model_image.clear()
                self.details_index_label.setText("")
                self.prev_image_btn.setEnabled(False)
                self.next_image_btn.setEnabled(False)
                return

            index = max(0, min(index, len(self.details_images_urls) - 1))
            url = self.details_images_urls[index]
            self.details_index_label.setText(f"{index+1} / {len(self.details_images_urls)}")
            self.prev_image_btn.setEnabled(index > 0)
            self.next_image_btn.setEnabled(index < len(self.details_images_urls) - 1)

            try:
                self._details_image_generation = int(getattr(self, '_details_image_generation', 0)) + 1
                self._expected_details_generation = self._details_image_generation
                self._expected_details_mode = getattr(self, 'current_left_view', 'search')
            except Exception:
                self._expected_details_generation = None
                self._expected_details_mode = None

            self.details_image_attempts = set()
            headers = self.api.headers if hasattr(self, 'api') else None
            try:
                self._expected_details_image = url
            except Exception:
                self._expected_details_image = None
            thread = ImageLoaderThread(
                url, self._expected_details_generation, headers=headers
            )
            thread.image_loaded.connect(self.set_details_image)
            thread.start()
            self.image_loader_threads.append(thread)
        except Exception:
            pass

    def _change_details_image(self, delta):
        if not self.details_images_urls:
            return
        self.details_image_index = max(
            0, min(self.details_image_index + delta, len(self.details_images_urls) - 1)
        )
        self._load_details_image_by_index(self.details_image_index)

    def set_details_image(self, url, data_bytes, request_id):
        try:
            if request_id != getattr(self, '_expected_details_generation', None):
                return

            try:
                expected_mode = getattr(self, '_expected_details_mode', None)
                current_mode = getattr(self, 'current_left_view', 'search')
                if expected_mode and expected_mode != current_mode:
                    return
            except Exception:
                pass

            expected = getattr(self, '_expected_details_image', None)
            if expected and url != expected:
                return

            if isinstance(data_bytes, (bytes, bytearray)):
                b = bytes(data_bytes)
                if b[:6] in (b'GIF87a', b'GIF89a'):
                    tried = self.details_image_attempts

                    def _is_video(u):
                        if not u or not isinstance(u, str):
                            return False
                        low = u.lower()
                        for ext in ('.mp4', '.webm', '.mov', '.mkv', '.avi'):
                            if low.endswith(ext) or ext in low:
                                return True
                        return False

                    if self.current_version:
                        images = self.current_version.get('images') or []
                        for img in images:
                            if isinstance(img, dict):
                                candidate = img.get('url') or img.get('thumbnail')
                            else:
                                candidate = str(img)
                            if candidate and (not _is_video(candidate)) and candidate not in tried:
                                try:
                                    tried.add(candidate)
                                    headers = self.api.headers if hasattr(self, 'api') else None
                                    try:
                                        self._details_image_generation = int(getattr(self, '_details_image_generation', 0)) + 1
                                        self._expected_details_generation = self._details_image_generation
                                        self._expected_details_mode = getattr(self, 'current_left_view', 'search')
                                        self._expected_details_image = candidate
                                    except Exception:
                                        self._expected_details_image = None
                                    thread = ImageLoaderThread(
                                        candidate,
                                        self._expected_details_generation,
                                        headers=headers,
                                    )
                                    thread.image_loaded.connect(self.set_details_image)
                                    thread.start()
                                    self.image_loader_threads.append(thread)
                                    return
                                except Exception:
                                    continue
                    return

                pixmap = QPixmap()
                pixmap.loadFromData(b)
                if not pixmap.isNull():
                    scaled = pixmap.scaled(300, 300, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                    self.model_image.setPixmap(scaled)
            else:
                scaled = data_bytes.scaled(300, 300, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                self.model_image.setPixmap(scaled)
        except Exception:
            pass

    def version_selected(self):
        selected_items = self.version_list.selectedItems()
        if selected_items:
            self.cancel_filename_edit()
            version = self._normalize_version_payload(selected_items[0].data(Qt.UserRole))
            self.current_version = version
            in_downloaded = getattr(self, 'current_left_view', 'search') == 'downloaded'
            info = self._set_downloaded_file_path_for_version(version)
            try:
                if hasattr(self, 'custom_tags_input'):
                    if in_downloaded:
                        filename_text = "No file downloaded for this version"
                        if info and info.get('file_path'):
                            filename_text = os.path.basename(info.get('file_path'))
                        elif info and info.get('original_file_name'):
                            filename_text = info.get('original_file_name')
                        self.custom_tags_input.setReadOnly(True)
                        self.custom_tags_input.setPlaceholderText("Downloaded filename")
                        self.custom_tags_input.setText(filename_text)
                        self.filename_edit_btn.setVisible(self._is_downloaded_detail())
                        self.filename_edit_btn.setEnabled(
                            bool(
                                self._current_download_info
                                and (
                                    self._current_download_info.get("file_path")
                                    or self._current_download_info.get("original_file_name")
                                )
                            )
                        )
                        try:
                            if hasattr(self, 'show_in_folder_btn'):
                                self.show_in_folder_btn.setVisible(True)
                                self.show_in_folder_btn.setEnabled(
                                    bool(getattr(self, '_last_downloaded_file_path', None))
                                )
                        except Exception:
                            pass
                    else:
                        self.custom_tags_input.setReadOnly(False)
                        self.filename_edit_btn.setVisible(False)
                        self.filename_edit_btn.setEnabled(False)
            except Exception:
                pass
            try:
                self._update_show_in_folder_state()
            except Exception as e:
                self._log_exception('details:update show_in_folder state (version_selected)', e)
            try:
                if getattr(self, 'delete_version_btn', None):
                    self.delete_version_btn.setVisible(in_downloaded)
                    if in_downloaded and self.current_model:
                        mid = self.current_model.get('id') or self.current_model.get('model_id')
                        vid = version.get('id') or version.get('version_id')
                        is_downloaded = False
                        try:
                            if mid and vid and hasattr(self, 'db_manager'):
                                is_downloaded = self.db_manager.has_download_record(mid, vid)
                        except Exception:
                            is_downloaded = False
                        self.delete_version_btn.setEnabled(is_downloaded)
                        try:
                            if hasattr(self, 'show_in_folder_btn'):
                                self.show_in_folder_btn.setVisible(True)
                                if not is_downloaded:
                                    self._last_downloaded_file_path = None
                                self.show_in_folder_btn.setEnabled(
                                    is_downloaded and bool(getattr(self, '_last_downloaded_file_path', None))
                                )
                        except Exception:
                            pass
                    else:
                        self.delete_version_btn.setEnabled(False)
                        try:
                            if hasattr(self, 'show_in_folder_btn'):
                                self.show_in_folder_btn.setVisible(False)
                                self.show_in_folder_btn.setEnabled(False)
                        except Exception:
                            pass
            except Exception:
                pass

            trigger_words = version.get('trainedWords', [])
            if trigger_words:
                self.trigger_words.setText("\n".join(trigger_words))
            else:
                self.trigger_words.setText("No trigger words available")

            unsafe = False
            try:
                files = version.get('files') or []
                for f in files:
                    if not isinstance(f, dict):
                        continue
                    if f.get('type') == 'Model':
                        name = (f.get('name') or '').lower()
                        if name.endswith('.pt') or name.endswith('.pth'):
                            unsafe = True
                            break
            except Exception:
                unsafe = False

            if unsafe:
                self.security_warning_label.setText(
                    "Security warning: This version only provides PickleTensor files (.pt/.pth), "
                    "which can execute code when loaded and are not supported here. "
                    "Use 'Open on Civitai' to download at your own risk."
                )
                self.security_warning_label.setVisible(True)
                self.download_btn.setEnabled(False)
            else:
                self.security_warning_label.setVisible(False)
                self.download_btn.setEnabled(True)
            self.details_image_attempts = set()
            vb = version.get('baseModel') or ''
            if vb:
                self.model_base_model.setText(f"Base model: {vb}")
            pubv = self._extract_date(version, ('publishedAt',))
            updv = self._extract_date(version, ('updatedAt',))
            self.model_published.setText(
                f"Published: {pubv}" if pubv else self.model_published.text()
            )
            self.model_updated.setText(f"Updated: {updv}" if updv else self.model_updated.text())

            def _is_video(u: str) -> bool:
                if not u or not isinstance(u, str):
                    return False
                low = u.lower()
                for ext in ('.mp4', '.webm', '.mov', '.mkv', '.avi'):
                    if low.endswith(ext) or ext in low:
                        return True
                return False

            urls = []
            seen = set()

            def _add(u: str):
                if not u or not isinstance(u, str):
                    return
                if _is_video(u):
                    return
                if u in seen:
                    return
                seen.add(u)
                urls.append(u)

            used_local = False
            try:
                if in_downloaded and hasattr(self, 'db_manager'):
                    vid = version.get('id') or version.get('version_id')
                    if vid:
                        for image in self.db_manager.get_version_images(vid):
                            local_path = image.get('local_path')
                            source = (
                                local_path if local_path and os.path.isfile(local_path)
                                else image.get('url')
                            )
                            _add(source)
                        used_local = bool(urls)
            except Exception:
                used_local = False

            if not used_local:
                for img in (version.get('images') or []):
                    if isinstance(img, dict):
                        _add(img.get('url') or img.get('thumbnail'))
                    else:
                        _add(str(img))

            if not urls:
                for key in ('images', 'gallery', 'modelImages'):
                    for img in (self.current_model or {}).get(key, []) or []:
                        if isinstance(img, dict):
                            _add(img.get('url') or img.get('thumbnail'))
                        else:
                            _add(str(img))
                        if len(urls) >= 5:
                            break
                    if len(urls) >= 5:
                        break

            self.details_images_urls = urls[:10] if in_downloaded else urls[:5]
            self.details_image_index = 0
            self._load_details_image_by_index(self.details_image_index)

    def _resolve_downloaded_file_path(self, filename_or_path):
        try:
            if not filename_or_path:
                return None
            if os.path.isabs(filename_or_path):
                return os.path.normpath(filename_or_path)
            try:
                download_dir = self.settings_manager.get("download_dir")
            except Exception:
                download_dir = None
            if download_dir:
                expanded = os.path.expandvars(download_dir)
                candidate = os.path.join(expanded, filename_or_path)
                return os.path.normpath(candidate)
        except Exception:
            return None
        return None

    def show_model_in_folder(self):
        try:
            file_path = getattr(self, '_last_downloaded_file_path', None)
            if not file_path and getattr(self, 'current_model', None) and getattr(self, 'current_version', None):
                mid = (self.current_model or {}).get('id') or (self.current_model or {}).get('model_id')
                vid = (self.current_version or {}).get('id') or (self.current_version or {}).get('version_id')
                if mid and vid and hasattr(self, 'db_manager'):
                    info = self.db_manager.get_downloaded_file_info(mid, vid)
                    if info:
                        file_path = info.get('file_path') or self._resolve_downloaded_file_path(
                            info.get('original_file_name')
                        )

            if file_path and not os.path.isabs(file_path):
                file_path = self._resolve_downloaded_file_path(file_path)

            if file_path:
                file_path = os.path.normpath(file_path)

            if file_path and os.path.exists(file_path):
                subprocess.run(["explorer", "/select,", file_path], check=False)
                return

            if file_path:
                folder = os.path.dirname(file_path)
                if folder and os.path.exists(folder):
                    subprocess.run(["explorer", folder], check=False)
                    return

            try:
                download_dir = self.settings_manager.get("download_dir")
            except Exception:
                download_dir = None
            if download_dir:
                folder = os.path.expandvars(download_dir)
                if folder and os.path.exists(folder):
                    subprocess.run(["explorer", folder], check=False)
        except Exception:
            pass

    def open_model_in_browser(self):
        if self.current_model:
            model_id = self.current_model.get('id')
            if model_id:
                # Changed to open on 'civitai.red' instead of 'civitai.com' after new release platform that includes sfw and nsfw models
                url = f"https://civitai.red/models/{model_id}"
                QDesktopServices.openUrl(QUrl(url))

    def _get_downloaded_file_path_for_current(self):
        try:
            mid = (self.current_model or {}).get('id') or (self.current_model or {}).get('model_id')
            vid = (self.current_version or {}).get('id') or (self.current_version or {}).get('version_id')
            if not (mid and vid and hasattr(self, 'db_manager')):
                return None
            info = self.db_manager.get_downloaded_file_info(mid, vid)
            if not info:
                return None
            file_path = info.get('file_path')
            return file_path
        except Exception as e:
            self._log_exception('details:get_downloaded_file_path_for_current', e)
            return None

    def _set_downloaded_file_path_for_version(self, version):
        self._last_downloaded_file_path = None
        self._current_download_info = None
        if getattr(self, 'current_left_view', 'search') != 'downloaded':
            return None

        try:
            mid = (self.current_model or {}).get('id') or (self.current_model or {}).get('model_id')
            vid = version.get('id') or version.get('version_id')
            if mid and vid and hasattr(self, 'db_manager'):
                info = self.db_manager.get_downloaded_file_info(mid, vid)
                if info:
                    self._current_download_info = info
                    self._last_downloaded_file_path = info.get('file_path')
                    if not self._last_downloaded_file_path and info.get('original_file_name'):
                        self._last_downloaded_file_path = self._resolve_downloaded_file_path(
                            info.get('original_file_name')
                        )
                    return info
        except Exception as e:
            self._log_exception('details:set downloaded file path for version', e)
        return None

    def version_item_clicked(self, item):
        if getattr(self, 'current_left_view', 'search') != 'downloaded':
            return
        version = self._normalize_version_payload(item.data(Qt.UserRole))
        self.current_version = version
        self._set_downloaded_file_path_for_version(version)
        self._update_show_in_folder_state()

    def _update_show_in_folder_state(self):
        if not hasattr(self, 'show_in_folder_btn'):
            return
        in_downloaded = (
            getattr(self, 'current_left_view', 'search') == 'downloaded'
            or getattr(self, '_incoming_show_from_downloaded', False)
        )
        if not in_downloaded:
            self.show_in_folder_btn.setVisible(False)
            return

        file_path = getattr(self, '_last_downloaded_file_path', None)
        exists = bool(file_path and os.path.exists(file_path))
        self.show_in_folder_btn.setVisible(True)
        self.show_in_folder_btn.setEnabled(exists)

    # def show_model_in_folder(self):
    #     file_path = self._get_downloaded_file_path_for_current()
    #     if not file_path:
    #         return

    #     try:
    #         if os.name == 'nt':
    #             if os.path.isdir(file_path):
    #                 subprocess.Popen(['explorer', file_path])
    #             else:
    #                 subprocess.Popen(['explorer', '/select,', os.path.normpath(file_path)])
    #         else:
    #             target = file_path
    #             if not os.path.isdir(target):
    #                 target = os.path.dirname(target)
    #             QDesktopServices.openUrl(QUrl.fromLocalFile(target))
    #     except Exception as e:
    #         self._log_exception('details:show_model_in_folder', e)
