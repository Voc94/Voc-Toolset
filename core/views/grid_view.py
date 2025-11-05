# core/views/grid_view.py
from typing import List, Iterable
from PySide6.QtCore import Qt, QSize
from PySide6.QtWidgets import QWidget, QGridLayout, QLabel, QSizePolicy
from core.model.ScriptEntry import ScriptEntry
from core.views.script_tile import ScriptTile

# Tight grid constants
_COLS = 4                # always exactly 4 columns
_SPACING = 6             # minimal gap between tiles
_MARGINS = 8             # minimal outer margins
_TILE_W = 160            # tile width used to compute fixed grid width
_TILE_H = 160            # tile height hint


class GridView(QWidget):
    """
    Fixed 4-column compact grid. The widget width is fixed to exactly fit
    4 tiles with minimal spacing, so tiles are always packed next to each other.
    """
    def __init__(self, *, font_px: int, parent=None):
        super().__init__(parent)
        self._font_px = font_px
        self._layout = QGridLayout(self)
        self._layout.setSpacing(_SPACING)
        self._layout.setContentsMargins(_MARGINS, _MARGINS, _MARGINS, _MARGINS)
        self._all: List[ScriptEntry] = []
        self._filtered: List[ScriptEntry] = []
        self._on_launch = None

        # Keep the grid compact: do not expand horizontally with the scroll area
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Expanding)
        self._update_fixed_width()

    # Public API --------------------------------------------------------------

    def set_on_launch(self, fn):
        """fn(entry: ScriptEntry) -> None"""
        self._on_launch = fn

    def set_entries(self, entries: Iterable[ScriptEntry]):
        self._all = list(entries)
        self._filtered = list(entries)
        self._rebuild()

    def filter(self, text: str):
        q = (text or "").strip().lower()
        if not q:
            self._filtered = list(self._all)
        else:
            self._filtered = [
                e for e in self._all
                if q in (e.name or "").lower() or q in e.id.lower()
            ]
        self._rebuild()

    # Internals ---------------------------------------------------------------

    def _update_fixed_width(self):
        total_w = (2 * _MARGINS) + (_COLS * _TILE_W) + ((_COLS - 1) * _SPACING)
        self.setFixedWidth(total_w)

    def _clear(self):
        while self._layout.count():
            it = self._layout.takeAt(0)
            w = it.widget()
            if w:
                w.setParent(None)
                w.deleteLater()

    def _rebuild(self):
        self._clear()
        self._update_fixed_width()

        if not self._filtered:
            lab = QLabel("No matching scripts")
            lab.setAlignment(Qt.AlignCenter)
            self._layout.addWidget(lab, 0, 0, 1, _COLS)  # span full width
            return

        for i, entry in enumerate(self._filtered):
            tile = ScriptTile(entry, font_px=self._font_px,
                              min_w=_TILE_W, min_h=_TILE_H)
            if self._on_launch:
                tile.clicked.connect(lambda _, e=entry: self._on_launch(e))
            r, c = divmod(i, _COLS)
            self._layout.addWidget(tile, r, c, Qt.AlignTop)

    def sizeHint(self) -> QSize:
        # Height hint enough for a few rows; width is fixed via _update_fixed_width()
        rows = max(1, (len(self._filtered) + _COLS - 1) // _COLS)
        h = (2 * _MARGINS) + (rows * _TILE_H) + ((rows - 1) * _SPACING)
        return QSize(self.width(), h)
