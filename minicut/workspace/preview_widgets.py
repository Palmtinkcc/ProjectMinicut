"""Previews, so nothing has to be tried blind: the effect gallery shows every effect applied to the picture on screen, and the
sound card shows the waveform of the clip and plays just that clip (with its effects) when you press Listen."""
from ..shared.deps import *
from ..shared.icons import *
from ..shared.core import *
from ..shared.ui import *
from ..render.effects import FX, FX_CATS, new_effect, apply_effects
import hashlib, math
from ..render import fxcache


def sample_frame(app, w=200):
    """A small BGRA picture to try effects on: what the viewport shows now, or a test card when it shows nothing."""
    img = getattr(getattr(app, "viewport", None), "img", None); arr = None
    if isinstance(img, np.ndarray) and img.ndim == 3 and img.shape[0] > 4: arr = img
    elif isinstance(img, QImage) and not img.isNull():
        q = img.convertToFormat(QImage.Format_RGBA8888); a = np.frombuffer(q.constBits(), np.uint8).reshape(q.height(), q.bytesPerLine() // 4, 4)[:, :q.width()]
        arr = cv2.cvtColor(a.copy(), cv2.COLOR_RGBA2BGRA)
    if arr is None and app is None: arr = fxcache.test_card(w).copy()
    if arr is None:
        h = int(w * 9 / 16); arr = np.zeros((h, w, 4), np.uint8); xs = np.linspace(0, 255, w, dtype=np.uint8)
        arr[..., 0] = xs[None, :]; arr[..., 1] = np.linspace(255, 40, h, dtype=np.uint8)[:, None]; arr[..., 2] = 255 - xs[None, :]; arr[..., 3] = 255
        cv2.circle(arr, (w // 2, h // 2), h // 3, (255, 255, 255, 255), -1); cv2.rectangle(arr, (8, 8), (w // 4, h // 3), (30, 30, 30, 255), -1)
    h0, w0 = arr.shape[:2]; s = w / float(w0); arr = cv2.resize(arr, (w, max(2, int(h0 * s))), interpolation=cv2.INTER_AREA)
    if arr.shape[2] == 3: arr = np.dstack([arr, np.full(arr.shape[:2], 255, np.uint8)])
    return np.ascontiguousarray(arr)


def bgra_pixmap(arr):
    rgba = cv2.cvtColor(arr, cv2.COLOR_BGRA2RGBA); h, w = rgba.shape[:2]
    return QPixmap.fromImage(QImage(rgba.data, w, h, w * 4, QImage.Format_RGBA8888).copy())


def text_preview(effects, w=200):
    """A sample word with text effects on a dark card."""
    from ..render.renderer import render_text, text_at
    c = {"kind": "text", "text": "Text", "font": QApplication.font().family(), "fsize": 56, "tcolor": "#ffffff", "stroke": 0,
         "scolor": "#000000", "bold": True, "effects": effects}
    img = render_text(text_at(c, 0.0), 1.0); h = int(w * 9 / 16); out = np.zeros((h, w, 4), np.uint8); out[...] = (40, 34, 34, 255)
    s = min(1.0, (w - 12) / img.shape[1], (h - 12) / img.shape[0])
    if s < 1: img = cv2.resize(img, (max(1, int(img.shape[1] * s)), max(1, int(img.shape[0] * s))), interpolation=cv2.INTER_AREA)
    ih, iw = img.shape[:2]; y, x = (h - ih) // 2, (w - iw) // 2; a = img[..., 3:4] / 255.0
    out[y:y + ih, x:x + iw, :3] = (out[y:y + ih, x:x + iw, :3] * (1 - a) + img[..., :3] * a).astype(np.uint8)
    return bgra_pixmap(out)


def fx_preview(app, effects, base=None, w=200):
    """The sample picture with a list of effect layers applied."""
    if effects and all(FX.get(e.get("type"), {}).get("cat") == "Text" for e in effects): return text_preview(effects, w)
    base = sample_frame(app, w) if base is None else base; pw = app.proj.w if app.proj else 1920
    c = {"effects": effects, "kind": "video"}
    try: out = apply_effects(c, base.copy(), k=base.shape[1] / float(pw), lt=0.0, fast=True)
    except Exception as ex: print("[preview]", ex); out = base
    return bgra_pixmap(out)


# ========================================================= effect gallery ===============================================
def fx_motion(typ):
    """A function t (seconds) -> pixmap that shows what the effect does, for the card under the mouse.
    Effects with Progress: it runs 0 > 100 > 0. Effects that move by themselves: they play. Still effects: a line wipes
    the result over the plain picture, again and again. Effects that change nothing at their start values: the first slider runs."""
    spec = FX[typ]; e = new_effect(typ); swing = lambda t: 0.5 - 0.5 * math.cos(t * math.pi / 1.4)          # 0 > 1 > 0 in 2.8 s
    if spec["cat"] == "Text":
        nums = [q for q in spec["params"] if q[2] == "float" and q[0] != "seed"]
        key = next((q[0] for q in nums if q[0] in ("progress", "phase", "amount", "angle")), nums[0][0] if nums else None)
        full = e["p"].get(key, 0)
        def text(t):
            if key: e["p"][key] = 100 * swing(t) if key == "progress" else 360 * t / 2.8 if key == "phase" else full * swing(t)
            return text_preview([e])
        return text
    base = fxcache.test_card(); k = base.shape[1] / fxcache.BASE_W
    def run(lt):
        try:
            out = apply_effects({"effects": [e], "kind": "video"}, base.copy(), k=k, lt=lt, fast=True)
            if out.shape[2] == 3: out = np.dstack([out, np.full(out.shape[:2], 255, np.uint8)])
            return np.ascontiguousarray(out) if out.shape == base.shape else base
        except Exception: return base
    def sweep(key, lo, hi):
        def frame(t): e["p"][key] = lo + (hi - lo) * swing(t); return bgra_pixmap(run(t))
        return frame
    nums = [prm for prm in spec["params"] if prm[2] in ("float", "int")]
    if any(prm[0] == "progress" for prm in nums): return sweep("progress", 0.0, 100.0)
    after = run(0.0)
    if any(cv2.absdiff(after, run(lt)).mean() > 0.5 for lt in (0.37, 0.91)): return lambda t: bgra_pixmap(run(t))
    if cv2.absdiff(after, base).mean() < 0.5 and nums: return sweep(nums[0][0], nums[0][4], nums[0][5])
    def wipe(t):
        x = int(base.shape[1] * min(1.0, (t % 2.2) / 1.6)); out = base.copy(); out[:, :x] = after[:, :x]          # holds "after" for a moment
        if 0 < x < base.shape[1]: out[:, max(0, x - 1):x + 1] = (255, 255, 255, 255)
        return bgra_pixmap(out)
    return wipe


class _HelpTip(QLabel):
    """Small themed note with an effect's description: shown while Shift is held over a card, fades and slides in and out."""
    def __init__(self, parent):
        super().__init__(parent); c = pal(); self.setWordWrap(True); self.setAttribute(Qt.WA_TransparentForMouseEvents); self.tile = None
        self.setStyleSheet("background:%s;color:%s;border:1px solid %s;border-radius:10px;padding:6px 9px;font-size:11px;" % (c["field"], c["text"], c["accent"]))
        fx = QGraphicsOpacityEffect(self); fx.setOpacity(0.0); self.setGraphicsEffect(fx)
        self.fade = QPropertyAnimation(fx, b"opacity", self); self.slide = QPropertyAnimation(self, b"pos", self)
        for a in (self.fade, self.slide): a.setDuration(140); a.setEasingCurve(QEasingCurve.OutCubic)
        self.fade.finished.connect(lambda: self.tile is None and self.hide()); self.hide()
    def show_for(self, tile, text):
        if self.tile is tile: return
        self.tile = tile; self.fade.stop(); self.slide.stop(); self.setText(text); w = tile.width() - 12; self.setFixedSize(w, self.heightForWidth(w))
        at = tile.mapTo(self.parentWidget(), QPoint(6, tile.height() + 2))          # under the card, so its picture stays visible
        if at.y() + self.height() > self.parentWidget().height() - 4: at.setY(at.y() - tile.height() - self.height() - 4)
        self.slide.setStartValue(at + QPoint(0, 6)); self.slide.setEndValue(at); self.move(at + QPoint(0, 6)); self.show(); self.raise_()
        self.fade.setStartValue(self.graphicsEffect().opacity()); self.fade.setEndValue(1.0); self.fade.start(); self.slide.start()
    def dismiss(self):
        if self.tile is None: return
        self.tile = None; self.fade.stop(); self.slide.stop()
        self.fade.setStartValue(self.graphicsEffect().opacity()); self.fade.setEndValue(0.0); self.slide.setStartValue(self.pos()); self.slide.setEndValue(self.pos() + QPoint(0, 6))
        self.fade.start(); self.slide.start()


class _Tile(QWidget):
    clicked = Signal(str)
    hovered = Signal(str, bool)
    def __init__(self, typ, title, pm=None):
        super().__init__(); self.typ, self.title, self.pm = typ, title, pm; self.setFixedSize(180, 138); self.setCursor(Qt.PointingHandCursor); self._h = False; self.live = None; self.setMouseTracking(True)
    def setPixmap(self, pm): self.pm = pm; self.update()
    def enterEvent(self, e): self._h = True; self.update(); self.hovered.emit(self.typ, True)
    def leaveEvent(self, e): self._h = False; self.live = None; self.update(); self.hovered.emit(self.typ, False)
    def paintEvent(self, e):
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing); p.setRenderHint(QPainter.SmoothPixmapTransform); c = pal(); r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        p.setPen(QPen(QColor(c["accent"] if self._h else c["line"]), 2 if self._h else 1)); p.setBrush(QColor(c["field_h"] if self._h else c["field"])); p.drawRoundedRect(r, 16, 16)
        box = QRectF(6, 6, 168, 100); clip = QPainterPath(); clip.addRoundedRect(box, 12, 12); p.save(); p.setClipPath(clip)
        shown = self.live or self.pm
        if shown is not None:
            z = 1.0
            pm = shown.scaled(int(168 * z), int(100 * z), Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
            p.drawPixmap(6, 6, pm, (pm.width() - 168) // 2, (pm.height() - 100) // 2, 168, 100)
        else: p.fillRect(box, QColor(255, 255, 255, 14))        # the picture is made when the tile is on screen
        p.restore()
        if self._h:
            p.setPen(Qt.NoPen); p.setBrush(QColor(c["accent"])); p.drawEllipse(QPointF(158, 22), 11, 11)
            p.setPen(QPen(QColor("#06121a"), 2.2, Qt.SolidLine, Qt.RoundCap)); p.drawLine(QPointF(153, 22), QPointF(163, 22)); p.drawLine(QPointF(158, 17), QPointF(158, 27))
        p.setPen(QColor(c["accent"] if self._h else c["text"])); p.setFont(_f(13, True)); p.drawText(QRectF(8, 109, 164, 24), Qt.AlignCenter, p.fontMetrics().elidedText(self.title, Qt.ElideRight, 160))
    dragged = Signal(str)
    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton: self._press = e.position().toPoint()
    def mouseMoveEvent(self, e):
        pr = getattr(self, "_press", None)
        if pr is not None and (e.buttons() & Qt.LeftButton) and (e.position().toPoint() - pr).manhattanLength() >= QApplication.startDragDistance():
            self._press = None; self.dragged.emit(self.typ)          # the picker starts the drag (a tile in a popup that closes must not own it)
    def mouseReleaseEvent(self, e):
        pr = getattr(self, "_press", None); self._press = None
        if e.button() == Qt.LeftButton and pr is not None: self.clicked.emit(self.typ)


def _clamp(v, lo, hi): return max(lo, min(hi, v))


def _f(px, bold=False):
    f = QFont(QApplication.font()); f.setPixelSize(px); f.setBold(bold); return f


_PREVIEW_CACHE = OrderedDict()          # (effect, picture) -> pixmap: opening the gallery again is instant


FEATURED = ("adjust", "bw", "glow", "blur", "vignette", "glitch", "rgbglitch", "vcr", "shake", "chromab", "bokeh", "dissolve")


class EffectPicker(QFrame):
    """Popup with the effects as pictures of themselves on your current frame: categories on the left, a search box on top,
    three effects per row (four in Text mode). The pictures are made only for the tiles on screen. Click one to add it."""
    picked = Signal(str)
    COLS = 3
    def __init__(self, app, parent):
        super().__init__(parent, Qt.Popup | Qt.FramelessWindowHint); self.setAttribute(Qt.WA_DeleteOnClose); c = pal(); self.app = app
        self.setStyleSheet("QFrame#Pick{background:%s;border:1px solid %s;border-radius:12px;}" % (c["card"], c["line"])); self.setObjectName("Pick")
        # Use a stable test card rather than the live timeline frame, allowing previews to be reused across projects.
        self.base = sample_frame(None, 200); self.sig = hashlib.sha256(self.base[::3, ::3].tobytes()).hexdigest(); self.cat = "All"; fxcache.prune()
        self.text_mode = False
        self.media_cats = ["Featured"] + [x for x in FX_CATS if any(sp["cat"] == x for sp in FX.values())] + sorted({sp["cat"] for sp in FX.values()} - set(FX_CATS) - {"Text"})
        self.cats = self.media_cats
        v = QVBoxLayout(self); v.setContentsMargins(16, 16, 16, 16); v.setSpacing(12); head = QHBoxLayout(); head.setSpacing(10)
        t = label("Effects", False, 18); t.setStyleSheet(t.styleSheet() + "font-weight:700;"); head.addWidget(t); head.addSpacing(10)
        clip = app.sel_clip(); self.mode_btns = []
        for i, name in enumerate(("Media", "Text")):
            b = QPushButton(name); b.setCheckable(True); b.setChecked(i == 0); b.setFixedHeight(30); b.setFocusPolicy(Qt.NoFocus); b.setCursor(Qt.PointingHandCursor)
            b.setStyleSheet("QPushButton{background:%s;color:%s;border:none;border-radius:15px;padding:0 20px;font-size:13px;font-weight:700;}QPushButton:checked{background:%s;color:#06121a;}QPushButton:disabled{color:#666a72;}" % (c["field"], c["text"], c["accent"]))
            b.clicked.connect(lambda _=False, m=bool(i): self._set_mode(m)); head.addWidget(b); self.mode_btns.append(b)
        if not clip or clip.get("kind") != "text": self.mode_btns[1].setEnabled(False); self.mode_btns[1].setToolTip("Select a text clip first")
        self.search = QLineEdit(); self.search.setPlaceholderText("Search effects\u2026"); self.search.setClearButtonEnabled(True); self.search.setFixedHeight(30); self.search.setMinimumWidth(200)
        self.search.setStyleSheet("QLineEdit{background:%s;border:1px solid %s;border-radius:15px;padding:0 14px;color:%s;font-size:13px;}QLineEdit:focus{border:1px solid %s;}" % (c["field"], c["line"], c["text"], c["accent"]))
        head.addWidget(self.search, 1); v.addLayout(head); body = QHBoxLayout(); body.setSpacing(10)
        self.catlist = QListWidget(); self.catlist.setFixedWidth(180); self.catlist.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff); self.catlist.setFocusPolicy(Qt.NoFocus); self.catlist.setFrameShape(QFrame.NoFrame)
        self.catlist.setStyleSheet("QListWidget{background:transparent;border:none;outline:none;}QListWidget::item{padding:8px 14px;margin-bottom:2px;border-radius:15px;color:%s;font-size:13px;}"
                                   "QListWidget::item:hover{background:%s;}QListWidget::item:selected{background:%s;color:#06121a;}" % (c["text"], c["field_h"], c["accent"]))
        self.catlist.addItem("All")
        for x in self.cats: self.catlist.addItem(x)
        self.catlist.setCurrentRow(1); body.addWidget(self.catlist)
        self.sa = QScrollArea(); self.sa.setWidgetResizable(True); self.sa.setFrameShape(QFrame.NoFrame); self.sa.setStyleSheet("background:transparent;")
        self.host = QWidget(); self.host.setStyleSheet("background:transparent;"); self.grid = QGridLayout(self.host); self.grid.setSpacing(10); self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setAlignment(Qt.AlignTop | Qt.AlignLeft); self.sa.setWidget(self.host); body.addWidget(self.sa, 1); v.addLayout(body, 1)
        self.none = label("No effect matches", True, 12); self.none.hide(); v.addWidget(self.none)
        self.sa.verticalScrollBar().setStyleSheet("QScrollBar:vertical{background:transparent;width:8px;}QScrollBar::handle:vertical{background:%s;border-radius:4px;min-height:40px;}QScrollBar::add-line,QScrollBar::sub-line{height:0;}" % c["field_h"])
        self.catlist.verticalScrollBar().setStyleSheet(self.sa.verticalScrollBar().styleSheet())
        self.tiles = {}
        for typ, sp in FX.items():
            tl = _Tile(typ, sp["title"]); tl.clicked.connect(self._pick); tl.dragged.connect(self._drag_fx); tl.hovered.connect(self._hover); tl.setParent(self.host); tl.hide(); self.tiles[typ] = tl
        self._anim = None; self._at = QTimer(self); self._at.setSingleShot(True); self._at.timeout.connect(self._animate); self._clock = QElapsedTimer()
        self.tip = _HelpTip(self); self._tip_typ = None; self._keys = QTimer(self); self._keys.setInterval(50); self._keys.timeout.connect(self._check_shift)
        self.shown = []; self._lt = QTimer(self); self._lt.setSingleShot(True); self._lt.timeout.connect(self._load_some)
        self.search.textChanged.connect(self._filter); self.catlist.currentRowChanged.connect(self._filter); self.sa.verticalScrollBar().valueChanged.connect(self._queue)
        self.setFixedSize(820, 660); self._filter(); self.search.setFocus()
    def _in_mode(self, sp): return (sp["cat"] == "Text") == self.text_mode
    def _set_mode(self, text):
        self.text_mode = text; self.cats = ["Text"] if text else self.media_cats
        for i, b in enumerate(self.mode_btns): b.setChecked(bool(i) == text)
        self.catlist.blockSignals(True); self.catlist.clear(); self.catlist.addItems(["All"] + self.cats); self.catlist.setCurrentRow(0 if text else 1); self.catlist.blockSignals(False); self.catlist.setVisible(not text)
        self._filter()
    def _in_cat(self, typ, sp, cat): return cat == "All" or (typ in FEATURED if cat == "Featured" else sp["cat"] == cat)
    def _count(self, cat): return sum(1 for typ, sp in FX.items() if self._in_mode(sp) and self._in_cat(typ, sp, cat))
    def _match(self, sp, q):
        hay = (sp["title"] + " " + sp["cat"] + " " + sp.get("kw", "") + " " + sp.get("help", "")).lower()
        return all(w in hay for w in q.split())
    def _filter(self, *_):
        row = self.catlist.currentRow(); self.cat = "All" if row <= 0 else self.cats[row - 1]; q = self.search.text().strip().lower()
        for i in range(self.catlist.count()):
            name = "All" if i == 0 else self.cats[i - 1]; self.catlist.item(i).setText("%s  (%d)" % (name, self._count(name)))
        while self.grid.count(): self.grid.takeAt(0)
        order = {x: i for i, x in enumerate(self.cats)}
        vis = [(order.get(sp["cat"], 99), n, typ) for n, (typ, sp) in enumerate(FX.items()) if self._in_mode(sp) and self._in_cat(typ, sp, "All" if q else self.cat) and self._match(sp, q)]          # a search looks everywhere
        vis.sort(key=(lambda v: FEATURED.index(v[2])) if self.cat == "Featured" and not q else None); self.shown = [typ for _, _, typ in vis]
        for typ, tl in self.tiles.items(): tl.setVisible(typ in self.shown)
        for i, typ in enumerate(self.shown): self.grid.addWidget(self.tiles[typ], i // (4 if self.text_mode else self.COLS), i % (4 if self.text_mode else self.COLS))
        self.none.setVisible(not self.shown); self.sa.verticalScrollBar().setValue(0); self._queue()
    def _queue(self, *_):
        if not self._lt.isActive(): self._lt.start(0)
    def _load_some(self):
        top = self.sa.verticalScrollBar().value() - 120; bottom = top + self.sa.viewport().height() + 240; made = 0; more = False
        for typ in self.shown:
            tl = self.tiles[typ]
            if tl.pm is not None: continue
            y = tl.y()
            if y + tl.height() < top or y > bottom: continue
            if made >= 3: more = True; break
            key = typ; pm = _PREVIEW_CACHE.get(key)
            if FX[typ]["cat"] == "Text": pm = text_preview([new_effect(typ)])
            elif pm is not None:
                _PREVIEW_CACHE.move_to_end(key)
            else:
                # Patch 38: a stable key (effect + defaults + test card + size + effect source code); the old key held a memory
                # address, so the disk cache never matched in the next run. A failing effect shows the plain test card.
                arr, _hit = fxcache.get_preview(typ)
                if arr is not None:
                    pm = bgra_pixmap(arr); _PREVIEW_CACHE[key] = pm
                    while len(_PREVIEW_CACHE) > 256: _PREVIEW_CACHE.popitem(last=False)
                else: pm = bgra_pixmap(self.base)
            tl.setPixmap(pm); made += 1
        if more: self._lt.start(1)
    def _hover(self, typ, on):
        """Only the card under the mouse moves, so it costs one small picture at a time."""
        self._at.stop(); self._anim = None
        if on: self._tip_typ = typ; self._keys.start()
        elif self._tip_typ == typ: self._tip_typ = None; self._keys.stop(); self.tip.dismiss()
        if on: self._anim = (typ, None); self._clock.start(); self._at.start(150)          # a mouse just passing by starts nothing
    def _check_shift(self):
        """Asked from the keyboard itself: the search box has the focus, so the cards get no key events."""
        help_ = FX.get(self._tip_typ, {}).get("help")
        if help_ and self.isVisible() and QApplication.queryKeyboardModifiers() & Qt.ShiftModifier: self.tip.show_for(self.tiles[self._tip_typ], help_)
        else: self.tip.dismiss()
    def _animate(self):
        if not self._anim or not self.isVisible(): return
        typ, fn = self._anim
        try:
            if fn is None: fn = fx_motion(typ); self._anim = (typ, fn); self._clock.restart()
            self.tiles[typ].live = fn(self._clock.elapsed() / 1000.0); self.tiles[typ].update()
        except Exception as ex: print("[preview]", typ, ex); return
        self._at.start(50)          # the next frame is asked for only after this one is done, so slow effects never pile up
    def _pick(self, typ): self.picked.emit(typ); self.close()
    def _drag_fx(self, typ):
        """Drag an effect onto the timeline: it becomes an effect box (see Timeline.dropEvent)."""
        if FX[typ]["cat"] == "Text": return          # an effect box has no letters to shape
        md = QMimeData(); md.setText("minicut-fxbox:" + typ); d = QDrag(self.app); d.setMimeData(md)
        tl = self.tiles.get(typ)
        if tl is not None and tl.pm is not None: d.setPixmap(tl.pm.scaled(120, 68, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        self.hide()
        try: d.exec(Qt.CopyAction)
        finally: self.close()


# ========================================================= sound ========================================================
class WaveView(QWidget):
    def __init__(self, app):
        super().__init__(); self.app = app; self.cid = None; self.pos = None; self.setFixedHeight(84)
    def paintEvent(self, e):
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing); c = pal(); r = QRectF(self.rect())
        p.setPen(Qt.NoPen); p.setBrush(QColor("#17171b")); p.drawRoundedRect(r, 9, 9)
        clip = self.app.sel_clip()
        if not clip: return
        gain = float(self.app.settings["waveform_gain"]); n = max(8, int(r.width() / 3)); mid = r.center().y(); amp = r.height() / 2 - 8; lines = []
        peaks = None
        if clip["kind"] in ("audio", "video") and clip.get("path"): peaks = self.app.thumbs.wave(clip["path"])
        for i in range(n):
            lt = src_time(clip, clip["dur"] * (i + .5) / n)
            if clip["kind"] == "compound": a = self.app.timeline._compound_amp(clip, lt, gain)
            elif peaks is not None and len(peaks):
                idx = int(lt * 100); a = min(1.0, peaks[idx] * gain) if 0 <= idx < len(peaks) else 0.0
            else: a = 0.0
            a = max(1.0, a * amp); x = r.left() + 6 + (r.width() - 12) * i / n; lines.append(QLineF(x, mid - a, x, mid + a))
        p.setPen(QPen(QColor(c["accent"]), 2, Qt.SolidLine, Qt.RoundCap)); p.drawLines(lines)
        if peaks is None and clip["kind"] != "compound": p.setPen(QColor(c["dim"])); p.setFont(_f(12)); p.drawText(r, Qt.AlignCenter, "Reading the sound…")
        if self.pos is not None:
            x = r.left() + 6 + (r.width() - 12) * _clamp(self.pos, 0, 1); p.setPen(QPen(QColor("#ffffff"), 2)); p.drawLine(QPointF(x, r.top() + 4), QPointF(x, r.bottom() - 4))


class SoundPreview(Section):
    """The sound of the selected clip: its waveform, and a Listen button that plays only this clip (effects included)."""
    def __init__(self, app):
        super().__init__("Sound", "sound"); self.app = app; self.cid = None; self.listening = False
        self.wave = WaveView(app); self.body.addWidget(self.wave)
        r = QHBoxLayout(); self.btn = Btn("Listen", "play", "accent", "Play only this clip, with its sound effects", self.toggle); r.addWidget(self.btn); r.addStretch(); self.body.addLayout(r)
        self.timer = QTimer(self); self.timer.setInterval(40); self.timer.timeout.connect(self._tick); self._wt = QTimer(self); self._wt.setInterval(500); self._wt.timeout.connect(self.wave.update)
    def load(self, c):
        self.setVisible(c is not None and c.get("kind") in ("audio", "video", "compound"))
        if c is None or c["id"] != self.cid:
            self.stop(); self.cid = c["id"] if c else None
        self.wave.update()
        if self.isVisible() and not self._wt.isActive(): self._wt.start()
    def toggle(self):
        if self.listening: self.stop(); return
        c = self.app.sel_clip()
        if c is None: return
        if self.app.playing: self.app.stop_play()
        shim = copy.copy(self.app.proj); shim.clips = [c]; t0 = c["start"] if not (c["start"] <= self.app.t < c["start"] + c["dur"] - 0.1) else self.app.t
        self._end = c["start"] + c["dur"]; self._t0 = t0; self.app.audio.start(shim, t0); self.listening = True; self.btn.label = "Stop"; self.btn.setIconName("stop"); self.btn.update(); self.timer.start()
    def stop(self):
        if self.listening:
            self.app.audio.stop()
        self.listening = False; self.timer.stop(); self.wave.pos = None; self.btn.label = "Listen"; self.btn.setIconName("play"); self.btn.update(); self.wave.update()
    def _tick(self):
        c = self.app.sel_clip()
        if c is None: self.stop(); return
        now = self.app.audio.clock()
        if now >= self._end: self.stop(); return
        self.wave.pos = (now - c["start"]) / max(0.01, c["dur"]); self.wave.update()
