# core/views/script_tile.py
import hashlib
from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QIcon, QPixmap, QPainter, QFont, QColor, QCursor
from PySide6.QtWidgets import QToolButton
from core.model.ScriptEntry import ScriptEntry


class ScriptTile(QToolButton):
    """
    White tile (modern bright card) with icon or auto letter icon.
    Best for dark PNGs and high contrast.
    """
    def __init__(self, entry: ScriptEntry, *, font_px: int,
                 min_w: int = 160, min_h: int = 160, parent=None):
        super().__init__(parent)
        self.entry = entry

        self.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
        self.setText(entry.name or entry.id)
        self.setIcon(self._load_icon_for(entry))
        self.setIconSize(QSize(84, 84))
        self.setCursor(QCursor(Qt.PointingHandCursor))

        self.setMinimumSize(min_w, min_h)
        self.setStyleSheet(self._tile_stylesheet(font_px))

    # -------------------------------------------------------------------------
    # White card style
    # -------------------------------------------------------------------------
    def _tile_stylesheet(self, font_px: int) -> str:
        return f"""
        QToolButton {{
            background-color: #F0F0F0;              
            border: 1px solid rgba(0,0,0,0.12);     /* subtle border */
            border-radius: 14px;
            padding: 10px 8px 12px 8px;

            /* Dark text for readability */
            color: #1D1D1F;
            font-size: {max(12, font_px)}px;
            font-weight: 500;

            transition: all 100ms ease-in-out;
        }}
        QToolButton:hover {{
            background-color: #F5F5F5;              /* soft gray hover */
            border-color: rgba(0,0,0,0.25);
        }}
        QToolButton:pressed {{
            background-color: #EDEDED;              /* pressed state */
        }}
        """

    # -------------------------------------------------------------------------
    # Icon logic
    # -------------------------------------------------------------------------
    def _load_icon_for(self, entry: ScriptEntry) -> QIcon:
        try:
            if entry.icon is not None and entry.icon.exists():
                return QIcon(str(entry.icon))
        except Exception:
            pass

        # fallback letter icon
        label = (entry.name or entry.id or "?").strip()
        first = (label[0] if label else "?").upper()
        color = self._color_from_text(label)
        return self._letter_square_icon(first, color)

    def _letter_square_icon(self, letter: str, color: QColor) -> QIcon:
        size = 96
        pm = QPixmap(size, size)
        pm.fill(Qt.transparent)

        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing, True)

        p.fillRect(0, 0, size, size, color)

        font = QFont()
        font.setBold(True)
        font.setPointSize(int(size * 0.50))
        p.setFont(font)
        p.setPen(QColor(255, 255, 255))

        metrics = p.fontMetrics()
        tw = metrics.horizontalAdvance(letter)
        th = metrics.ascent()
        x = (size - tw) // 2
        y = (size + th) // 2 - 4
        p.drawText(x, y, letter)
        p.end()

        return QIcon(pm)

    # Pastel-ish color based on text hash
    def _color_from_text(self, text: str) -> QColor:
        h = int(hashlib.sha1(text.encode("utf-8", errors="ignore")).hexdigest(), 16)
        hue = h % 360
        sat = 90
        val = 240
        return QColor.fromHsv(hue, sat, val)
