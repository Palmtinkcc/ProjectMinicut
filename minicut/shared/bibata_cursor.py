"""Bibata Modern Ice cursor enforcer + lightweight global cursor aura & orb overlay."""
import ctypes
import math
import os
import random
import time
from ctypes import wintypes

from PySide6.QtCore import QAbstractNativeEventFilter
from .deps import *
from .theme import UI

_CURSOR_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "cursors", "bibata")

# Qt::CursorShape -> Bibata file name
_SHAPE_MAP = {
    Qt.ArrowCursor: "Pointer.cur",
    Qt.UpArrowCursor: "Alternate.cur",
    Qt.CrossCursor: "Cross.cur",
    Qt.WaitCursor: "Busy.ani",
    Qt.IBeamCursor: "Text.cur",
    Qt.SizeVerCursor: "Vert.cur",
    Qt.SizeHorCursor: "Horz.cur",
    Qt.SizeBDiagCursor: "Dgn2.cur",
    Qt.SizeFDiagCursor: "Dgn1.cur",
    Qt.SizeAllCursor: "Move.cur",
    Qt.BlankCursor: None,
    Qt.SplitVCursor: "Vert.cur",
    Qt.SplitHCursor: "Horz.cur",
    Qt.PointingHandCursor: "Link.cur",
    Qt.ForbiddenCursor: "Unavailable.cur",
    Qt.WhatsThisCursor: "Help.cur",
    Qt.BusyCursor: "Work.ani",
    Qt.OpenHandCursor: "Pan.cur",
    Qt.ClosedHandCursor: "Grabbing.cur",
}

_HCURSORS = {}
_FILTER_REF = None


def _load_hcursor(fname):
    if fname is None or os.name != "nt":
        return None
    if fname in _HCURSORS:
        return _HCURSORS[fname]
    path = os.path.join(_CURSOR_DIR, fname)
    if not os.path.exists(path):
        _HCURSORS[fname] = None
        return None
    try:
        user32 = ctypes.windll.user32
        user32.LoadCursorFromFileW.argtypes = [wintypes.LPCWSTR]
        user32.LoadCursorFromFileW.restype = wintypes.HANDLE
        h = user32.LoadCursorFromFileW(path)
        _HCURSORS[fname] = h if h else None
    except Exception:
        _HCURSORS[fname] = None
    return _HCURSORS[fname]


def _widget_cursor_shape(app_inst, hwnd):
    ov = app_inst.overrideCursor()
    if ov is not None:
        return ov.shape()
    pos = QCursor.pos()
    w = app_inst.widgetAt(pos)
    while w is not None:
        if w.testAttribute(Qt.WA_SetCursor):
            return w.cursor().shape()
        w = w.parentWidget()
    return Qt.ArrowCursor


class _BibataNativeFilter(QAbstractNativeEventFilter):
    WM_SETCURSOR = 0x0020
    HTCLIENT = 1

    def __init__(self, app_inst):
        super().__init__()
        self.app_inst = app_inst
        self.user32 = ctypes.windll.user32 if os.name == "nt" else None
        if self.user32:
            self.user32.SetCursor.argtypes = [wintypes.HANDLE]
            self.user32.SetCursor.restype = wintypes.HANDLE

    def nativeEventFilter(self, eventType, message):
        if os.name != "nt" or self.user32 is None:
            return False, 0
        if eventType == b"windows_generic_MSG" or eventType == b"windows_dispatcher_MSG":
            try:
                msg = ctypes.cast(int(message), ctypes.POINTER(wintypes.MSG)).contents
                if msg.message == self.WM_SETCURSOR and (msg.lParam & 0xFFFF) == self.HTCLIENT:
                    shape = _widget_cursor_shape(self.app_inst, msg.hwnd)
                    if shape == Qt.BlankCursor:
                        return False, 0
                    fname = _SHAPE_MAP.get(shape, "Pointer.cur")
                    hc = _load_hcursor(fname) or _load_hcursor("Pointer.cur")
                    if hc:
                        self.user32.SetCursor(hc)
                        return True, 1
            except Exception:
                pass
        return False, 0


def install_bibata_cursor(app_inst):
    """Force Bibata Modern Ice cursors across all MiniCut windows on Windows."""
    global _FILTER_REF
    if os.name != "nt" or app_inst is None or _FILTER_REF is not None:
        return
    # Preload common cursors
    for fn in ("Pointer.cur", "Link.cur", "Text.cur", "Horz.cur", "Vert.cur", "Move.cur", "Pan.cur", "Grabbing.cur"):
        _load_hcursor(fn)
    _FILTER_REF = _BibataNativeFilter(app_inst)
    app_inst.installNativeEventFilter(_FILTER_REF)


def _cursor_glow(color, px=32, pad=10):
    """A glowing outline around the Bibata pointer. Returns (pixmap, hot spot inside the pixmap)."""
    img = QImage(os.path.join(_CURSOR_DIR, "Pointer.cur"))
    if img.isNull():                                  # no .cur reader: draw a plain arrow instead
        img = QImage(px, px, QImage.Format_ARGB32_Premultiplied); img.fill(Qt.transparent); q = QPainter(img)
        q.setRenderHint(QPainter.Antialiasing); q.setPen(Qt.NoPen); q.setBrush(QColor("#ffffff"))
        q.drawPolygon(QPolygonF([QPointF(4, 1), QPointF(4, 25), QPointF(11, 19), QPointF(22, 19)])); q.end()
    img = img.scaled(px, px, Qt.KeepAspectRatio, Qt.SmoothTransformation)
    sil = QImage(img.size(), QImage.Format_ARGB32_Premultiplied); sil.fill(Qt.transparent)
    q = QPainter(sil); q.drawImage(0, 0, img); q.setCompositionMode(QPainter.CompositionMode_SourceIn)
    q.fillRect(sil.rect(), QColor(color)); q.end()
    out = QImage(px + pad * 2, px + pad * 2, QImage.Format_ARGB32_Premultiplied); out.fill(Qt.transparent)
    q = QPainter(out); q.setRenderHint(QPainter.SmoothPixmapTransform)
    for r, a in ((6.0, 0.05), (4.0, 0.10), (2.0, 0.85)):
        q.setOpacity(a)
        for i in range(16):
            an = i * math.tau / 16
            q.drawImage(QPointF(pad + r * math.cos(an), pad + r * math.sin(an)), sil)
    q.setOpacity(1.0); q.setCompositionMode(QPainter.CompositionMode_DestinationOut)
    q.drawImage(pad, pad, sil); q.end()               # keep only the rim, the pointer itself stays clean
    return QPixmap.fromImage(out), QPointF(pad + px * 4 / 32, pad + px * 1 / 32)


class CursorAuraOverlay(QWidget):
    """Global overlay for Copy/Cut/Paste: clip outline -> firefly orb -> glowing cursor rim.
    It is only a picture: every click goes through it to the program underneath."""
    GATHER = 0.34      # seconds: the outline lights up, then its light gathers into the orb
    HOP = 0.20         # seconds: paste, the orb jumps out of the mouse before it darts off
    FILL = 0.28        # seconds: the cursor rim fills from bottom to top

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowFlags(Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint
                            | Qt.WindowDoesNotAcceptFocus | Qt.WindowTransparentForInput)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self._aura_from = 0.0
        self._aura_until = 0.0
        self._aura_ttl = 10.0
        self._aura_color = QColor("#facc15")
        self._glow = None          # (color name, pixmap, hot spot)
        self._orbs = []
        self._last = 0.0
        self._tm = QTimer(self)
        self._tm.setInterval(16)
        self._tm.timeout.connect(self._tick)
        self.hide()

    def _sync_geo(self):
        scr = QApplication.primaryScreen()
        if scr:
            g = scr.virtualGeometry()
            if self.geometry() != g:
                self.setGeometry(g)

    def _ensure_running(self):
        self._sync_geo()
        if not self.isVisible():
            self.show()
        if not self._tm.isActive():
            self._last = time.monotonic()
            self._tm.start()

    def start_copy_cut(self, start_pts, color_hex=None, style="glow", orb_dur=0.28, aura_ttl=10.0, src_rects=None, on_expire=None):
        col = QColor(color_hex or UI.get("tl_fx_copy_color", "#facc15"))
        self._aura_color = col
        self._aura_ttl = max(0.5, float(aura_ttl))
        self._aura_until = 0.0
        self._on_expire = on_expire
        self._orbs = []
        pts = start_pts if isinstance(start_pts, (list, tuple)) else ([start_pts] if start_pts is not None else [])
        rects = src_rects if isinstance(src_rects, (list, tuple)) else [src_rects] * len(pts)
        for idx, pt in enumerate(pts):
            sr = rects[idx] if idx < len(rects) else None
            if pt is None and sr is None: continue
            p0 = QPointF(sr.center()) if sr is not None else QPointF(pt)
            self._orbs.append({"mode": "in", "phase": "gather", "age": 0.0, "pos": p0, "vel": QPointF(), "col": col,
                               "rect": QRectF(sr) if sr is not None else None, "trail": [],
                               "rate": 0.35 / max(0.08, float(orb_dur)), "seed": random.uniform(0, math.tau)})
        self._ensure_running()
        self.update()

    def trigger_paste(self, end_pts, color_hex=None, style="glow", orb_dur=0.24):
        col = QColor(color_hex or self._aura_color)
        self._aura_until = 0.0
        self._on_expire = None
        self._orbs = [o for o in self._orbs if o["mode"] == "out"]
        pts = end_pts if isinstance(end_pts, (list, tuple)) else ([end_pts] if end_pts is not None else [])
        for pt in pts:
            if pt is None: continue
            self._orbs.append({"mode": "out", "phase": "hop", "age": 0.0, "pos": QPointF(QCursor.pos()),
                               "vel": QPointF(random.uniform(-90, 90), -430.0), "col": col, "rect": None, "trail": [],
                               "goal": QPointF(pt), "rate": 0.35 / max(0.08, float(orb_dur)),
                               "seed": random.uniform(0, math.tau)})
        if self._orbs:
            self._ensure_running()
            self.update()
        else:
            self.hide()

    def is_aura_active(self):
        return time.monotonic() < self._aura_until or any(o["mode"] == "in" for o in self._orbs)

    def clear_aura(self):
        self._aura_until = 0.0
        self._on_expire = None
        if not self._orbs:
            self._tm.stop()
            self.hide()

    def _step(self, o, dt, now):
        """Move one orb. Returns False when it has arrived."""
        o["age"] += dt
        if o["phase"] == "gather":
            if o["age"] < self.GATHER: return True
            goal = QPointF(QCursor.pos())
            d = goal - o["pos"]; n = math.hypot(d.x(), d.y()) or 1.0
            side = 1.0 if math.sin(o["seed"]) >= 0 else -1.0
            o["vel"] = QPointF(-d.y() / n * side * 420.0, d.x() / n * side * 420.0)   # leave sideways: the path curves
            o["phase"], o["age"] = "fly", 0.0
            return True
        if o["phase"] == "hop":
            o["vel"] = QPointF(o["vel"].x(), o["vel"].y() + 1500.0 * dt)
            o["pos"] = o["pos"] + o["vel"] * dt
            if o["age"] >= self.HOP:                       # off it darts, swinging out to one side first
                d = o["goal"] - o["pos"]; n = math.hypot(d.x(), d.y()) or 1.0
                side = 1.0 if math.sin(o["seed"]) >= 0 else -1.0
                o["vel"] = o["vel"] + QPointF(-d.y() / n * side * 650.0, d.x() / n * side * 650.0)
                o["phase"], o["age"] = "fly", 0.0
        else:
            goal = QPointF(QCursor.pos()) if o["mode"] == "in" else o["goal"]
            d = goal - o["pos"]; n = math.hypot(d.x(), d.y())
            if n < 16.0 or o["age"] > 1.1: return False
            ux, uy = d.x() / n, d.y() / n
            top = min(2600.0, 650.0 + 2600.0 * o["age"]) * o["rate"]
            steer = min(1.0, (6.0 + 30.0 * o["age"]) * dt)
            buzz = math.sin(o["age"] * 26.0 + o["seed"]) * min(1.0, n / 160.0) * 1900.0      # insect wobble
            vx = o["vel"].x() + (ux * top - o["vel"].x()) * steer - uy * buzz * dt
            vy = o["vel"].y() + (uy * top - o["vel"].y()) * steer + ux * buzz * dt
            o["vel"] = QPointF(vx, vy)
            if math.hypot(vx, vy) * dt >= n: return False
            o["pos"] = o["pos"] + o["vel"] * dt
        o["trail"] = (o["trail"] + [QPointF(o["pos"])])[-9:]
        return True

    def _tick(self):
        now = time.monotonic()
        dt = min(0.033, max(0.001, now - self._last)); self._last = now
        alive = []
        for o in self._orbs:
            if self._step(o, dt, now): alive.append(o)
            elif o["mode"] == "in":
                self._aura_from = now
                self._aura_until = now + self._aura_ttl
        self._orbs = alive
        if now >= self._aura_until and not self._orbs:
            cb = getattr(self, "_on_expire", None); self._on_expire = None
            if cb is not None:
                try: cb()
                except Exception: pass
            self._tm.stop()
            self.hide()
            return
        self.update()

    def _halo(self, p, pt, col, radius, alpha):
        g = QRadialGradient(pt, radius)
        c0 = QColor(col); c0.setAlpha(int(alpha))
        c1 = QColor(col); c1.setAlpha(0)
        g.setColorAt(0.0, c0); g.setColorAt(1.0, c1)
        p.setPen(Qt.NoPen); p.setBrush(g); p.drawEllipse(pt, radius, radius)

    def _orb(self, p, pt, col, k=1.0):
        # Bigger crisp concentric-ring orb matching reference: subtle tight halo + 2 solid rings + crisp white core
        self._halo(p, pt, col, 21.0 * k, 58)
        co = QColor(col).darker(125); co.setAlpha(155)
        p.setPen(Qt.NoPen); p.setBrush(co); p.drawEllipse(pt, 14.5 * k, 14.5 * k)
        ci = QColor(col); ci.setAlpha(240)
        p.setBrush(ci); p.drawEllipse(pt, 11.5 * k, 11.5 * k)
        p.setBrush(QColor(255, 255, 255, 255)); p.drawEllipse(pt, 8.2 * k, 8.2 * k)

    def paintEvent(self, e):
        now = time.monotonic()
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        off = QPointF(self.geometry().topLeft())

        if now < self._aura_until:
            name = self._aura_color.name()
            if self._glow is None or self._glow[0] != name:
                self._glow = (name,) + _cursor_glow(self._aura_color)
            pm, hot = self._glow[1], self._glow[2]
            at = QPointF(QCursor.pos()) - off - hot
            fill = min(1.0, (now - self._aura_from) / self.FILL)
            fill = 1.0 - (1.0 - fill) ** 2
            h = pm.height() / pm.devicePixelRatio()
            p.save()
            p.setOpacity(min(1.0, (self._aura_until - now) / 0.6))
            p.setClipRect(QRectF(at.x(), at.y() + h * (1.0 - fill), pm.width(), h * fill + 1))
            p.drawPixmap(at, pm)
            p.restore()

        for o in self._orbs:
            col = o["col"]
            if o["phase"] == "gather":
                r = o["rect"].translated(-off) if o["rect"] is not None else None
                u = min(1.0, o["age"] / self.GATHER)
                c = o["pos"] - off
                if r is not None:
                    lit = min(1.0, u / 0.35) * (1.0 if u < 0.55 else max(0.0, (1.0 - u) / 0.45))
                    p.setBrush(Qt.NoBrush)
                    for width, a in ((9.0, 40), (5.0, 80), (2.0, 240)):
                        cc = QColor(col); cc.setAlpha(int(a * lit))
                        p.setPen(QPen(cc, width)); p.drawRoundedRect(r, 6, 6)
                    if u > 0.45:                       # the light leaves the outline and runs into one point
                        v = (u - 0.45) / 0.55; v *= v
                        path = QPainterPath(); path.addRoundedRect(r, 6, 6)
                        for i in range(14):
                            a0 = path.pointAtPercent(i / 14.0)
                            self._halo(p, a0 + (c - a0) * v, col, 7.0, 170)
                if u > 0.55: self._orb(p, c, col, (u - 0.55) / 0.45)
                continue
            tr = o["trail"]
            for i in range(len(tr) - 1):                   # filled in between, so a fast orb leaves a streak, not dots
                for j in range(4):
                    k = (i + j / 4.0) / len(tr)
                    self._halo(p, tr[i] + (tr[i + 1] - tr[i]) * (j / 4.0) - off, col, 2.0 + 5.0 * k, 45 * k)
            self._orb(p, o["pos"] - off, col)
