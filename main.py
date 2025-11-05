# main.py (project root)
import sys
from pathlib import Path
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QIcon

from core.settings.theme_manager import ThemeManager
from core.settings.config import Config
from core.views.main_window import MainWindow
from core.services.discovery import discover_scripts

def main():
    app = QApplication(sys.argv)
    cfg = Config()

    if cfg.icon_path and cfg.icon_path.exists():
        app.setWindowIcon(QIcon(str(cfg.icon_path)))

    ThemeManager().apply(app, cfg.theme)

    project_root = Path(__file__).resolve().parent
    scripts_dir = project_root / "tools"
    scripts = discover_scripts(scripts_dir)

    window = MainWindow(cfg, scripts)
    window.show()

    print(f"Discovered {len(scripts)} scripts in {scripts_dir}.")
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
