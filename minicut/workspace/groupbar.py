"""Group Modify switch: two cards that show, with moving dots, what each mode does to the selected clips."""
import time
from ..shared.deps import *
from ..shared.theme import UI

_MODES = (
    ("offset", "ขยับเท่ากัน", "ส่วนต่างเดิมยังอยู่", "ปรับ +10 ทุกคลิปจะเพิ่มจากค่าของตัวเอง 10"),
    ("replace", "ให้เท่ากันหมด", "ใช้ค่าเดียวกัน", "ตั้งเป็น 50 ทุกคลิปจะเป็น 50"),
)
_START = (0.20, 0.55, 0.38)          # example values of three clips (0..1)


class GroupModeBar(QWidget):
    changed = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        from ..project.whatsnew import _register_fonts
        _register_fonts()
        self.count, self.mode, self._hover, self._t0, self._play = 0, "offset", None, 0.0, None
        self.setFixedHeight(150)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.TabFocus)
        self._tm = QTimer(self); self._tm.setInterval(16); self._tm.timeout.connect(self._tick)

    def set_state(self, count, mode):
        self.count = int(count)
        self.mode = mode if mode in ("offset", "replace") else "offset"
        self.update()

    def _rects(self):
        w = (self.width() - 16.0) / 2.0
        return {"offset": QRectF(4, 28, w, 94), "replace": QRectF(12 + w, 28, w, 94)}

    def _at(self, pos):
        return next((k for k, r in self._rects().items() if r.contains(pos)), None)

    def _animate(self, key):          # the diagram moves only in answer to the mouse or a key
        self._play, self._t0 = key, time.monotonic()
        self._tm.start()

    def _tick(self):
        if time.monotonic() - self._t0 > 1.1: self._tm.stop()
        self.update()

    def _choose(self, key):
        self.mode = key; self._animate(key); self.changed.emit(key)

    def mouseMoveEvent(self, e):
        key = self._at(e.position())
        if key != self._hover:
            self._hover = key
            self.setCursor(Qt.PointingHandCursor if key else Qt.ArrowCursor)
            if key: self._animate(key)
            self.update()

    def leaveEvent(self, e):
        self._hover = None; self.update()

    def mousePressEvent(self, e):
        key = self._at(e.position())
        if e.button() == Qt.LeftButton and key: self._choose(key)

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Left, Qt.Key_Right): self._choose("offset" if e.key() == Qt.Key_Left else "replace")
        else: super().keyPressEvent(e)

    def paintEvent(self, e):
        from ..project.whatsnew import _font, HEAD, BODY
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing)
        acc = QColor(UI["ui_accent"])

        def text(rect, s, px, color, bold=False, family=BODY, align=Qt.AlignHCenter):
            p.setFont(_font(family, px, QFont.Bold if bold else QFont.Normal)); p.setPen(QColor(color))
            p.drawText(rect, align | Qt.AlignVCenter, p.fontMetrics().elidedText(s, Qt.ElideRight, int(rect.width())))

        # header: stacked-clips icon + how many clips one edit reaches
        p.setPen(QPen(acc, 1.6)); p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(QRectF(10, 4, 14, 10), 2.5, 2.5); p.drawRoundedRect(QRectF(6, 9, 14, 10), 2.5, 2.5)
        text(QRectF(32, 1, self.width() - 36, 22), "แก้ครั้งเดียว มีผลกับ %d คลิป" % self.count, 13, "#f1f5ff", True, align=Qt.AlignLeft)

        for key, title, sub, _ in _MODES:
            r = self._rects()[key]; on = key == self.mode; hv = key == self._hover
            fill = QColor(acc); fill.setAlpha(34)
            p.setPen(QPen(acc if on else QColor("#3a4358" if hv else "#252c3c"), 1.8 if on else 1))
            p.setBrush(fill if on else QColor("#171c28" if hv else "#10141d"))
            p.drawRoundedRect(r, 12, 12)

            u = min(1.0, (time.monotonic() - self._t0) / 0.8) if self._play == key and self._tm.isActive() else 1.0
            u = 1.0 - (1.0 - u) ** 3
            area = QRectF(r.left() + 14, r.top() + 10, r.width() - 28, 34)
            yv = lambda v: area.bottom() - v * area.height()
            if key == "replace":
                p.setPen(QPen(QColor(acc.red(), acc.green(), acc.blue(), 110), 1, Qt.DashLine))
                p.drawLine(QPointF(area.left(), yv(0.75)), QPointF(area.right(), yv(0.75)))
            for i, v0 in enumerate(_START):
                v1 = v0 + 0.38 if key == "offset" else 0.75
                x = area.left() + area.width() * (i + 0.5) / 3.0
                a, b = QPointF(x, yv(v0)), QPointF(x, yv(v0 + (v1 - v0) * u))
                p.setPen(QPen(QColor("#56617a"), 1.5)); p.setBrush(Qt.NoBrush); p.drawEllipse(a, 3.5, 3.5)   # before
                p.setPen(QPen(QColor(acc if on else QColor("#8b96ad")), 2)); p.drawLine(a, b)
                p.setPen(Qt.NoPen); p.setBrush(acc if on else QColor("#c3cbdb")); p.drawEllipse(b, 4.5, 4.5)  # after

            text(QRectF(r.left() + 4, r.top() + 50, r.width() - 8, 22), title, 13, "#ffffff" if on else "#c3cbdb", True, HEAD)
            text(QRectF(r.left() + 4, r.top() + 71, r.width() - 8, 17), sub, 11, "#97a1b8")
            if on:                      # check badge
                c = QPointF(r.right() - 11, r.top() + 11)
                p.setPen(Qt.NoPen); p.setBrush(acc); p.drawEllipse(c, 7, 7)
                p.setPen(QPen(QColor("#071014"), 1.8)); p.drawPolyline(QPolygonF([c + QPointF(-3, 0), c + QPointF(-1, 2.5), c + QPointF(3.5, -2.5)]))

        hint = next(m[3] for m in _MODES if m[0] == (self._hover or self.mode))
        text(QRectF(4, 127, self.width() - 8, 20), hint, 11, "#97a1b8")
