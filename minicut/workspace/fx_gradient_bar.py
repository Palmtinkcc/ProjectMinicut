"""Multi-stop colour bar for the FX node editor. Value: "pos:#rrggbb,pos:#rrggbb,...".
Click an empty place: add a colour. Drag a handle: move it. Double-click: change its colour. Right-click: remove (2 stay)."""
from ..shared.deps import *


class GradientBar(QWidget):
    changed = Signal(str)

    def __init__(self, text, pick):
        super().__init__(); self.pick = pick; self._drag = None; self.setFixedSize(160, 22); self.setCursor(Qt.PointingHandCursor)
        self.stops = []
        for item in str(text).split(","):
            pos, _, col = item.partition(":")
            try: self.stops.append([min(1.0, max(0.0, float(pos))), col])
            except ValueError: pass
        if len(self.stops) < 2: self.stops = [[0.0, "#000000"], [1.0, "#ffffff"]]

    def _x(self, pos): return 6 + pos * (self.width() - 12)
    def _pos(self, x): return round(min(1.0, max(0.0, (x - 6) / (self.width() - 12))), 3)
    def _hit(self, x): return next((s for s in self.stops if abs(self._x(s[0]) - x) <= 6), None)
    def _emit(self): self.changed.emit(",".join("%g:%s" % (p, c) for p, c in sorted(self.stops)))

    def paintEvent(self, e):
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing); g = QLinearGradient(6, 0, self.width() - 6, 0)
        for pos, col in sorted(self.stops): g.setColorAt(pos, QColor(col))
        p.setPen(Qt.NoPen); p.setBrush(g); p.drawRoundedRect(QRectF(0, 2, self.width(), 12), 4, 4)
        for pos, col in self.stops:
            p.setPen(QPen(QColor("#ffffff"), 1.4)); p.setBrush(QColor(col)); p.drawEllipse(QPointF(self._x(pos), 16), 5, 5)

    def mousePressEvent(self, e):
        x = e.position().x(); s = self._hit(x)
        if e.button() == Qt.RightButton:
            if s is not None and len(self.stops) > 2: self.stops.remove(s); self.update(); self._emit()
            return
        if s is None:
            s = [self._pos(x), min(self.stops, key=lambda t: abs(t[0] - self._pos(x)))[1]]; self.stops.append(s); self.update(); self._emit()
        self._drag = s

    def mouseMoveEvent(self, e):
        if self._drag is not None: self._drag[0] = self._pos(e.position().x()); self.update()

    def mouseReleaseEvent(self, e):
        if self._drag is not None: self._drag = None; self._emit()

    def mouseDoubleClickEvent(self, e):
        s = self._hit(e.position().x())
        if s is None: return
        self._drag = None
        def done(c): s[1] = c; self.update(); self._emit()
        self.pick(self, s[1], done)

    def contextMenuEvent(self, e): e.accept()
