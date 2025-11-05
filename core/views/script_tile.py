# core/views/script_tile.py
import hashlib
from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QIcon, QPixmap, QPainter, QFont, QColor, QCursor
from PySide6.QtWidgets import QToolButton
from core.model.ScriptEntry import ScriptEntry


class ScriptTile(QToolButton):
    """
    Square icon tile: if no PNG icon is provided, render the first letter (UPPERCASE)
    on a colored square. Minimal padding and tight sizing.
    """
    def __init__(self, entry: ScriptEntry, *, font_px: int, min_w: int = 160, min_h: int = 160, parent=None):
        super().__init__(parent)
        self.entry = entry

        self.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
        self.setText(entry.name or entry.id)
        self.setIcon(self._load_icon_for(entry))
        self.setIconSize(QSize(80, 80))  # square icon
        self.setCursor(QCursor(Qt.PointingHandCursor))

        # Minimal padding, tight tile
        self.setMinimumSize(min_w, min_h)
        self.setStyleSheet(self._tile_stylesheet(font_px))

    # Styles ------------------------------------------------------------------

    def _tile_stylesheet(self, font_px: int) -> str:
        return f"""
        QToolButton {{
            background: rgba(255,255,255,0.03);
            border: 1px solid rgba(255,255,255,0.08);
            border-radius: 10px;
            padding: 8px 6px 10px 6px;   /* minimal padding */
            color: #ECECEE;
            font-size: {max(11, font_px)}px;
        }}
        QToolButton:hover {{ background: rgba(255,255,255,0.08); border-color: rgba(255,255,255,0.18); }}
        QToolButton:pressed {{ background: rgba(255,255,255,0.12); }}
        """

    # Icon logic --------------------------------------------------------------

    def _load_icon_for(self, entry: ScriptEntry) -> QIcon:
        try:
            if entry.icon is not None and entry.icon.exists():
                return QIcon(str(entry.icon))
        except Exception:
            pass

        label = (entry.name or entry.id or "?").strip()
        first = ((label[0] if label else "?")).upper()
        color = self._color_from_text(label)
        return self._letter_square_icon(first, color)

    def _letter_square_icon(self, letter: str, color: QColor) -> QIcon:
        size = 96
        pm = QPixmap(size, size)
        pm.fill(Qt.transparent)

        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing, True)

        # square background
        p.fillRect(0, 0, size, size, color)

        # centered letter
        font = QFont()
        font.setBold(True)
        font.setPointSize(int(size * 0.48))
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

    def _color_from_text(self, text: str) -> QColor:
        h = int(hashlib.sha1(text.encode("utf-8", errors="ignore")).hexdigest(), 16)
        hue = h % 360
        sat = 150
        val = 210
        return QColor.fromHsv(hue, sat, val)
