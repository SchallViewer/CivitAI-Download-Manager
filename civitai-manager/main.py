import argparse
import sys
from PyQt5.QtWidgets import QApplication, QMessageBox
from main_window import MainWindow
from settings import SettingsManager, ConfigValidationError
from compatibility_manager import CompatibilityManager


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="Civitai Download Manager", allow_abbrev=False)
    parser.add_argument(
        "--new-style", action="store_true",
        help="Use the optional sidebar, portrait gallery and color-coded labels.",
    )
    return parser.parse_args(argv)


def window_class(new_style):
    if new_style:
        from new_style.window import NewStyleWindow
        return NewStyleWindow
    return MainWindow


def main(argv=None):
    args = parse_args(argv)
    app = QApplication([sys.argv[0]])
    
    # Apply dark theme
    app.setStyle("Fusion")
    
    # Validate configuration before initializing main window
    try:
        settings_manager = SettingsManager(validate_on_init=True)
        compatibility_manager = CompatibilityManager(settings_manager)
        compatibility_manager.run_all()
        settings_manager.validate_config_integrity(raise_on_error=True)
    except ConfigValidationError as e:
        QMessageBox.critical(
            None,
            "Configuration Error",
            "Error loading config file.\n\n"
            f"{str(e)}\n\n"
            "Fix config.json and restart the application."
        )
        sys.exit(1)

    # Create and show main window
    window = window_class(args.new_style)(settings_manager=settings_manager)
    window.show()
    
    # Run application
    sys.exit(app.exec_())

if __name__ == "__main__":
    main()