# search_mixin.py
from PyQt5.QtWidgets import QMessageBox


class SearchMixin:
    def on_model_card_clicked(self, model_data):
        self.show_model_details(model_data)

    def load_popular_models(self):
        self.show_search_panel()

        sort_signals_blocked = self.sort_combo.blockSignals(True)
        period_signals_blocked = self.period_combo.blockSignals(True)
        try:
            self.sort_combo.setCurrentIndex(self.sort_combo.findData("Most Downloaded"))
            self.period_combo.setCurrentIndex(self.period_combo.findData("Week"))
        finally:
            self.sort_combo.blockSignals(sort_signals_blocked)
            self.period_combo.blockSignals(period_signals_blocked)

        self.search_models()

    def load_model_by_id(self):
        model_id = self.model_id_input.text().strip() if hasattr(self, 'model_id_input') else ''
        if not model_id:
            return
        try:
            mid = int(model_id) if model_id.isdigit() else model_id
            model_data = self.api.get_model_details(mid)
            if model_data and isinstance(model_data, dict) and model_data.get('id'):
                self.show_model_details(model_data)
            else:
                self.right_panel.setCurrentIndex(0)
                self.model_name.setText(f"No model found using ID {model_id}")
                self.model_creator.setText("")
                self.downloads_count.setText("0")
                self.ratings_count.setText("0")
                self.description.clear()
                self.version_list.clear()
                self.trigger_words.clear()
                self.model_image.clear()
        except Exception as e:
            print(f"Error fetching model by id {model_id}:", e)
            self.right_panel.setCurrentIndex(0)
            if getattr(getattr(e, "response", None), "status_code", None) == 401:
                self.model_name.setText(str(e))
            else:
                self.model_name.setText(f"No model found using ID {model_id}")
            self.model_creator.setText("")
            self.downloads_count.setText("0")
            self.ratings_count.setText("0")
            self.description.clear()
            self.version_list.clear()
            self.trigger_words.clear()
            self.model_image.clear()

    def search_models(self):
        try:
            self.search_manager.search_models()
            self.right_panel.setCurrentIndex(0)
        except Exception as e:
            print(f"Error in search_models: {e}")
            self.status_bar.showMessage(f"Search error: {e}")

    def check_scroll(self, value):
        try:
            self.search_manager.load_more_models_if_needed()
        except Exception as e:
            print(f"Error in scroll check: {e}")

    def load_more_models(self):
        try:
            self.search_manager.load_models()
        except Exception as e:
            print(f"Error loading more models: {e}")
            self.status_bar.showMessage(f"Error loading more models: {e}")

    def add_models_to_grid(self, models):
        for model in models:
            card = self.model_card_class(model)
            card.clicked.connect(lambda checked, m=model: self.show_model_details(m))
            self.model_cards.append(card)

            image_url = self._extract_image_url(model)
            if image_url:
                self.load_model_image(card, image_url)

        self.relayout_model_cards()

    def clear_model_grid(self):
        try:
            self.search_manager.clear_model_grid()
        except Exception as e:
            print(f"Error clearing model grid: {e}")
