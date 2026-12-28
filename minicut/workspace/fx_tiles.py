"""The controls of the effect-card preview as tiles. While one is dragged the others slide out of the way and a
dashed slot shows where it will land. Tiles are placed by hand (no layout) so that they can be animated."""
from ..shared.deps import *
from .fx_layout import move

GAP = 6


class DragHandle(QLabel):
    """Bar at the top of a tile."""
    def __init__(self, dragged, dropped):
        super().__init__("\u2261"); self.dragged, self.dropped = dragged, dropped; self._press = None; self._moving = False
        self.setAlignment(Qt.AlignCenter); self.setFixedHeight(14); self.setCursor(Qt.OpenHandCursor)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton: self._press = e.globalPosition().toPoint()

    def mouseMoveEvent(self, e):
        if self._press is None: return
        pos = e.globalPosition().toPoint()
        if self._moving or (pos - self._press).manhattanLength() > 5:
            self._moving = True; self.setCursor(Qt.ClosedHandCursor); self.dragged(pos)

    def mouseReleaseEvent(self, e):
        moving = self._moving; self._press = None; self._moving = False; self.setCursor(Qt.OpenHandCursor)
        if moving: self.dropped()


class TileArea(QWidget):
    def __init__(self, tiles, rows):
        super().__init__(); self.tiles, self.rows = tiles, rows; self.start = rows; self.done = None
        self.key = None; self.ghost = None; self.rects = {}; self._anims = {}
        for t in tiles.values(): t.setParent(self)

    def place(self, animate=False):
        y = 0; self.rects = {}
        for row in self.rows:
            w = (self.width() - GAP * (len(row) - 1)) // len(row)
            h = max(self.tiles[k].sizeHint().height() for k in row)
            for i, k in enumerate(row): self.rects[k] = QRect(i * (w + GAP), y, w, h)
            y += h + GAP
        self.setMinimumHeight(max(0, y - GAP))
        for k, r in self.rects.items():
            t = self.tiles[k]; old = self._anims.pop(k, None)
            if old is not None: old.stop()
            if animate and k != self.key and t.geometry() != r:
                a = QPropertyAnimation(t, b"geometry", self); a.setDuration(160); a.setEasingCurve(QEasingCurve.OutCubic)
                a.setStartValue(t.geometry()); a.setEndValue(r); a.start(); self._anims[k] = a
            else: t.setGeometry(r)
        self.update()

    def resizeEvent(self, e): self.place()

    def drag(self, key, pos):
        if self.ghost is None:
            self.key, self.start = key, self.rows; tile = self.tiles[key]
            self.ghost = QLabel(self.window()); self.ghost.setPixmap(tile.grab()); self.ghost.adjustSize()
            self.ghost.setAttribute(Qt.WA_TransparentForMouseEvents); self.ghost.show(); self.ghost.raise_()
            fx = QGraphicsOpacityEffect(tile); fx.setOpacity(0.0); tile.setGraphicsEffect(fx)      # stays in place as the slot
        g = self.window().mapFromGlobal(pos); self.ghost.move(g.x() - self.ghost.width() // 2, g.y() - 7)
        p = self.mapFromGlobal(pos); rows = self.rows
        others = [(k, r) for k, r in self.rects.items() if k != key]
        hit = next(((k, r) for k, r in others if r.contains(p)), None)
        if hit:
            k, r = hit; fx = (p.x() - r.x()) / max(1, r.width())
            where = "left" if fx < 0.3 else "right" if fx > 0.7 else "above" if p.y() < r.center().y() else "below"
            rows = move(self.rows, key, k, where)
        elif others and p.y() > max(r.bottom() for r in self.rects.values()):
            rows = [x for x in ([k for k in r if k != key] for r in self.rows) if x] + [[key]]
        if rows != self.rows: self.rows = rows; self.place(animate=True)
        self.update()

    def drop(self):
        if self.ghost is None: return
        self.ghost.deleteLater(); self.ghost = None; self.tiles[self.key].setGraphicsEffect(None); self.key = None; self.place()
        if self.rows != self.start and self.done:
            rows = self.rows; QTimer.singleShot(0, lambda: self.done(rows))     # after the mouse event: the card is rebuilt

    def paintEvent(self, e):
        if self.key is None or self.key not in self.rects: return
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor("#22d3ee"), 2, Qt.DashLine)); p.setBrush(QColor(34, 211, 238, 35))
        p.drawRoundedRect(QRectF(self.rects[self.key]).adjusted(1, 1, -1, -1), 8, 8)
