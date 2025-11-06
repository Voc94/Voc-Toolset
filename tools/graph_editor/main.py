import math
import sys
import random

from PySide6.QtCore import Qt, QTimer, QPointF, QRectF
from PySide6.QtGui import (
    QFont, QPen, QBrush, QPolygonF, QPainter, QTextOption
)
from PySide6.QtWidgets import (
    QApplication, QWidget, QSplitter, QPlainTextEdit, QGraphicsView, QGraphicsScene,
    QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QButtonGroup, QRadioButton,
    QGroupBox, QFormLayout, QSpinBox, QFrame, QSlider, QGraphicsEllipseItem,
    QGraphicsTextItem, QGraphicsItem
)

# -----------------------------
# Parsing + graph utilities
# -----------------------------
def parse_edges(text: str):
    """Parse lines like '1 3', '1,3', or '1 -> 3'."""
    edges = []
    nodes = set()
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        for sep in ["->", "-", ",", ";", "\t"]:
            line = line.replace(sep, " ")
        parts = [p for p in line.split() if p]
        if len(parts) < 2:
            continue
        try:
            u = int(parts[0]); v = int(parts[1])
            edges.append((u, v))
            nodes.add(u); nodes.add(v)
        except ValueError:
            # ignore unparsable lines
            continue
    return edges, sorted(nodes)

def unique_undirected(edges):
    """Collapse (u,v) and (v,u) into one, with u<=v."""
    seen = set(); out = []
    for u, v in edges:
        a, b = (u, v) if u <= v else (v, u)
        if a != b and (a, b) not in seen:
            seen.add((a, b)); out.append((a, b))
    return out

# -----------------------------
# Graphics Items
# -----------------------------
class NodeItemHandle:
    """Holds references to connected edges so we can update them on drag."""
    def __init__(self):
        self.edges = set()

class NodeItem(QGraphicsEllipseItem):
    def __init__(self, node_id: int, radius: float, pen: QPen, brush: QBrush):
        super().__init__(-radius, -radius, 2*radius, 2*radius)
        self.setPen(pen)
        self.setBrush(brush)
        self.setFlag(QGraphicsItem.ItemIsMovable, True)
        self.setFlag(QGraphicsItem.ItemSendsGeometryChanges, True)
        self.setFlag(QGraphicsItem.ItemIsSelectable, True)
        self.setZValue(10)
        self.node_id = node_id
        self.radius = radius
        self.handle = NodeItemHandle()

        # label
        self.label = QGraphicsTextItem(str(node_id), self)
        f = QFont("Inter,Segoe UI,Arial", 10)
        self.label.setFont(f)
        self.label.setDefaultTextColor(Qt.black)
        br = self.label.boundingRect()
        self.label.setPos(-br.width()/2, -br.height()/2)
        self.label.setZValue(11)

    def itemChange(self, change, value):
        if change == QGraphicsItem.ItemPositionHasChanged:
            for edge in list(self.handle.edges):
                edge.update_geometry()
        return super().itemChange(change, value)

class EdgeItem(QGraphicsItem):
    """Edge drawn between two NodeItems, with optional arrowhead."""
    def __init__(self, src: NodeItem, dst: NodeItem, pen: QPen, directed: bool, node_radius: float):
        super().__init__()
        self.src = src
        self.dst = dst
        self.pen = pen
        self.directed = directed
        self.node_radius = node_radius
        self.setZValue(5)

        # register with nodes
        self.src.handle.edges.add(self)
        self.dst.handle.edges.add(self)

    def boundingRect(self):
        # Work in this item's local coordinates.
        p1 = self.mapFromScene(self.src.scenePos())
        p2 = self.mapFromScene(self.dst.scenePos())
        pad = 20.0
        rect = QRectF(p1, p2).normalized().adjusted(-pad, -pad, pad, pad)
        return rect

    def paint(self, painter, option, widget=None):
        painter.setRenderHint(QPainter.Antialiasing, True)

        # Local-space endpoints
        A = self.mapFromScene(self.src.scenePos())
        B = self.mapFromScene(self.dst.scenePos())
        if A == B:
            return

        # Draw line
        painter.setPen(self.pen)
        A2, B2 = self._shrink_to_circle_edge(A, B, self.node_radius)
        painter.drawLine(A2, B2)

        # Arrowhead
        if self.directed:
            # Force visible arrowhead (explicit pen/brush)
            arrow_pen = QPen(Qt.black, max(1.2, self.pen.widthF()))
            painter.setPen(arrow_pen)
            painter.setBrush(QBrush(Qt.black))
            self._draw_arrowhead(painter, A2, B2)

    def _shrink_to_circle_edge(self, a: QPointF, b: QPointF, r: float):
        vx, vy = b.x()-a.x(), b.y()-a.y()
        d = math.hypot(vx, vy)
        if d == 0: return a, b
        ux, uy = vx/d, vy/d
        a2 = QPointF(a.x()+ux*r, a.y()+uy*r)
        b2 = QPointF(b.x()-ux*r, b.y()-uy*r)
        return a2, b2

    def _draw_arrowhead(self, painter, A: QPointF, B: QPointF):
        vx, vy = B.x()-A.x(), B.y()-A.y()
        L = math.hypot(vx, vy) or 1.0
        ux, uy = vx/L, vy/L
        size = max(8.0, self.node_radius*0.8)
        angle = math.radians(28)
        left = QPointF(
            B.x() - ux*size + (-uy)*size*math.tan(angle),
            B.y() - uy*size + ( ux)*size*math.tan(angle),
        )
        right = QPointF(
            B.x() - ux*size - (-uy)*size*math.tan(angle),
            B.y() - uy*size - ( ux)*size*math.tan(angle),
        )
        painter.drawPolygon(QPolygonF([B, left, right]))

    def update_geometry(self):
        self.prepareGeometryChange()
        self.update()

# -----------------------------
# Graphics view
# -----------------------------
class GraphView(QGraphicsView):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setRenderHint(QPainter.Antialiasing, True)
        self.setFrameShape(QFrame.NoFrame)
        self.scene = QGraphicsScene(self)
        self.setScene(self.scene)

        # styling
        self.node_radius = 18
        self.node_pen = QPen(Qt.black, 1.5)
        self.node_brush = QBrush(Qt.white)
        self.edge_pen = QPen(Qt.black, 1.2)

        # data
        self.node_items = {}  # id -> NodeItem
        self.edge_items = set()
        self.directed = True
        self.spawn_seed = 42  # tweak from UI

    def clear_all(self):
        self.scene.clear()
        self.node_items.clear()
        self.edge_items.clear()

    def ensure_nodes(self, node_ids):
        # remove nodes that no longer exist
        for nid in list(self.node_items.keys()):
            if nid not in node_ids:
                item = self.node_items.pop(nid)
                for edge in list(item.handle.edges):
                    self.scene.removeItem(edge)
                    self.edge_items.discard(edge)
                self.scene.removeItem(item)

        # add new nodes with deterministic jittered spawn
        W, H = max(1, self.viewport().width()), max(1, self.viewport().height())
        cx, cy = W/2, H/2
        base_radius = max(60, min(W, H)*0.35)

        for i, nid in enumerate(node_ids):
            if nid in self.node_items:
                continue

            # deterministic jitter: seed + node_id
            rng = random.Random((self.spawn_seed << 16) ^ nid)
            angle = 2*math.pi * (i / max(1, len(node_ids))) - math.pi/2
            angle += rng.uniform(-0.20, 0.20)                 # ± ~11.5°
            r = base_radius * (1.0 + rng.uniform(-0.12, 0.12))  # ±12%
            x = cx + r * math.cos(angle)
            y = cy + r * math.sin(angle)

            node = NodeItem(nid, self.node_radius, self.node_pen, self.node_brush)
            node.setPos(x, y)
            node.setZValue(10)
            self.scene.addItem(node)
            self.node_items[nid] = node

    def rebuild_edges(self, edges):
        # remove existing edges
        for e in list(self.edge_items):
            self.scene.removeItem(e)
        self.edge_items.clear()

        pairs = edges if self.directed else unique_undirected(edges)
        for u, v in pairs:
            if u == v:
                continue
            if u not in self.node_items or v not in self.node_items:
                continue
            e = EdgeItem(self.node_items[u], self.node_items[v], self.edge_pen, self.directed, self.node_radius)
            self.scene.addItem(e)
            self.edge_items.add(e)

    def redraw(self, edges, nodes, directed):
        self.directed = directed
        self.ensure_nodes(nodes)
        # keep node positions; only rebuild edges
        self.rebuild_edges(edges)
        # refresh
        self.scene.update()

# -----------------------------
# Main window
# -----------------------------
class MainWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Graph Editor (PySide6)")
        self.resize(640, 480)

        splitter = QSplitter(self)
        splitter.setHandleWidth(6)

        # Left panel
        self.left_panel = QWidget()
        left_layout = QVBoxLayout(self.left_panel)
        left_layout.setContentsMargins(12, 12, 12, 12)
        left_layout.setSpacing(10)

        title = QLabel("Edges (one per line)")
        title.setStyleSheet("font-weight: 600;")
        subtitle = QLabel('Format examples: "1 3", "1 -> 3", or "1,3"')
        subtitle.setStyleSheet("color: #555; font-size: 11px;")

        self.editor = QPlainTextEdit()
        self.editor.setPlaceholderText("e.g.\n1 2\n2 3\n3 1\n4 2")
        self.editor.setWordWrapMode(QTextOption.NoWrap)
        self.editor.setTabChangesFocus(True)
        font = QFont("JetBrains Mono,Consolas,Monaco,Courier New,monospace")
        font.setPointSize(10)
        self.editor.setFont(font)
        self.editor.setStyleSheet(
            "QPlainTextEdit { border: 1px solid #CCC; border-radius: 8px; padding: 8px; "
            "background: #ffffff; color: #111; }"
        )
        self.editor.setPlainText("1 2\n2 3\n3 1\n4 2")

        # Settings
        settings = QGroupBox("Settings")
        form = QFormLayout(settings)

        self.btn_directed = QRadioButton("Directed")
        self.btn_undirected = QRadioButton("Undirected")
        self.btn_directed.setChecked(True)
        mode_group = QButtonGroup(self)
        mode_group.addButton(self.btn_directed)
        mode_group.addButton(self.btn_undirected)
        mode_row = QWidget()
        mode_row_layout = QHBoxLayout(mode_row)
        mode_row_layout.setContentsMargins(0, 0, 0, 0)
        mode_row_layout.addWidget(self.btn_directed)
        mode_row_layout.addWidget(self.btn_undirected)
        mode_row_layout.addStretch()
        form.addRow(QLabel("Graph type:"), mode_row)

        self.node_size_spin = QSpinBox()
        self.node_size_spin.setRange(8, 60)
        self.node_size_spin.setValue(18)
        form.addRow(QLabel("Node radius:"), self.node_size_spin)

        self.seed_slider = QSlider(Qt.Horizontal)
        self.seed_slider.setRange(0, 9999)
        self.seed_slider.setValue(42)
        form.addRow(QLabel("Spawn seed:"), self.seed_slider)

        # Buttons
        btn_row = QWidget()
        btn_layout = QHBoxLayout(btn_row)
        btn_layout.setContentsMargins(0, 0, 0, 0)
        self.btn_clear = QPushButton("Clear")
        btn_layout.addWidget(self.btn_clear)
        btn_layout.addStretch()

        left_layout.addWidget(title)
        left_layout.addWidget(subtitle)
        left_layout.addWidget(self.editor, 1)
        left_layout.addWidget(settings)
        left_layout.addWidget(btn_row)

        # Right panel (graphics)
        self.view = GraphView()

        splitter.addWidget(self.left_panel)
        splitter.addWidget(self.view)
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([260, 380])

        main = QVBoxLayout(self)
        main.setContentsMargins(0, 0, 0, 0)
        main.addWidget(splitter)

        # Signals — live render; keep positions when possible
        self.editor.textChanged.connect(self.render_graph)
        self.btn_directed.toggled.connect(self.render_graph)
        self.node_size_spin.valueChanged.connect(self.update_node_size)
        self.btn_clear.clicked.connect(self.clear_edges)
        self.seed_slider.valueChanged.connect(self.update_seed)

        # Debounce typing
        self._debounce = QTimer(self)
        self._debounce.setSingleShot(True)
        self._debounce.setInterval(120)
        self._debounce.timeout.connect(self._render_now)

        QTimer.singleShot(0, self.render_graph)

    # --- UI handlers ---
    def update_node_size(self, val):
        self.view.node_radius = val
        # update radius on existing nodes
        for node in self.view.node_items.values():
            node.prepareGeometryChange()
            node.setRect(-val, -val, 2*val, 2*val)
            node.radius = val
            br = node.label.boundingRect()
            node.label.setPos(-br.width()/2, -br.height()/2)
        # update edge radius reference
        for e in self.view.edge_items:
            e.node_radius = val
            e.update_geometry()
        self.render_graph()

    def update_seed(self, val):
        self.view.spawn_seed = val
        # Force re-spawn positions for current nodes:
        existing_ids = sorted(self.view.node_items.keys())
        for nid in existing_ids:
            item = self.view.node_items.pop(nid)
            for e in list(item.handle.edges):
                self.view.scene.removeItem(e)
                self.view.edge_items.discard(e)
            self.view.scene.removeItem(item)
        self.render_graph()

    def clear_edges(self):
        self.editor.clear()

    def render_graph(self):
        self._debounce.start()

    def _render_now(self):
        edges, nodes = parse_edges(self.editor.toPlainText())
        directed = self.btn_directed.isChecked()
        self.view.redraw(edges, nodes, directed)

# -----------------------------
# Entrypoint
# -----------------------------
def main():
    app = QApplication(sys.argv)
    w = MainWindow()
    w.show()
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
