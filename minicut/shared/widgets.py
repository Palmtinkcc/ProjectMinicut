"""Generic widgets: panels, dialog frame, toast, color picker, curve / ease editors."""
from .deps import *
from .icons import *
from .theme import *
from .core import *
from .ui import *


def tool(text, tip="", cb=None, checkable=False, icon=None, isize=None):
    b = QToolButton(); b.setText(text); b.setToolTip(tip); b.setFocusPolicy(Qt.NoFocus); b.setCheckable(checkable)
    if icon is not None:
        n = isize or int(UI["icon_size"]); b.setIcon(icon if isinstance(icon, QIcon) else app_icon(icon)); b.setIconSize(QSize(n, n))
        if isize is None: b.setProperty("iconDefault", True)
        if text: b.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
    if cb: b.clicked.connect(lambda *_: cb())
    return b


class Panel(QFrame):
    def __init__(self, title=""):
        super().__init__(); self.setObjectName("Panel")
        lay = QVBoxLayout(self); lay.setContentsMargins(10, 8, 10, 10); lay.setSpacing(6)
        self.head = QHBoxLayout(); self.head.setSpacing(4)
        ico = {"Media": "photo_library", "Properties": "tune"}.get(title, "")
        if ico: self.head.addWidget(icon_label(ico, "#8e8e9b", 18))
        if title and title != "Player":
            lbl = QLabel(_stylize_rich({"Properties": "Properties"}.get(title, title), "title", hero=False)); lbl.setTextFormat(Qt.RichText); lbl.setObjectName("PanelTitle"); lbl.setStyleSheet("background:transparent;border:none;"); self.head.addWidget(lbl)
        self.head.addStretch(); lay.addLayout(self.head); self.body = lay
        self.setMinimumSize(1, 1)


class SmoothSplitter(QSplitter):
    def __init__(self, orient):
        super().__init__(orient); self.setHandleWidth(6); self.setChildrenCollapsible(True); self._saved = {}; self._anim = None
    def toggle(self, i, show=None):
        sizes = self.sizes(); total = sum(sizes)
        visible = sizes[i] > 0
        if show is not None and show == visible: return
        others = [k for k in range(len(sizes)) if k != i]
        j = max(others, key=lambda k: sizes[k]); tgt = list(sizes)
        if visible: self._saved[i] = sizes[i]; tgt[j] += sizes[i]; tgt[i] = 0
        else:
            want = min(self._saved.get(i, total // 4), max(50, sizes[j] - 120)); tgt[i] = want; tgt[j] -= want
        self.animate_to(tgt)
    def animate_to(self, tgt):
        start = self.sizes(); a = QVariantAnimation(self); a.setStartValue(0.0); a.setEndValue(1.0)
        a.setDuration(280); a.setEasingCurve(QEasingCurve.OutCubic)
        a.valueChanged.connect(lambda v: self.setSizes([int(s + (e - s) * v) for s, e in zip(start, tgt)]))
        a.start(); self._anim = a


class AnimatedDialog(QDialog):
    def __init__(self, parent, title, width=460):
        super().__init__(parent); self.setWindowFlags(Qt.Dialog | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground); self.setMinimumWidth(width); self._closing = False
        outer = QVBoxLayout(self); outer.setContentsMargins(16, 16, 16, 16)
        self.card = QFrame(); self.card.setObjectName("Card"); outer.addWidget(self.card)
        sh = QGraphicsDropShadowEffect(self.card); sh.setBlurRadius(32); sh.setColor(QColor(0, 0, 0, 170)); sh.setOffset(0, 6)
        self.card.setGraphicsEffect(sh)
        lay = QVBoxLayout(self.card); lay.setContentsMargins(18, 12, 18, 16); lay.setSpacing(10)
        head = QHBoxLayout(); t = QLabel(_stylize_rich(title, "title", hero=False)); t.setTextFormat(Qt.RichText); t.setObjectName("H2"); head.addWidget(t); head.addStretch()
        x = tool("", "Close", self.reject, icon="close", isize=14); x.setObjectName("WinClose"); head.addWidget(x); lay.addLayout(head)
        self.body = QVBoxLayout(); self.body.setSpacing(10); lay.addLayout(self.body)
    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton and e.position().y() < 56 and self.windowHandle(): self.windowHandle().startSystemMove()
    def showEvent(self, e):
        super().showEvent(e); self.setWindowOpacity(0.0)
        g = QParallelAnimationGroup(self)
        a = QPropertyAnimation(self, b"windowOpacity", self); a.setDuration(220); a.setStartValue(0.0); a.setEndValue(1.0)
        b = QPropertyAnimation(self, b"pos", self); b.setDuration(260); b.setStartValue(self.pos() + QPointF(0, 18).toPoint())
        b.setEndValue(self.pos()); b.setEasingCurve(QEasingCurve.OutCubic)
        g.addAnimation(a); g.addAnimation(b); g.start(); self._open_anim = g
    def done(self, r):
        if self._closing: return
        self._closing = True
        a = QPropertyAnimation(self, b"windowOpacity", self); a.setDuration(160); a.setStartValue(self.windowOpacity()); a.setEndValue(0.0)
        a.finished.connect(lambda: QDialog.done(self, r)); a.start(); self._close_anim = a


_ANIM_CACHE = {}


def _load_anim_frames(kind, size=96):
    key = (kind, size)
    if key in _ANIM_CACHE: return _ANIM_CACHE[key]
    fname = "Ask.mkv" if kind == "ask" else "Caltion.mkv"
    path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "assets", fname)
    frames, fps = [], 60.0
    try:
        import cv2
        cap = cv2.VideoCapture(path)
        if cap.isOpened():
            fps = float(cap.get(cv2.CAP_PROP_FPS) or 60.0)
            while True:
                ok, f = cap.read()
                if not ok: break
                if f.shape[1] != size or f.shape[0] != size:
                    f = cv2.resize(f, (size, size), interpolation=cv2.INTER_AREA)
                mx = f.max(axis=2).astype(np.float32)
                a = np.clip((mx - 4.0) * (255.0 / 28.0), 0.0, 255.0)
                bgra = np.empty((size, size, 4), np.uint8)
                bgra[..., :3] = f
                bgra[..., 3] = a.astype(np.uint8)
                frames.append(QImage(bgra.data, size, size, size * 4, QImage.Format_ARGB32).copy())
            cap.release()
    except Exception:
        pass
    _ANIM_CACHE[key] = (frames, max(10.0, min(120.0, fps)))
    return _ANIM_CACHE[key]


class _AnimBadge(QWidget):
    """Plays Ask.mkv or Caltion.mkv once at native FPS and freezes on the last frame."""
    def __init__(self, kind="ask", size=92):
        super().__init__(); self.setFixedSize(size, size)
        self._frames, fps = _load_anim_frames(kind, size)
        self._idx = 0
        self._timer = QTimer(self); self._timer.setInterval(max(10, int(round(1000.0 / fps))))
        self._timer.timeout.connect(self._step)
        if len(self._frames) > 1: self._timer.start()
    def _step(self):
        if self._idx + 1 < len(self._frames):
            self._idx += 1; self.update()
        else:
            self._timer.stop()
    def paintEvent(self, e):
        if not self._frames: return
        p = QPainter(self); p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.drawImage(self.rect(), self._frames[min(self._idx, len(self._frames) - 1)])


def _stylize_rich(text, kind="ask", hero=True):
    """Playful multi-color typography matching the user's After mockup (Cyan -> White -> Pink/Coral)."""
    import html
    s = str(text or "").strip()
    if not s: return ""
    lines = s.splitlines()
    first = lines[0].strip()
    words = first.split()
    acc = UI.get("ui_accent", "#22d3ee")
    tail_col = "#fb7185" if kind == "caution" else "#ec4899"
    sz1 = 19 if hero else 14
    sz2 = 14 if hero else 13
    sz3 = 17 if hero else 14
    if len(words) >= 4:
        split = len(words) - 2
        p1 = html.escape(words[0])
        p2 = html.escape(" ".join(words[1:split]))
        p3 = html.escape(" ".join(words[split:]))
        head_html = (f"<span style='color:{acc};font-size:{sz1}px;font-weight:800'>{p1}</span> "
                     f"<span style='color:#eef2f8;font-size:{sz2}px;font-weight:700'>{p2}</span> "
                     f"<span style='color:{tail_col};font-size:{sz3}px;font-weight:800'>{p3}</span>")
    elif len(words) == 3:
        head_html = (f"<span style='color:{acc};font-size:{sz1}px;font-weight:800'>{html.escape(words[0])}</span> "
                     f"<span style='color:#eef2f8;font-size:{sz2}px;font-weight:700'>{html.escape(words[1])}</span> "
                     f"<span style='color:{tail_col};font-size:{sz3}px;font-weight:800'>{html.escape(words[2])}</span>")
    elif len(words) == 2:
        c2 = tail_col if kind in ("ask", "caution") else "#eef2f8"
        head_html = (f"<span style='color:{acc};font-size:{sz1}px;font-weight:800'>{html.escape(words[0])}</span> "
                     f"<span style='color:{c2};font-size:{sz3}px;font-weight:800'>{html.escape(words[1])}</span>")
    else:
        col = tail_col if kind == "caution" else acc if hero else "#eef2f8"
        head_html = f"<span style='color:{col};font-size:{sz1 if hero else sz2}px;font-weight:800'>{html.escape(first)}</span>"
    if len(lines) > 1:
        rest = "<br>".join(html.escape(ln) for ln in lines[1:])
        return f"{head_html}<div style='color:#b8c4da;font-size:12px;margin-top:4px'>{rest}</div>"
    return head_html


def ask(parent, title, text, buttons=("OK", "Cancel"), kind="ask"):
    d = AnimatedDialog(parent, title, 450)
    top = QHBoxLayout(); top.setSpacing(14)
    top.addWidget(_AnimBadge(kind, 112), 0, Qt.AlignVCenter)
    lbl = QLabel(_stylize_rich(text, kind, hero=True)); lbl.setTextFormat(Qt.RichText); lbl.setWordWrap(True); top.addWidget(lbl, 1, Qt.AlignVCenter)
    d.body.addLayout(top)
    row = QHBoxLayout(); row.setSpacing(8); row.addStretch(); d.choice = None
    for i, b in enumerate(buttons):
        btn = Btn(b, kind="accent" if i == 0 else "soft", h=32)
        btn.clicked.connect(lambda _=False, b=b: (setattr(d, "choice", b), d.accept())); row.addWidget(btn)
    d.body.addLayout(row); d.exec(); return d.choice


_STD_BTNS = [
    (QMessageBox.Yes, "Yes"),
    (QMessageBox.Save, "Save"),
    (QMessageBox.Ok, "OK"),
    (QMessageBox.Discard, "Discard"),
    (QMessageBox.No, "No"),
    (QMessageBox.Close, "Close"),
    (QMessageBox.Cancel, "Cancel"),
]


def _anim_msgbox(kind, parent, title, text, buttons=QMessageBox.Ok, default=QMessageBox.NoButton):
    btns = [(flag, lab) for flag, lab in _STD_BTNS if buttons & flag]
    if not btns: btns = [(QMessageBox.Ok, "OK")]
    d = AnimatedDialog(parent, title, 460)
    top = QHBoxLayout(); top.setSpacing(14)
    top.addWidget(_AnimBadge(kind, 112), 0, Qt.AlignVCenter)
    lbl = QLabel(_stylize_rich(text, kind, hero=True)); lbl.setTextFormat(Qt.RichText); lbl.setWordWrap(True); top.addWidget(lbl, 1, Qt.AlignVCenter)
    d.body.addLayout(top)
    row = QHBoxLayout(); row.setSpacing(8); row.addStretch(); d._picked = btns[-1][0]
    for i, (flag, lab) in enumerate(btns):
        is_def = flag == default or (default == QMessageBox.NoButton and i == 0)
        btn = Btn(lab, kind="accent" if is_def else "soft", h=32)
        btn.clicked.connect(lambda _=False, fl=flag: (setattr(d, "_picked", fl), d.accept()))
        row.addWidget(btn)
    d.body.addLayout(row); d.exec(); return d._picked


def install_anim_dialogs():
    QMessageBox.warning = staticmethod(lambda p, t, s, b=QMessageBox.Ok, d=QMessageBox.NoButton: _anim_msgbox("caution", p, t, s, b, d))
    QMessageBox.critical = staticmethod(lambda p, t, s, b=QMessageBox.Ok, d=QMessageBox.NoButton: _anim_msgbox("caution", p, t, s, b, d))
    QMessageBox.question = staticmethod(lambda p, t, s, b=QMessageBox.Yes | QMessageBox.No, d=QMessageBox.NoButton: _anim_msgbox("ask", p, t, s, b, d))
    QMessageBox.information = staticmethod(lambda p, t, s, b=QMessageBox.Ok, d=QMessageBox.NoButton: _anim_msgbox("ask", p, t, s, b, d))


install_anim_dialogs()


class Toast(QLabel):
    def __init__(self, parent):
        super().__init__(parent); self.setObjectName("Toast"); self.setTextFormat(Qt.RichText); self.hide()
        self.eff = QGraphicsOpacityEffect(self); self.setGraphicsEffect(self.eff)
        self.anim = QPropertyAnimation(self.eff, b"opacity", self); self.anim.setDuration(220)
        self.anim.finished.connect(lambda: self.hide() if self.eff.opacity() < 0.05 else None)
        self.timer = QTimer(self); self.timer.setSingleShot(True); self.timer.timeout.connect(self._out)
    def show_msg(self, text, ms=1800):
        self.setText(_stylize_rich(text, "ask", hero=False)); self.adjustSize(); p = self.parent()
        self.move((p.width() - self.width()) // 2, p.height() - self.height() - 30); self.raise_(); self.show()
        self.anim.stop(); self.anim.setStartValue(self.eff.opacity() if self.isVisible() else 0.0); self.anim.setEndValue(1.0); self.anim.start()
        self.timer.start(ms)
    def _out(self):
        self.anim.stop(); self.anim.setStartValue(1.0); self.anim.setEndValue(0.0); self.anim.start()


COLOR_PRESETS = ["#ffffff", "#000000", "#8e8e93", "#3a3a3c", "#ff3b30", "#ff9500", "#ffcc00", "#34c759",
           "#00c2d1", "#30b0ff", "#007aff", "#5856d6", "#af52de", "#ff2d55", "#f5e6c8", "#7a4b2a"]


POPUP_QSS = """
QFrame#ColorPopup { background:#232327; border:1px solid #3a3a40; border-radius:10px; }
QLineEdit { background:#18181b; color:#e6e6e6; border:1px solid #3a3a40; border-radius:5px; padding:4px 6px; font-family:Consolas; }
QLineEdit:focus { border-color:#22d3ee; }
"""


class _SVBox(QWidget):
    def __init__(self, pop):
        super().__init__(pop); self.pop = pop; self.setFixedSize(232, 150); self.setCursor(Qt.CrossCursor)
    def paintEvent(self, e):
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing); r = QRectF(self.rect())
        clip = QPainterPath(); clip.addRoundedRect(r, 6, 6); p.setClipPath(clip)
        p.fillRect(r, QColor.fromHsvF(self.pop.h, 1, 1))
        g = QLinearGradient(r.topLeft(), r.topRight()); g.setColorAt(0, QColor(255, 255, 255, 255)); g.setColorAt(1, QColor(255, 255, 255, 0)); p.fillRect(r, g)
        g = QLinearGradient(r.topLeft(), r.bottomLeft()); g.setColorAt(0, QColor(0, 0, 0, 0)); g.setColorAt(1, QColor(0, 0, 0, 255)); p.fillRect(r, g)
        pt = QPointF(self.pop.s * r.width(), (1 - self.pop.v) * r.height())
        p.setBrush(Qt.NoBrush); p.setPen(QPen(QColor(0, 0, 0, 150), 3)); p.drawEllipse(pt, 6, 6)
        p.setPen(QPen(QColor("#ffffff"), 2)); p.drawEllipse(pt, 6, 6)
    def _at(self, pos):
        self.pop.s = min(1.0, max(0.0, pos.x() / self.width()))
        self.pop.v = 1 - min(1.0, max(0.0, pos.y() / self.height())); self.pop.sync()
    def mousePressEvent(self, e): self._at(e.position())
    def mouseMoveEvent(self, e): self._at(e.position())
    def mouseReleaseEvent(self, e): self.pop.commit()


class _HueBar(QWidget):
    def __init__(self, pop):
        super().__init__(pop); self.pop = pop; self.setFixedSize(232, 16); self.setCursor(Qt.PointingHandCursor)
    def paintEvent(self, e):
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing); r = QRectF(self.rect()).adjusted(0, 3, 0, -3)
        g = QLinearGradient(r.topLeft(), r.topRight())
        for i in range(7): g.setColorAt(i / 6, QColor.fromHsvF(min(i / 6, .9999), 1, 1))
        p.setPen(Qt.NoPen); p.setBrush(g); p.drawRoundedRect(r, 5, 5)
        x = min(self.width() - 7, max(7, self.pop.h * self.width()))
        p.setBrush(QColor.fromHsvF(self.pop.h, 1, 1)); p.setPen(QPen(QColor("#ffffff"), 2))
        p.drawEllipse(QPointF(x, self.height() / 2), 6, 6)
    def _at(self, pos): self.pop.h = min(.9999, max(0.0, pos.x() / self.width())); self.pop.sync()
    def mousePressEvent(self, e): self._at(e.position())
    def mouseMoveEvent(self, e): self._at(e.position())
    def mouseReleaseEvent(self, e): self.pop.commit()


class _ScreenShot(QWidget):
    """One full-screen layer showing a still picture of one screen, with a magnifier at the mouse. Part of ScreenDropper."""
    live = Signal(str); picked = Signal(str); cancelled = Signal()
    GRID = 11; CELL = 12                      # the magnifier shows GRID x GRID screen pixels, every one CELL pixels wide
    def __init__(self, screen, pm):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_DeleteOnClose); self.setMouseTracking(True); self.setCursor(Qt.CrossCursor); self.setFocusPolicy(Qt.StrongFocus)
        self.pm = pm; self.img = pm.toImage(); self.pt = None; self.setGeometry(screen.geometry())
    def _px(self, pos):
        """The screen pixel (in the picture's own pixels) under a position of this widget."""
        sx = self.img.width() / max(1.0, float(self.width())); sy = self.img.height() / max(1.0, float(self.height()))
        return min(self.img.width() - 1, max(0, int(pos.x() * sx))), min(self.img.height() - 1, max(0, int(pos.y() * sy)))
    def _hex(self, pos):
        x, y = self._px(pos); return self.img.pixelColor(x, y).name()
    def paintEvent(self, e):
        p = QPainter(self); p.drawPixmap(self.rect(), self.pm)
        if self.pt is None: return
        x, y = self._px(self.pt); half = self.GRID // 2; size = self.GRID * self.CELL
        ox = self.pt.x() + 22; oy = self.pt.y() + 22                      # the magnifier lies right / below the mouse, and flips at the screen edges
        if ox + size > self.width(): ox = self.pt.x() - 22 - size
        if oy + size + 24 > self.height(): oy = self.pt.y() - 22 - size - 24
        r = QRectF(ox, oy, size, size); clip = QPainterPath(); clip.addEllipse(r)
        p.save(); p.setClipPath(clip); p.setRenderHint(QPainter.SmoothPixmapTransform, False)
        p.fillRect(r, QColor(0, 0, 0)); p.drawImage(r, self.img, QRectF(x - half, y - half, self.GRID, self.GRID)); p.restore()
        p.setRenderHint(QPainter.Antialiasing); p.setBrush(Qt.NoBrush); p.setPen(QPen(QColor(0, 0, 0, 200), 3)); p.drawEllipse(r)
        p.setPen(QPen(QColor(255, 255, 255), 1.5)); p.drawEllipse(r)
        c = QRectF(ox + half * self.CELL, oy + half * self.CELL, self.CELL, self.CELL)                 # the pixel that will be taken
        p.setPen(QPen(QColor(0, 0, 0), 2)); p.drawRect(c); p.setPen(QPen(QColor(255, 255, 255), 1)); p.drawRect(c)
        hx = self.img.pixelColor(x, y).name(); lab = QRectF(ox + size / 2 - 38, oy + size + 4, 76, 18)
        p.setPen(Qt.NoPen); p.setBrush(QColor(0, 0, 0, 200)); p.drawRoundedRect(lab, 5, 5)
        f = QFont(self.font()); f.setPixelSize(12); f.setBold(True); p.setFont(f); p.setPen(QColor(255, 255, 255)); p.drawText(lab, Qt.AlignCenter, hx)
    def mouseMoveEvent(self, e):
        self.pt = e.position(); self.update(); self.live.emit(self._hex(self.pt))
    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton: self.picked.emit(self._hex(e.position()))
        else: self.cancelled.emit()
    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape: self.cancelled.emit()


class ScreenDropper(QObject):
    """Pick a colour from anywhere on the screen (any program, any monitor): a still picture of every screen is laid over it, with a
    magnifier at the mouse. Click = take the colour under the mouse, Esc / right click = cancel. Needs the system to allow screen capture."""
    live = Signal(str); picked = Signal(str); cancelled = Signal()
    def __init__(self):
        super().__init__(); self.layers = []; self._done = False
    def start(self):
        """False when no screen could be captured (then nothing is shown)."""
        for scr in QApplication.screens():
            try: pm = scr.grabWindow(0)
            except Exception: continue
            if pm.isNull(): continue
            w = _ScreenShot(scr, pm); w.live.connect(self.live); w.picked.connect(lambda c: self._end(c)); w.cancelled.connect(lambda: self._end(None)); self.layers.append(w)
        if not self.layers: return False
        for w in self.layers: w.show(); w.raise_()
        first = next((w for w in self.layers if w.geometry().contains(QCursor.pos())), self.layers[0]); first.activateWindow(); first.setFocus()
        return True
    def _end(self, color):
        if self._done: return
        self._done = True
        for w in self.layers: w.close()
        self.layers = []
        if color: self.picked.emit(color)
        else: self.cancelled.emit()


class _PipetteBtn(QPushButton):
    """A small eye-dropper button (drawn here, no icon file needed)."""
    def __init__(self):
        super().__init__(); self.setFixedSize(30, 26); self.setCursor(Qt.PointingHandCursor); self.setFocusPolicy(Qt.NoFocus); self.setToolTip("Pick a colour from the screen")
    def paintEvent(self, e):
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing); r = QRectF(self.rect()).adjusted(.5, .5, -.5, -.5)
        p.setPen(QPen(QColor("#22d3ee" if self.underMouse() else "#3a3a40"), 1)); p.setBrush(QColor("#2a2a30" if self.underMouse() else "#18181b")); p.drawRoundedRect(r, 5, 5)
        p.setPen(QPen(QColor("#e6e6e6"), 1.8, Qt.SolidLine, Qt.RoundCap)); c = r.center()
        p.drawLine(QPointF(c.x() - 5, c.y() + 5), QPointF(c.x() + 2, c.y() - 2))                        # the tube
        p.setPen(QPen(QColor("#e6e6e6"), 3.2, Qt.SolidLine, Qt.RoundCap)); p.drawLine(QPointF(c.x() + 1, c.y() - 3), QPointF(c.x() + 5, c.y() + 1))    # the bulb
        p.setPen(QPen(QColor("#e6e6e6"), 1.8, Qt.SolidLine, Qt.RoundCap)); p.drawLine(QPointF(c.x() - 5, c.y() + 5), QPointF(c.x() - 6, c.y() + 6))   # the tip


class ColorPopup(QFrame):
    live = Signal(str); picked = Signal(str)
    def __init__(self, color, parent):
        super().__init__(parent, Qt.Popup | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_DeleteOnClose); self.setObjectName("ColorPopup"); self.setStyleSheet(POPUP_QSS)
        c = QColor(color); self.h = max(0.0, c.hsvHueF()); self.s = c.hsvSaturationF(); self.v = c.valueF()
        v = QVBoxLayout(self); v.setContentsMargins(12, 12, 12, 12); v.setSpacing(10)
        self.sv = _SVBox(self); self.hue = _HueBar(self); v.addWidget(self.sv); v.addWidget(self.hue)
        row = QHBoxLayout(); row.setSpacing(8)
        self.sw = QLabel(); self.sw.setFixedSize(26, 26)
        self.hex = QLineEdit(); self.hex.setMaxLength(7); self.hex.editingFinished.connect(self._hex)
        self.pip = _PipetteBtn(); self.pip.clicked.connect(self._drop_start); self._dropper = None; self._before = None
        row.addWidget(self.sw); row.addWidget(self.hex, 1); row.addWidget(self.pip); v.addLayout(row)
        grid = QGridLayout(); grid.setSpacing(6)
        for i, col in enumerate(COLOR_PRESETS):
            b = QToolButton(); b.setFixedSize(22, 22); b.setCursor(Qt.PointingHandCursor)
            b.setStyleSheet(f"QToolButton{{background:{col};border:1px solid #44444a;border-radius:4px;}}"
                            f"QToolButton:hover{{border:2px solid #ffffff;}}")
            b.clicked.connect(lambda _=False, col=col: self.set_hex(col, True)); grid.addWidget(b, i // 8, i % 8)
        v.addLayout(grid); self.sync(emit=False)
    def color(self): return QColor.fromHsvF(self.h, self.s, self.v).name()
    def sync(self, emit=True):
        c = self.color(); self.sw.setStyleSheet(f"background:{c};border:1px solid #55555c;border-radius:5px;")
        if not self.hex.hasFocus(): self.hex.setText(c)
        self.sv.update(); self.hue.update()
        if emit: self.live.emit(c)
    def set_hex(self, h, commit=False):
        c = QColor(h)
        if not c.isValid(): return
        hh = c.hsvHueF(); self.h = self.h if hh < 0 else hh; self.s = c.hsvSaturationF(); self.v = c.valueF()
        self.sync()
        if commit: self.commit()
    def _hex(self):
        t = self.hex.text().strip(); self.set_hex(t if t.startswith("#") else "#" + t, True)
    def commit(self): self.picked.emit(self.color())
    # ---- the eye-dropper: the popup steps aside while the whole screen is shown, then comes back with the colour ----
    def _drop_start(self):
        self._before = self.color(); self.hide(); QTimer.singleShot(90, self._drop_go)           # a moment for the popup to disappear before the screen is captured
    def _drop_go(self):
        d = ScreenDropper(); self._dropper = d
        d.live.connect(self.live); d.picked.connect(self._drop_picked); d.cancelled.connect(self._drop_cancel)
        if not d.start(): self._drop_cancel()
    def _drop_picked(self, c):
        self._dropper = None; self.set_hex(c, True); self.show()
    def _drop_cancel(self):
        self._dropper = None
        if self._before: self.live.emit(self._before)
        self.show()


def open_color_popup(anchor, color, on_live, on_picked, at_cursor=False):
    """The program's colour window under `anchor` (or at the mouse). Everything that picks a colour goes through this one window."""
    pop = ColorPopup(color, anchor.window())
    pop.live.connect(on_live); pop.picked.connect(on_picked); pop.adjustSize()
    if at_cursor: g = QCursor.pos() + QPoint(8, 8); scr = (QApplication.screenAt(QCursor.pos()) or QApplication.primaryScreen()).availableGeometry(); top = g.y() - 16
    else: g = anchor.mapToGlobal(QPoint(0, anchor.height() + 4)); scr = anchor.screen().availableGeometry(); top = anchor.mapToGlobal(QPoint(0, 0)).y()
    x = max(scr.left() + 4, min(g.x(), scr.right() - pop.width() - 4))
    y = g.y() if g.y() + pop.height() < scr.bottom() else max(scr.top() + 4, top - pop.height() - 4)
    pop.move(x, y); pop.show(); return pop


class ColorButton(QPushButton):
    changed = Signal(str)
    def __init__(self, c="#ffffff"):
        super().__init__(); self.setFixedSize(46, 24); self.setFocusPolicy(Qt.NoFocus)
        self.setCursor(Qt.PointingHandCursor); self.c = "#ffffff"; self.set(c); self.clicked.connect(self.pick)
    def set(self, c):
        q = QColor(c); self.c = q.name() if q.isValid() else "#ffffff"; self.update()
    def paintEvent(self, e):   # วาดเอง ไม่ใช้ stylesheet จึงไม่ลามไปที่ widget ลูก
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing); r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        p.setPen(QPen(QColor("#ffffff" if self.underMouse() else "#4a4a52"), 1)); p.setBrush(QColor(self.c))
        rad = min(float(UI.get("ui_radius", 16)), r.height() / 2.0)
        p.drawRoundedRect(r, rad, rad)
    def pick(self): open_color_popup(self, self.c, self._live, self._picked)
    def _live(self, c): self.c = c; self.update()
    def _picked(self, c): self.set(c); self.changed.emit(c)


class PathEdit(QWidget):
    def __init__(self, path):
        super().__init__(); lay = QHBoxLayout(self); lay.setContentsMargins(0, 0, 0, 0)
        self.e = TextField(path); b = Btn("", "folder_open", "soft", "Choose a folder", None, h=30); b.setFixedWidth(40); lay.addWidget(self.e, 1); lay.addWidget(b)
        b.clicked.connect(lambda: (lambda d: self.e.setText(d) if d else None)(QFileDialog.getExistingDirectory(self, "Choose folder", self.e.text())))
    def text(self): return self.e.text().strip()


def _clamp_f(v): return max(-0.2, min(1.2, v))


class CurveEditor(QWidget):
    changed = Signal()
    COLORS = {"m": "#e6eeff", "r": "#ff5a6a", "g": "#4ade80", "b": "#5aa2ff"}
    def __init__(self):
        super().__init__(); self.curves = copy.deepcopy(DEFAULT_CURVE); self.ch = "m"; self.drag = None
        self.setMinimumHeight(200)
    def area(self):
        s = max(40, min(self.width(), self.height()) - 16); return QRectF((self.width() - s) / 2, 8, s, s)
    def to_w(self, x, y): a = self.area(); return QPointF(a.left() + x * a.width(), a.bottom() - y * a.height())
    def to_n(self, p):
        a = self.area()
        return min(1, max(0, (p.x() - a.left()) / a.width())), min(1, max(0, (a.bottom() - p.y()) / a.height()))
    def paintEvent(self, e):
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing); a = self.area(); box = a.adjusted(-6, -6, 6, 6)
        p.setPen(QPen(QColor("#2c2c33"), 1)); p.setBrush(QColor("#17171b")); p.drawRoundedRect(box, 12, 12)
        p.setPen(QPen(QColor("#25252b"), 1))
        for i in range(1, 4):
            p.drawLine(QPointF(a.left() + a.width() * i / 4, a.top()), QPointF(a.left() + a.width() * i / 4, a.bottom()))
            p.drawLine(QPointF(a.left(), a.top() + a.height() * i / 4), QPointF(a.right(), a.top() + a.height() * i / 4))
        p.setPen(QPen(QColor("#3a3a44"), 1, Qt.DashLine)); p.drawLine(a.bottomLeft(), a.topRight())
        xs = np.linspace(0, 1, 65)
        for ch in ("r", "g", "b", "m"):
            if ch == self.ch or self.curves[ch] == IDENT: continue
            self._draw(p, ch, xs, 1.6, 80)
        self._draw(p, self.ch, xs, 3, 255)
        for x, y in self.curves[self.ch]:
            q = self.to_w(x, y); col = QColor(self.COLORS[self.ch]); glow = QColor(col); glow.setAlpha(60)
            p.setPen(Qt.NoPen); p.setBrush(glow); p.drawEllipse(q, 10, 10); p.setBrush(QColor("#ffffff")); p.setPen(QPen(col, 2.4)); p.drawEllipse(q, 5.5, 5.5)
    def _draw(self, p, ch, xs, w, alpha):
        ys = curve_eval(self.curves[ch], xs); col = QColor(self.COLORS[ch]); col.setAlpha(alpha)
        path = QPainterPath(self.to_w(xs[0], ys[0]))
        for x, y in zip(xs[1:], ys[1:]): path.lineTo(self.to_w(x, y))
        p.setPen(QPen(col, w)); p.setBrush(Qt.NoBrush); p.drawPath(path)
    def mousePressEvent(self, e):
        pts = self.curves[self.ch]; pos = e.position()
        for i, (x, y) in enumerate(pts):
            q = self.to_w(x, y)
            if math.hypot(q.x() - pos.x(), q.y() - pos.y()) < 9:
                if e.button() == Qt.RightButton and 0 < i < len(pts) - 1:
                    pts.pop(i); self.update(); self.changed.emit(); return
                self.drag = i; return
        if e.button() == Qt.LeftButton:
            x, y = self.to_n(pos); idx = next((i for i, pt in enumerate(pts) if pt[0] > x), len(pts))
            pts.insert(idx, [x, y]); self.drag = idx; self.update(); self.changed.emit()
    def mouseMoveEvent(self, e):
        if self.drag is None: return
        pts = self.curves[self.ch]; i = self.drag; x, y = self.to_n(e.position())
        lo = pts[i - 1][0] + 0.01 if i > 0 else 0.0; hi = pts[i + 1][0] - 0.01 if i < len(pts) - 1 else 1.0
        pts[i] = [min(hi, max(lo, x)), y]; self.update(); self.changed.emit()
    def mouseReleaseEvent(self, e): self.drag = None


class EaseEditor(QWidget):
    changed = Signal(object)
    def __init__(self):
        super().__init__(); self.e = [0, 0, 1, 1]; self.drag = None; self.color = None; self.setMinimumHeight(190)
        self._ph = 0.0; self._last_step = None
        try:
            _hz = max(30, min(360, int(QApplication.primaryScreen().refreshRate() or 60)))
        except Exception: _hz = 60
        self._tm = QTimer(self); self._tm.setInterval(max(1, int(round(1000 / _hz)))); self._tm.timeout.connect(self._step)

    def _step(self):
        import time as _t
        now = _t.monotonic()
        dt = (now - self._last_step) if self._last_step is not None else 0.016
        self._last_step = now
        self._ph = (self._ph + dt / 1.10) % 1.0
        self.update()

    def set_e(self, e):
        self.e = copy.deepcopy(e) if isinstance(e, dict) else list(e)
        self.update()
    def mode(self): return self.e.get("mode", "bezier") if isinstance(self.e, dict) else "bezier"
    def area(self): return QRectF(self.rect()).adjusted(18, 14, -18, -34)
    def m(self, x, y): a = self.area(); return QPointF(a.left() + x * a.width(), a.bottom() - (y + .4) / 1.8 * a.height())
    def um(self, p):
        a = self.area()
        return min(1.0, max(0.0, (p.x() - a.left()) / max(1.0, a.width()))), min(1.4, max(-.4, (a.bottom() - p.y()) / max(1.0, a.height()) * 1.8 - .4))
    def showEvent(self, ev): self._last_step = None; self._tm.start()
    def hideEvent(self, ev): self._tm.stop()

    def _handles(self):
        """Return interactive yellow handle positions [(QPointF, tag)] for current curve mode."""
        m = self.mode()
        if m == "bezier":
            x1, y1, x2, y2 = self.e
            return [(self.m(x1, y1), 0), (self.m(x2, y2), 1)]
        if m == "bounce":
            b = float(self.e.get("bounces", 4))
            dec = float(self.e.get("decay", 0.52))
            hx = min(0.95, max(0.08, (b - 1.0) / 11.0))
            return [(self.m(hx, dec), 0)]
        if m == "elastic":
            fr = float(self.e.get("freq", 3.0))
            amp = float(self.e.get("amp", 1.0))
            hx = min(0.95, max(0.08, (fr - 1.0) / 7.0))
            return [(self.m(hx, min(1.35, max(0.15, amp))), 0)]
        if m == "cycle":
            cyc = max(0.5, float(self.e.get("cycles", 3.0)))
            ce = self.e.get("e", [0.42, 0.0, 0.58, 1.0])
            span = 1.0 / max(1.0, cyc * (2.0 if self.e.get("wave", "pingpong") == "pingpong" else 1.0))
            return [(self.m(ce[0] * span, ce[1]), 0), (self.m(ce[2] * span, ce[3]), 1)]
        if m == "step":
            st = float(self.e.get("steps", 4))
            hx = min(0.95, max(0.05, (st - 1.0) / 15.0))
            return [(self.m(hx, 0.5), 0)]
        if m == "free":
            pts = self.e.get("pts", [[0.0, 0.0], [1.0, 1.0]])
            return [(self.m(p[0], p[1]), i) for i, p in enumerate(pts)]
        return []

    def paintEvent(self, ev):
        from .core import bezier_ease
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing); box = QRectF(self.rect()).adjusted(2, 2, -2, -2); acc = QColor(self.color or UI["ui_accent"])
        if not self.isEnabled(): p.setOpacity(0.35)
        p.setPen(QPen(QColor("#2c2c33"), 1)); p.setBrush(QColor("#111116")); p.drawRoundedRect(box, 12, 12)
        p.setPen(QPen(QColor("#23232b"), 1))
        for i in range(1, 4): p.drawLine(self.m(i / 4, -.4), self.m(i / 4, 1.4))
        p.drawLine(self.m(0, 0.5), self.m(1, 0.5))
        p.setPen(QPen(QColor("#2f2f39"), 1, Qt.DashLine)); p.drawLine(self.m(0, 0), self.m(1, 1)); p.drawLine(self.m(0, 1), self.m(1, 0))
        p.setPen(QPen(QColor("#3a3a46"), 1, Qt.DashLine)); p.setBrush(Qt.NoBrush); p.drawRect(QRectF(self.m(0, 1), self.m(1, 0)))

        # Sample curve across 0..1
        N = 120
        pts = [self.m(i / N, bezier_ease(self.e, i / N)) for i in range(N + 1)]
        path = QPainterPath(pts[0])
        for pt in pts[1:]: path.lineTo(pt)
        fill = QPainterPath(path); fill.lineTo(self.m(1, 0)); fill.lineTo(self.m(0, 0))
        g = QLinearGradient(0, self.area().top(), 0, self.area().bottom()); ca = QColor(acc); ca.setAlpha(65); cb = QColor(acc); cb.setAlpha(0)
        g.setColorAt(0, ca); g.setColorAt(1, cb); p.setPen(Qt.NoPen); p.setBrush(g); p.drawPath(fill)

        # Handle guide lines for bezier / cycle
        m = self.mode()
        if m == "bezier":
            x1, y1, x2, y2 = self.e
            p.setPen(QPen(QColor("#6a6a78"), 1.2)); p.drawLine(self.m(0, 0), self.m(x1, y1)); p.drawLine(self.m(1, 1), self.m(x2, y2))
        elif m == "cycle":
            hs = self._handles()
            cyc = max(0.5, float(self.e.get("cycles", 3.0)))
            span = 1.0 / max(1.0, cyc * (2.0 if self.e.get("wave", "pingpong") == "pingpong" else 1.0))
            p.setPen(QPen(QColor("#6a6a78"), 1.1)); p.drawLine(self.m(0, 0), hs[0][0]); p.drawLine(self.m(span, 1), hs[1][0])

        p.setPen(QPen(acc, 2.8, Qt.SolidLine, Qt.RoundCap)); p.setBrush(Qt.NoBrush); p.drawPath(path)

        # Endpoints + interactive yellow handles
        for ep in (self.m(0, 0), self.m(1, 1)):
            p.setPen(QPen(QColor("#d0d0dc"), 1.5)); p.setBrush(QColor("#ffffff")); p.drawEllipse(ep, 4.0, 4.0)
        for q, _tag in self._handles():
            gl = QColor("#ffd166"); gl.setAlpha(70); p.setPen(Qt.NoPen); p.setBrush(gl); p.drawEllipse(q, 10, 10)
            p.setBrush(QColor("#ffffff")); p.setPen(QPen(QColor("#ffd166"), 2.3)); p.drawEllipse(q, 5.0, 5.0)

        # Animated ball
        HOLD = 0.10; ph = self._ph
        k = 0.0 if ph < HOLD else (1.0 if ph > (1.0 - HOLD) else (ph - HOLD) / (1.0 - 2 * HOLD))
        yy = bezier_ease(self.e, k)
        tr = QRectF(box.left() + 16, box.bottom() - 15, box.width() - 32, 4)
        p.setPen(Qt.NoPen); p.setBrush(QColor("#2c2c33")); p.drawRoundedRect(tr, 2, 2)
        p.setBrush(acc); p.drawEllipse(QPointF(tr.left() + _clamp_f(yy) * tr.width(), tr.center().y()), 6, 6)

    def mousePressEvent(self, e):
        if not self.isEnabled(): return
        pos = e.position()
        hs = self._handles()
        if hs:
            d, tag = min((math.hypot(q.x() - pos.x(), q.y() - pos.y()), tag) for q, tag in hs)
            if d < 18:
                if e.button() == Qt.RightButton and self.mode() == "free":
                    pts = self.e.get("pts", [])
                    if 0 < tag < len(pts) - 1:
                        pts.pop(tag); self.update(); self.changed.emit(copy.deepcopy(self.e))
                    return
                self.drag = tag; return
        if e.button() == Qt.LeftButton and self.mode() == "free":
            x, y = self.um(pos)
            pts = self.e.setdefault("pts", [[0.0, 0.0], [1.0, 1.0]])
            pts.append([round(x, 3), round(y, 3)])
            pts.sort(key=lambda pt: pt[0])
            self.drag = next((i for i, pt in enumerate(pts) if abs(pt[0] - round(x, 3)) < 1e-4 and abs(pt[1] - round(y, 3)) < 1e-4), None)
            self.update(); self.changed.emit(copy.deepcopy(self.e))

    def mouseMoveEvent(self, e):
        if self.drag is None: return
        x, y = self.um(e.position())
        m = self.mode()
        if m == "bezier":
            self.e[self.drag * 2] = round(x, 3); self.e[self.drag * 2 + 1] = round(y, 3)
        elif m == "bounce":
            self.e["bounces"] = max(1, min(12, int(round(1.0 + x * 11.0))))
            self.e["decay"] = round(min(0.95, max(0.15, y)), 2)
        elif m == "elastic":
            self.e["freq"] = round(max(1.0, min(8.0, 1.0 + x * 7.0)), 1)
            self.e["amp"] = round(min(1.5, max(0.2, y)), 2)
        elif m == "cycle":
            cyc = max(0.5, float(self.e.get("cycles", 3.0)))
            span = 1.0 / max(1.0, cyc * (2.0 if self.e.get("wave", "pingpong") == "pingpong" else 1.0))
            ce = list(self.e.get("e", [0.42, 0.0, 0.58, 1.0]))
            ce[self.drag * 2] = round(min(1.0, max(0.0, x / max(1e-4, span))), 3)
            ce[self.drag * 2 + 1] = round(y, 3)
            self.e["e"] = ce
        elif m == "step":
            self.e["steps"] = max(1, min(16, int(round(1.0 + x * 15.0))))
        elif m == "free":
            pts = self.e.get("pts", [[0.0, 0.0], [1.0, 1.0]])
            i = self.drag
            if 0 <= i < len(pts):
                if i == 0: pts[0] = [0.0, round(y, 3)]
                elif i == len(pts) - 1: pts[-1] = [1.0, round(y, 3)]
                else:
                    lo = pts[i - 1][0] + 0.01; hi = pts[i + 1][0] - 0.01
                    pts[i] = [round(min(hi, max(lo, x)), 3), round(y, 3)]
        self.update(); self.changed.emit(copy.deepcopy(self.e) if isinstance(self.e, dict) else list(self.e))

    def mouseReleaseEvent(self, e): self.drag = None
