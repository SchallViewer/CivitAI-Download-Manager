from PyQt5.QtWidgets import QCheckBox, QDialog, QVBoxLayout

from diagnostics_options import DEBUG_CHECKS, is_debug_enabled, save_debug_option


class DebugOptionsDialog(QDialog):
    def __init__(self, settings_manager, parent=None):
        super().__init__(parent)
        self.settings_manager = settings_manager
        self.setWindowTitle("Debugging")
        self.setMinimumWidth(360)

        layout = QVBoxLayout(self)
        self.checkboxes = {}
        for key, label, description in DEBUG_CHECKS:
            checkbox = QCheckBox(label, self)
            checkbox.setToolTip(description)
            checkbox.setChecked(is_debug_enabled(key))
            checkbox.toggled.connect(
                lambda enabled, option=key: save_debug_option(
                    self.settings_manager, option, enabled
                )
            )
            layout.addWidget(checkbox)
            self.checkboxes[key] = checkbox
