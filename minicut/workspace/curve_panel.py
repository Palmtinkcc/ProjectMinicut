"""Keyframes tab helpers: curve presets (Bezier, Bounce, Elastic, Cycle, Step, Free) with search & favorites."""
from ..shared.deps import *
from ..shared.core import *
from ..shared.theme import UI


def curve_points(e, n=64):
    """Sample any curve (list or dict) into (x, y) pairs across 0..1."""
    if isinstance(e, list) and len(e) == 4:
        x1, y1, x2, y2 = [float(v) for v in e]
        pts = []
        for i in range(n + 1):
            t = i / n; u = 1 - t
            pts.append((3 * u * u * t * x1 + 3 * u * t * t * x2 + t ** 3, 3 * u * u * t * y1 + 3 * u * t * t * y2 + t ** 3))
        return pts
    return [(i / n, float(bezier_ease(e, i / n))) for i in range(n + 1)]


bezier_points = curve_points


def curve_mode(e):
    return e.get("mode", "bezier") if isinstance(e, dict) else "bezier"


def curves_equal(a, b):
    if type(a) is not type(b):
        if isinstance(a, dict) and isinstance(b, dict): return a == b
        return False
    if isinstance(a, list) and isinstance(b, list) and len(a) == 4 and len(b) == 4:
        return [round(float(v), 3) for v in a] == [round(float(v), 3) for v in b]
    return a == b


def all_presets(settings):
    out = OrderedDict(EASE_PRESETS)
    for k, v in (settings["curve_presets"] or {}).items():
        out[k] = v
    return out


def favorite_names(settings):
    favs = settings.d.get("curve_favorites", [])
    return set(favs) if isinstance(favs, (list, set, tuple)) else set()


class PresetTile(QWidget):
    clicked = Signal(object, str)
    fav_toggled = Signal(str)
    delete_req = Signal(str)

    def __init__(self, name, curve, selected=False, fav=False, custom=False, h=84):
        super().__init__()
        self.name = name
        self.curve = copy.deepcopy(curve)
        self.selected = selected
        self.fav = fav
        self.custom = custom
        self.small = h < 80
        self.setMinimumSize(68, h)
        self.setFixedHeight(h)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip(f"{name}\nRight-click to favorite" + (" / delete" if custom else ""))

    def _star_rect(self):
        return QRectF(self.width() - 20, self.height() - 22, 18, 18)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            if not self.small and self._star_rect().contains(e.position()):
                self.fav_toggled.emit(self.name)
            else:
                self.clicked.emit(copy.deepcopy(self.curve), self.name)
        elif e.button() == Qt.RightButton:
            m = QMenu(self)
            a_fav = m.addAction("Remove Favorite" if self.fav else "Add to Favorites")
            a_del = m.addAction("Delete Preset") if self.custom else None
            act = m.exec(e.globalPosition().toPoint())
            if act == a_fav:
                self.fav_toggled.emit(self.name)
            elif a_del is not None and act == a_del:
                self.delete_req.emit(self.name)

    def enterEvent(self, e): self._h = True; self.update()
    def leaveEvent(self, e): self._h = False; self.update()

    def paintEvent(self, e):
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing)
        acc = QColor(UI["ui_accent"]); h = getattr(self, "_h", False)
        p.setPen(QPen(acc if (self.selected or h) else QColor("#34343c"), 2 if self.selected else 1))
        p.setBrush(QColor("#2a2a30" if h else "#1b1b20"))
        p.drawRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), 10, 10)
        r = QRectF(self.rect()).adjusted(10, 7, -10, -19) if self.small else QRectF(self.rect()).adjusted(12, 10, -12, -26)
        def mp(x, y): return QPointF(r.left() + x * r.width(), r.bottom() - (y + 0.35) / 1.7 * r.height())
        pts = curve_points(self.curve, 48)
        path = QPainterPath(mp(pts[0][0], pts[0][1]))
        for x, y in pts[1:]:
            path.lineTo(mp(x, y))
        p.setPen(QPen(QColor("#32323c"), 1, Qt.DashLine)); p.drawLine(mp(0, 0), mp(1, 1))
        p.setPen(QPen(acc, 2.2, Qt.SolidLine, Qt.RoundCap)); p.setBrush(Qt.NoBrush); p.drawPath(path)
        p.setPen(QColor("#ececf1" if self.selected else "#9aa0aa"))
        f = QFont(p.font()); f.setPixelSize(10 if self.small else 11); f.setBold(self.selected); p.setFont(f)
        tw = self.width() - (22 if not self.small else 8)
        p.drawText(QRectF(4, self.height() - (17 if self.small else 22), tw, 16 if self.small else 18), Qt.AlignLeft | Qt.AlignVCenter,
                   p.fontMetrics().elidedText(self.name, Qt.ElideRight, int(tw)))
        if not self.small:
            sf = QFont(p.font()); sf.setPixelSize(12); p.setFont(sf)
            p.setPen(QColor("#fbbf24") if self.fav else QColor("#4a4a56"))
            p.drawText(self._star_rect(), Qt.AlignCenter, "★" if self.fav else "☆")
