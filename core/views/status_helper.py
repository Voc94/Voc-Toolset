# core/views/status_helper.py
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QStatusBar, QLabel

class StatusHelper:
    """
    Color-coded status pill displayed inside a QStatusBar.
    Usage: status.show("text", kind="success", ms=4000)
    kinds: "info", "success", "warn", "error"
    """
    def __init__(self, bar: QStatusBar):
        self.bar = bar
        self.label = QLabel("")
        self.label.setObjectName("statusPill")
        self.label.setVisible(False)
        self.bar.addPermanentWidget(self.label, 1)

        self._clear_timer = QTimer()
        self._clear_timer.setSingleShot(True)
        self._clear_timer.timeout.connect(self.clear)

    def show(self, text: str, kind: str = "info", ms: int = 4000):
        self.label.setText(text)
        self.label.setStyleSheet(self._style_for(kind))
        self.label.setVisible(True)
        self._clear_timer.stop()
        if ms > 0:
            self._clear_timer.start(ms)

    def clear(self):
        self.label.clear()
        self.label.setVisible(False)

    def _style_for(self, kind: str) -> str:
        # background, accent border
        colors = {
            "info":    ("#2B2F36", "#70ADFF"),
            "success": ("#24322A", "#4CD964"),
            "warn":    ("#332D1F", "#FFC04D"),
            "error":   ("#3A2528", "#FF5A5F"),
        }
        bg, accent = colors.get(kind, colors["info"])
        return f"""
        QLabel#statusPill {{
            background: {bg};
            color: #ECECEE;
            border: 1px solid {accent};
            border-radius: 10px;
            padding: 6px 10px;
            font-weight: 500;
        }}
        """
