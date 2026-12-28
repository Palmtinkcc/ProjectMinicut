"""Area picker for the FX node editor. Box = centre (cx, cy) + size (w, h), all as 0..1 of the picture.
Custom points are 0..1 inside that box, so moving / resizing the box carries the shape with it."""
import math
from ..shared.deps import *
from ..shared.ui import NumberField

DEF_POINTS = "0.5,0;1,0.4;0.8,1;0.2,1;0,0.4"
_SNAPS = (0.0, 1 / 3, 0.5, 2 / 3, 1.0)


def parse_points(text):
    try: pts = [[float(a) for a in s.split(",")][:2] for s in str(text).split(";")]
    except ValueError: pts = []
    return pts if len(pts) >= 3 and all(len(q) == 2 for q in pts) else parse_points(DEF_POINTS)


class AreaCanvas(QWidget):
    changed = Signal()
    released = Signal()

    def __init__(self, state, img, width, full):
        super().__init__(); self.s, self.img, self.full = state, img, full; self.lock = False; self._drag = None; self._guides = []
        ar = img.height() / img.width() if img is not None else 9 / 16
        self.setFixedSize(width, round(width * ar)); self.setMouseTracking(True)

    def rect_px(self):
        s, W, H = self.s, self.width(), self.height()
        return QRectF((s["cx"] - s["w"] / 2) * W, (s["cy"] - s["h"] / 2) * H, s["w"] * W, s["h"] * H)

    def _pt(self, q):
        r = self.rect_px(); return QPointF(r.x() + q[0] * r.width(), r.y() + q[1] * r.height())

    def _handles(self):
        r = self.rect_px()
        return [((dx, dy), QPointF(r.center().x() + dx * r.width() / 2, r.center().y() + dy * r.height() / 2))
                for dx in (-1, 0, 1) for dy in (-1, 0, 1) if dx or dy]

    def _path(self):
        path = QPainterPath(); shape = self.s["shape"]
        if shape == "circle": path.addEllipse(self.rect_px())
        elif shape == "rect": path.addRect(self.rect_px())
        else:
            q = parse_points(self.s["points"]) if shape == "custom" else [[0.5, 0], [1, 1], [0, 1]]
            path.addPolygon(QPolygonF([self._pt(x) for x in q])); path.closeSubpath()
        return path

    def paintEvent(self, e):
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing)
        if self.img is not None: p.drawImage(QRectF(self.rect()), self.img)
        else: p.fillRect(self.rect(), QColor("#08142b"))
        p.setPen(QPen(QColor(255, 255, 255, 40), 1, Qt.DashLine))
        p.drawLine(0, self.height() // 2, self.width(), self.height() // 2); p.drawLine(self.width() // 2, 0, self.width() // 2, self.height())
        p.setPen(QPen(QColor("#5b9dff"), 2)); p.setBrush(QColor(60, 130, 255, 60)); p.drawPath(self._path())
        p.setPen(QPen(QColor("#ffd92c"), 1))
        for axis, v in self._guides:
            if axis == 0: p.drawLine(QPointF(v * self.width(), 0), QPointF(v * self.width(), self.height()))
            else: p.drawLine(QPointF(0, v * self.height()), QPointF(self.width(), v * self.height()))
        if not self.full: return
        p.setPen(QPen(QColor("#5b9dff"), 1, Qt.DashLine)); p.setBrush(Qt.NoBrush); p.drawRect(self.rect_px())
        p.setPen(Qt.NoPen); p.setBrush(QColor("#ffffff"))
        for _k, q in self._handles(): p.drawRect(QRectF(q.x() - 4, q.y() - 4, 8, 8))
        if self.s["shape"] == "custom":
            p.setBrush(QColor("#ffd92c"))
            for x in parse_points(self.s["points"]): p.drawEllipse(self._pt(x), 5, 5)

    def _near(self, a, b): return math.hypot(a.x() - b.x(), a.y() - b.y()) <= 8

    def _snap(self, axis, values, free):
        """Offset that puts the closest of `values` (0..1) on a guide, within 8 px."""
        if free: return 0.0
        size = self.width() if axis == 0 else self.height()
        d, t = min(((t - v, t) for v in values for t in _SNAPS), key=lambda x: abs(x[0]))
        if abs(d) * size > 8: return 0.0
        self._guides.append((axis, t)); return d

    def mousePressEvent(self, e):
        pos = e.position(); pts = parse_points(self.s["points"]); custom = self.full and self.s["shape"] == "custom"
        if custom:
            i = next((i for i, q in enumerate(pts) if self._near(self._pt(q), pos)), None)
            if i is not None:
                if e.button() == Qt.RightButton:
                    if len(pts) > 3: del pts[i]; self._set_points(pts)
                elif e.button() == Qt.LeftButton: self._drag = ("point", i)
                return
        if e.button() != Qt.LeftButton: return
        h = next((k for k, q in self._handles() if self._near(q, pos)), None) if self.full else None
        if h: self._drag = ("size", h)
        elif self.rect_px().contains(pos): self._drag = ("move", (pos.x() / self.width() - self.s["cx"], pos.y() / self.height() - self.s["cy"]))

    def mouseMoveEvent(self, e):
        if not self._drag: return
        kind, data = self._drag; s = self.s; self._guides = []; free = bool(e.modifiers() & Qt.AltModifier)
        x, y = e.position().x() / self.width(), e.position().y() / self.height()
        if kind == "move":
            for axis, c, z, v in ((0, "cx", "w", x - data[0]), (1, "cy", "h", y - data[1])):
                v += self._snap(axis, (v - s[z] / 2, v, v + s[z] / 2), free); s[c] = min(1.0, max(0.0, v))
        elif kind == "size":
            old_w, old_h = s["w"], s["h"]
            for axis, c, z, v, side in ((0, "cx", "w", x, data[0]), (1, "cy", "h", y, data[1])):
                if not side: continue
                fixed = s[c] - side * s[z] / 2; v += self._snap(axis, (v,), free)
                s[z] = max(0.01, (v - fixed) * side); s[c] = fixed + side * s[z] / 2
            if self.lock:
                k = s["w"] / old_w if data[0] else s["h"] / old_h
                for c, z, old, side in (("cx", "w", old_w, data[0]), ("cy", "h", old_h, data[1])):
                    fixed = s[c] - side * s[z] / 2; s[z] = old * k; s[c] = fixed + side * s[z] / 2
        else:
            x += self._snap(0, (x,), free); y += self._snap(1, (y,), free)
            pts = parse_points(s["points"])
            pts[data] = [min(1.0, max(0.0, (x - s["cx"] + s["w"] / 2) / s["w"])), min(1.0, max(0.0, (y - s["cy"] + s["h"] / 2) / s["h"]))]
            self._set_points(pts)
        self.update(); self.changed.emit()

    def mouseReleaseEvent(self, e):
        if self._drag: self._drag = None; self._guides = []; self.update(); self.released.emit()

    def mouseDoubleClickEvent(self, e):
        if not (self.full and self.s["shape"] == "custom"): return
        pos = e.position(); pts = parse_points(self.s["points"]); px = [self._pt(q) for q in pts]; r = self.rect_px()
        def dist(i):
            a, b = px[i], px[(i + 1) % len(px)]; dx, dy = b.x() - a.x(), b.y() - a.y()
            t = max(0.0, min(1.0, ((pos.x() - a.x()) * dx + (pos.y() - a.y()) * dy) / max(1e-6, dx * dx + dy * dy)))
            return math.hypot(pos.x() - a.x() - t * dx, pos.y() - a.y() - t * dy)
        i = min(range(len(pts)), key=dist)
        pts.insert(i + 1, [min(1.0, max(0.0, (pos.x() - r.x()) / r.width())), min(1.0, max(0.0, (pos.y() - r.y()) / r.height()))])
        self._set_points(pts)

    def _set_points(self, pts):
        self.s["points"] = ";".join("%.4g,%.4g" % (a, b) for a, b in pts); self.update(); self.changed.emit()


class SizeFields(QWidget):
    """Width / height in pixels of the picture, with a keep-ratio switch."""
    changed = Signal()

    def __init__(self, canvas, dims=None):
        super().__init__(); self.c = canvas; img = canvas.img
        self.pw, self.ph = dims or ((img.width(), img.height()) if img is not None else (1920, 1080))
        lay = QHBoxLayout(self); lay.setContentsMargins(0, 0, 0, 0); lay.setSpacing(4)
        self.w = NumberField(0, 1, self.pw * 2, 0, " px", "W ", width=78); self.h = NumberField(0, 1, self.ph * 2, 0, " px", "H ", width=78)
        self.link = QToolButton(); self.link.setText("\U0001F517"); self.link.setCheckable(True); self.link.setToolTip("Keep ratio")
        for x in (self.w, self.link, self.h): lay.addWidget(x)
        self.link.toggled.connect(lambda on: setattr(canvas, "lock", on))
        self.w.changed.connect(lambda v: self._set("w", "h", v / self.pw)); self.h.changed.connect(lambda v: self._set("h", "w", v / self.ph))
        self.sync()

    def _set(self, key, other, v):
        s = self.c.s
        if self.link.isChecked(): s[other] *= v / s[key]
        s[key] = v; self.sync(); self.c.update(); self.changed.emit()

    def sync(self): self.w.setValue(self.c.s["w"] * self.pw); self.h.setValue(self.c.s["h"] * self.ph)


class AreaDialog(QDialog):
    def __init__(self, state, img, parent=None):
        super().__init__(parent); self.setWindowTitle("Select area"); self.s = dict(state)
        lay = QVBoxLayout(self); self.canvas = AreaCanvas(self.s, img, 800, True); lay.addWidget(self.canvas)
        row = QHBoxLayout(); lay.addLayout(row)
        shape = QComboBox()
        for key, name in (("rect", "Rectangle"), ("circle", "Circle"), ("triangle", "Triangle"), ("custom", "Custom")): shape.addItem(name, key)
        shape.setCurrentIndex(max(0, shape.findData(self.s["shape"])))
        shape.currentIndexChanged.connect(lambda _: (self.s.update(shape=shape.currentData()), self.canvas.update()))
        size = SizeFields(self.canvas); self.canvas.changed.connect(size.sync)
        feather = NumberField(self.s["feather"] * 100, 0, 50, 1, " %", "Feather ", scrub=0.2, width=110)
        feather.changed.connect(lambda v: self.s.update(feather=v / 100))
        invert = QCheckBox("Invert"); invert.setChecked(bool(self.s["invert"])); invert.toggled.connect(lambda on: self.s.update(invert=on))
        for x in (shape, size, feather, invert): row.addWidget(x)
        row.addStretch(1)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel); bb.accepted.connect(self.accept); bb.rejected.connect(self.reject); row.addWidget(bb)
        lay.addWidget(QLabel("Drag to move / resize. Snaps to edges, thirds and centre (hold Alt to turn off). Custom: double-click adds a point, right-click removes it."))


class AreaControl(QWidget):
    """On the block itself: position (drag) and size only; everything else is in the popup."""
    HEIGHT = 170

    def __init__(self, p, image_fn, edit_fn, fields_fn, width):
        super().__init__(); self.setFixedSize(width, self.HEIGHT); self.edit, self.fields = edit_fn, fields_fn
        s = {"cx": 0.5, "cy": 0.5, "w": 0.5, "h": 0.5, "shape": "rect", "points": DEF_POINTS, "feather": 0.0, "invert": False}
        s.update({k: p[k] for k in s if k in p}); self.s = s; self.image_fn = image_fn
        lay = QVBoxLayout(self); lay.setContentsMargins(8, 4, 8, 4); lay.setSpacing(4)
        self.mini = AreaCanvas(s, image_fn(), 170, False); self.size_row = SizeFields(self.mini)
        btn = QPushButton("Edit area..."); btn.clicked.connect(self._open)
        lay.addWidget(self.mini, 0, Qt.AlignHCenter); lay.addWidget(self.size_row, 0, Qt.AlignHCenter); lay.addWidget(btn)
        self.mini.released.connect(lambda: self._push(("cx", "cy"))); self.size_row.changed.connect(lambda: self._push(("w", "h")))
        for key in ("cx", "cy", "w", "h"): fields_fn(key).changed.connect(lambda v, key=key: self._from_row(key, v))

    def _from_row(self, key, v): self.s[key] = v; self.size_row.sync(); self.mini.update()

    def _push(self, keys):
        for k in keys:
            if k in ("cx", "cy", "w", "h"): self.fields(k).setValue(self.s[k])
            self.edit(k, self.s[k])

    def _open(self):
        d = AreaDialog(self.s, self.image_fn(), self.window())
        if d.exec() != QDialog.Accepted: return
        keys = [k for k in self.s if d.s[k] != self.s[k]]; self.s.update(d.s); self.size_row.sync(); self.mini.update(); self._push(keys)
