# core/views/main_window.py
from typing import List

from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon, QAction, QPixmap, QPainter, QColor
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QScrollArea, QLineEdit,
    QHBoxLayout, QFrame
)

from core.model.ScriptEntry import ScriptEntry
from core.views.grid_view import GridView
from core.services.launcher import Launcher
from core.views.status_helper import StatusHelper


class MainWindow(QMainWindow):
    def __init__(self, config, scripts: List[ScriptEntry]):
        super().__init__()
        self.config = config
        self.scripts = scripts

        # Window title + icon (ToolSet name only in title)
        if getattr(self.config, "icon_path", None):
            self.setWindowIcon(QIcon(str(self.config.icon_path)))
        self.setWindowTitle(self.config.app_name)
        self.resize(config.window_width, config.window_height)

        # Status bar + helper (readable, color-coded)
        bar = self.statusBar() or self.setStatusBar(self.statusBar())
        self.status = StatusHelper(self.statusBar())

        # Launcher with rich messages
        self.launcher = Launcher(self)
        self.launcher.started.connect(lambda e: self.status.show(f"Starting {e.name}…", "info", 2500))
        self.launcher.finished.connect(self._on_proc_finished)
        self.launcher.error.connect(lambda e, msg: self.status.show(f"{e.name}: {msg}", "error", 6000))

        # Root layout
        root = QWidget(self)
        root_v = QVBoxLayout(root)
        root_v.setContentsMargins(16, 16, 16, 16)
        root_v.setSpacing(12)

        # Centered search bar (no title, no reload)
        bar_layout = QHBoxLayout()
        bar_layout.setContentsMargins(0, 0, 0, 0)
        bar_layout.addStretch(1)

        self.search = self._make_search_field()
        self.search.setFixedWidth(420)
        self.search.textChanged.connect(self._on_search_changed)
        bar_layout.addWidget(self.search)

        bar_layout.addStretch(1)
        root_v.addLayout(bar_layout)

        # Scroll area with centered 4-column grid
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)

        self.grid = GridView(font_px=self.config.font_size)  # fixed 4 columns, fixed width
        self.grid.set_on_launch(self.launcher.run)
        self.grid.set_entries(self.scripts)

        # Center the grid horizontally
        wrapper = QWidget()
        hbox = QHBoxLayout(wrapper)
        hbox.setContentsMargins(0, 0, 0, 0)
        hbox.setSpacing(0)
        hbox.addStretch(1)
        hbox.addWidget(self.grid, 0, Qt.AlignTop)
        hbox.addStretch(1)

        self.scroll.setWidget(wrapper)
        root_v.addWidget(self.scroll)

        self.setCentralWidget(root)

    # -------------------- search bar --------------------

    def _make_search_field(self) -> QLineEdit:
        line = QLineEdit()
        line.setPlaceholderText("Search scripts…")
        line.setClearButtonEnabled(True)

        act = QAction(self)
        act.setIcon(QIcon(self._magnifier_pixmap()))
        line.addAction(act, QLineEdit.LeadingPosition)
        return line

    def _magnifier_pixmap(self):
        size = 14
        pm = QPixmap(size, size)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setPen(QColor(150, 155, 165))
        p.drawEllipse(1, 1, 10, 10)
        p.drawLine(9, 9, 13, 13)
        p.end()
        return pm

    # -------------------- events & handlers --------------------

    def _on_search_changed(self, text: str):
        self.grid.filter(text)

    def _on_proc_finished(self, entry: ScriptEntry, code: int, _status):
        if code == 0:
            self.status.show(f"{entry.name} completed successfully", "success", 3000)
        else:
            # Show concise failure; keep negative Windows codes visible for debugging
            self.status.show(f"{entry.name} failed (exit {code})", "error", 7000)
