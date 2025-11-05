# core/settings/theme_manager.py
from PySide6.QtWidgets import QApplication, QStyleFactory
from PySide6.QtGui import QPalette, QColor

class ThemeManager:
    """
    Applies a polished dark theme and a global stylesheet
    so widgets (search bar, tiles, scrollbars) look modern.
    """

    def apply(self, app: QApplication, theme: str = "dark"):
        # use Fusion for consistent cross-platform rendering
        QApplication.setStyle(QStyleFactory.create("Fusion"))

        if theme == "dark":
            self._apply_dark_palette(app)
            app.setStyleSheet(self._dark_stylesheet())
        else:
            # you can add a light theme later
            self._apply_dark_palette(app)  # fallback
            app.setStyleSheet(self._dark_stylesheet())

    # ---- internals ---------------------------------------------------------

    def _apply_dark_palette(self, app: QApplication):
        acc = QColor(112, 173, 255)        # accent (blue)
        bg  = QColor(26, 28, 34)           # window background
        alt = QColor(36, 39, 46)           # cards / panels
        base= QColor(30, 32, 38)           # input bg
        txt = QColor(235, 235, 238)        # primary text
        mut = QColor(180, 180, 186)        # secondary text

        pal = QPalette()
        pal.setColor(QPalette.Window, bg)
        pal.setColor(QPalette.WindowText, txt)
        pal.setColor(QPalette.Base, base)
        pal.setColor(QPalette.AlternateBase, alt)
        pal.setColor(QPalette.ToolTipBase, alt)
        pal.setColor(QPalette.ToolTipText, txt)
        pal.setColor(QPalette.Text, txt)
        pal.setColor(QPalette.Button, alt)
        pal.setColor(QPalette.ButtonText, txt)
        pal.setColor(QPalette.BrightText, QColor(255, 80, 80))
        pal.setColor(QPalette.Link, acc)
        pal.setColor(QPalette.Highlight, acc)
        pal.setColor(QPalette.HighlightedText, QColor(0, 0, 0))
        app.setPalette(pal)

    def _dark_stylesheet(self) -> str:
        # Global polish: rounded inputs, nicer scrollbars, subtle panels.
        return """
        /* base font & label */
        * { font-family: Segoe UI, Roboto, "SF Pro Text", Arial; }
        QLabel { color: #ECECEE; }

        /* search line edit */
        QLineEdit {
            background: #1F2128;
            color: #ECECEE;
            border: 1px solid #3B3F48;
            border-radius: 10px;
            padding: 8px 12px;
            selection-background-color: #70ADFF;
            selection-color: black;
        }
        QLineEdit:focus {
            border-color: #70ADFF;
            background: #20232B;
        }
        QLineEdit:hover { border-color: #565B66; }

        /* buttons (basic) */
        QPushButton {
            background: #2A2E36;
            border: 1px solid #3B3F48;
            border-radius: 10px;
            color: #ECECEE;
            padding: 8px 14px;
        }
        QPushButton:hover { background: #323743; border-color: #5B6270; }
        QPushButton:pressed { background: #383E4C; }

        /* scroll area background */
        QScrollArea { background: transparent; border: none; }
        QScrollArea > QWidget > QWidget { background: transparent; }

        /* scrollbars */
        QScrollBar:vertical, QScrollBar:horizontal {
            background: transparent;
            margin: 4px;
            border: none;
        }
        QScrollBar:vertical { width: 10px; }
        QScrollBar:horizontal { height: 10px; }

        QScrollBar::handle {
            background: #3A3F49;
            border-radius: 5px;
            min-height: 30px;
            min-width: 30px;
        }
        QScrollBar::handle:hover { background: #4A5160; }
        QScrollBar::add-line, QScrollBar::sub-line { height: 0; width: 0; }
        """
