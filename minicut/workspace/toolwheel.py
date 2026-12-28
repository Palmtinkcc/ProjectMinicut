"""Tool wheel: the clip's right-click menu and the less used toolbar tools, laid out in one or two rings.
Point with the mouse or turn the scroll wheel, click to use. Esc / right click / a click outside = cancel."""
import math, time
from ..shared.deps import *
from PySide6.QtGui import QGuiApplication
from ..shared.icons import svg_pixmap
from ..shared.ui import pal, _font

# sizes in pixels, taken from the design drawing
HOLE, IN0, IN1, OUT0, OUTER = 84, 97, 182, 189, 292     # every icon + name keeps 10 px clear of its slot's edges
BACK = OUTER + 18                                    # the faint circle behind everything
K = 0.5                                              # on-screen size of the whole wheel (the sizes here are design units)
GAP = 6                                              # clear space between slots
SLOT_ALPHA = 165                                     # 0..255, lower = more see-through
# hover movement of a slot and its icon: (time 0..1, design units): pushed outwards, then settles
SWING = ((0, 0), (.4, 16), (.7, 10), (1, 12))
SWING_S, FLASH_S = .34, .22
INNER_TOOLS = 5                                     # plus Cancel = the six slots of the first ring
SIZE = int(BACK * K * 2 * 1.26) + 8                     # room for the big start of the animation
RED = "#e00000"


def _ring_cursor():
    pm = QPixmap(22, 22); pm.fill(Qt.transparent); p = QPainter(pm); p.setRenderHint(QPainter.Antialiasing)
    for col, w in (("#000000", 4), ("#ffffff", 2)): p.setPen(QPen(QColor(col), w)); p.drawEllipse(QPointF(11, 11), 7, 7)
    p.end(); return QCursor(pm, 11, 11)


class ToolWheel(QWidget):
    def __init__(self, parent, items):
        """items: [(name, icon, help, function, enabled)]; the first INNER_TOOLS go in the inner ring, around Cancel at the bottom."""
        super().__init__(parent, Qt.Popup | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground); self.setAttribute(Qt.WA_DeleteOnClose); self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus); self.setCursor(_ring_cursor()); self.setAttribute(Qt.WA_AcceptTouchEvents); self.resize(SIZE, SIZE)
        self.items = items; self.cancel = len(items); self._last, self._t0 = None, 0.0; n1 = min(INNER_TOOLS, len(items))
        first = list(range(n1)); first.insert(3, self.cancel); self.rings = [first, list(range(n1, len(items)))]
        self._down = False; self.sel = None; self.aim = 0.0; self.grow = [0.0] * (len(items) + 1)
        self.scale, self.alpha, self.closing = 1.25, 0.0, False
        self._anim = QVariantAnimation(self); self._anim.setEasingCurve(QEasingCurve.OutCubic); self._anim.valueChanged.connect(self._step)
        self._hover = QTimer(self); self._hover.timeout.connect(self._ease); self._hover.start(16)

    # ---- showing / closing
    def popup(self, at):
        scr = (QGuiApplication.screenAt(at) or QGuiApplication.primaryScreen()).availableGeometry(); h = int(BACK * K) + 4
        x = max(scr.left() + h, min(at.x(), scr.right() - h)); y = max(scr.top() + h, min(at.y(), scr.bottom() - h - 40))
        self.move(int(x - SIZE / 2), int(y - SIZE / 2)); self.show(); self.setFocus(); QCursor.setPos(int(x), int(y))
        self._run(1.25, 1.0, 0.0, 1.0, 180)

    def _run(self, s0, s1, a0, a1, ms, done=None):
        self._anim.stop(); self._range = (s0, s1, a0, a1); self._anim.setStartValue(0.0); self._anim.setEndValue(1.0); self._anim.setDuration(ms)
        if done: self._anim.finished.connect(done)
        self._anim.start()

    def _step(self, t):
        s0, s1, a0, a1 = self._range; self.scale = s0 + (s1 - s0) * t; self.alpha = a0 + (a1 - a0) * t; self.update()

    def finish(self, index):
        """Used: the wheel shrinks away. Nothing used: it grows away."""
        if self.closing: return
        self.closing = True
        used = index is not None and index != self.cancel and self.items[index][4]
        fn = self.items[index][3] if used else None

        def done():
            self.close()
            if fn: QTimer.singleShot(0, fn)
        self._run(self.scale, 0.75 if used else 1.25, self.alpha, 0.0, 160, done)

    # ---- choosing
    def _pick(self, pos):
        dx, dy = (pos.x() - SIZE / 2) / K, (pos.y() - SIZE / 2) / K; d = math.hypot(dx, dy)
        if d > 6: self.aim = math.degrees(math.atan2(dx, -dy)) % 360          # 0 = up, clockwise
        if d < HOLE or d > OUTER + 24: return None
        level = 1 if self.rings[1] and d > (IN1 + OUT0) / 2 else 0; ring = self.rings[level]; step = 360 / len(ring)
        return ring[int(((self.aim - self._start(level) + step / 2) % 360) // step)]

    def _start(self, level):          # the outer ring is turned half a slot, so its dividers fall between the inner ones
        return 180.0 / len(self.rings[1]) if level and self.rings[1] else 0.0

    def _angle_of(self, i):
        level = 0 if i in self.rings[0] else 1; ring = self.rings[level]
        return (self._start(level) + ring.index(i) * 360 / len(ring)) % 360

    def mouseMoveEvent(self, e):
        if self.closing: return
        pos = e.position()
        if e.source() == Qt.MouseEventNotSynthesized:          # a real mouse stays inside the wheel
            v = pos - QPointF(SIZE / 2, SIZE / 2); d = math.hypot(v.x(), v.y()); limit = (OUTER - 4) * K
            if d > limit:
                pos = QPointF(SIZE / 2, SIZE / 2) + v * (limit / d); QCursor.setPos(self.mapToGlobal(pos.toPoint()))
        self.sel = self._pick(pos); self.update()

    def event(self, e):
        """Touch: sliding only highlights; lifting the finger on a slot chooses it."""
        t = e.type()
        if t not in (QEvent.TouchBegin, QEvent.TouchUpdate, QEvent.TouchEnd, QEvent.TouchCancel): return super().event(e)
        e.accept()
        if self.closing or t == QEvent.TouchCancel or not e.points(): return True
        pos = e.points()[0].position(); self.sel = self._pick(pos); self.update()
        if t == QEvent.TouchEnd: self._lift(pos)
        return True

    def mouseReleaseEvent(self, e):
        if e.source() != Qt.MouseEventNotSynthesized and self._down:
            self._down = False; self._lift(e.position())

    def _lift(self, pos):          # the finger is up: choose the slot under it
        if self.closing: return
        self.sel = self._pick(pos); self.update()
        if math.hypot(pos.x() - SIZE / 2, pos.y() - SIZE / 2) / K > BACK: self.finish(None)
        elif self.sel is not None and (self.sel == self.cancel or self.items[self.sel][4]): self.finish(self.sel)

    def mousePressEvent(self, e):
        if self.closing: return
        if e.source() != Qt.MouseEventNotSynthesized:          # a finger: press only highlights
            self._down = True; self.sel = self._pick(e.position()); self.update(); return
        if e.button() == Qt.RightButton or not self.rect().contains(e.position().toPoint()): self.finish(None); return
        if e.button() == Qt.LeftButton:
            i = self._pick(e.position())
            if i is not None and i != self.cancel and not self.items[i][4]: return
            self.finish(i)

    def wheelEvent(self, e):
        if self.closing: return
        order = [i for ring in self.rings for i in ring if i == self.cancel or self.items[i][4]]
        step = -1 if e.angleDelta().y() > 0 else 1
        k = order.index(self.sel) + step if self.sel in order else (0 if step > 0 else -1)
        self.sel = order[k % len(order)]; self.aim = self._angle_of(self.sel); self.update()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape: self.finish(None)
        elif e.key() in (Qt.Key_Return, Qt.Key_Enter): self.finish(self.sel)

    # ---- painting
    def _ease(self):
        if self.sel != self._last: self._last, self._t0 = self.sel, time.monotonic()
        moved = self.sel is not None and time.monotonic() - self._t0 < SWING_S + .05
        for i, g in enumerate(self.grow):
            to = 1.0 if i == self.sel else 0.0
            if abs(to - g) > .01: self.grow[i] = g + (to - g) * .35; moved = True
        if moved: self.update()

    def _swing(self):
        """(offset in px, strength of the white flash) of the slot under the pointer."""
        dt = time.monotonic() - self._t0; t = min(1.0, dt / SWING_S)
        for (t0, v0), (t1, v1) in zip(SWING, SWING[1:]):
            if t <= t1:
                u = (t - t0) / (t1 - t0); u = u * u * (3 - 2 * u); return v0 + (v1 - v0) * u, max(0.0, 1 - dt / FLASH_S)
        return SWING[-1][1], 0.0

    @staticmethod
    def _sector(r0, r1, mid, span):
        a = 90 - mid - span / 2          # Qt: 0 = right, counter-clockwise
        path = QPainterPath(); path.arcMoveTo(QRectF(-r1, -r1, 2 * r1, 2 * r1), a)
        path.arcTo(QRectF(-r1, -r1, 2 * r1, 2 * r1), a, span); path.arcTo(QRectF(-r0, -r0, 2 * r0, 2 * r0), a + span, -span)
        path.closeSubpath(); return path

    def paintEvent(self, e):
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing); p.setRenderHint(QPainter.SmoothPixmapTransform)
        c = pal(); white, black, o = QColor("#ffffff"), QColor("#000000"), QPointF(0, 0)
        p.setCompositionMode(QPainter.CompositionMode_Source); p.fillRect(self.rect(), QColor(0, 0, 0, 1 if not self.closing else 0))
        p.setCompositionMode(QPainter.CompositionMode_SourceOver)
        p.setOpacity(self.alpha); p.translate(SIZE / 2, SIZE / 2); p.scale(self.scale * K, self.scale * K)
        p.setPen(Qt.NoPen); p.setBrush(QColor(48, 48, 48, 215)); p.drawEllipse(o, HOLE, HOLE)
        bands = ((IN0, IN1), (OUT0, OUTER))
        for level, ring in enumerate(self.rings):
            if not ring: continue
            step = 360 / len(ring); r0, r1 = bands[level]
            for i in ring:
                g = self.grow[i]; mid = self._angle_of(i); a = math.radians(mid); d = QPointF(math.sin(a), -math.cos(a))
                is_cancel = i == self.cancel; ok = is_cancel or self.items[i][4]
                off, flash = self._swing() if i == self.sel else (0.0, 0.0)
                span = step - math.degrees(GAP / ((r0 + r1) / 2)); slot = self._sector(r0 + off, r1 + off, mid, span)
                p.setPen(Qt.NoPen); p.setBrush(QColor(0, 0, 0, SLOT_ALPHA)); p.drawPath(slot)
                if g > .02:          # selected: dark at the inner middle, glowing towards the edges
                    glow = QColor(RED if is_cancel else c["accent"]); dark = QColor(glow.red() // 8, glow.green() // 8, glow.blue() // 8)
                    grad = QRadialGradient(d * r0, (r1 - r0) * 1.3); grad.setColorAt(0, dark); grad.setColorAt(.35, dark); grad.setColorAt(1, glow)
                    p.setOpacity(self.alpha * min(1.0, g) * .85); p.setPen(Qt.NoPen); p.setBrush(QBrush(grad))
                    p.drawPath(slot); p.setOpacity(self.alpha)
                if flash > 0:
                    p.setPen(Qt.NoPen); p.setBrush(QColor(255, 255, 255, int(80 * flash))); p.drawPath(slot)
                at = d * ((r0 + r1) / 2 + off)
                if is_cancel:
                    p.setPen(white); p.setFont(_font(int(23 + 2 * g), True)); p.drawText(QRectF(at.x() - 60, at.y() - 18, 120, 36), Qt.AlignCenter, "Cancel"); continue
                name, icon = self.items[i][0], self.items[i][1]; size = int(32 + 4 * g)
                col = "#ffffff" if ok else c["dim"]; p.setOpacity(self.alpha * (1.0 if ok else .45))
                p.drawPixmap(QPointF(at.x() - size / 2, at.y() - size / 2 - 11), svg_pixmap(icon, col, size))
                p.setPen(QColor(col)); p.setFont(_font(16, i == self.sel)); p.drawText(QRectF(at.x() - 62, at.y() + 7, 124, 24), Qt.AlignCenter, name)
                p.setOpacity(self.alpha)
        if self.sel is not None:          # the pointer that stands in for the mouse
            p.save(); p.rotate(self.aim); fade = QLinearGradient(0, -HOLE, 0, -HOLE + 18)
            fade.setColorAt(0, QColor(255, 255, 255, 230)); fade.setColorAt(1, QColor(255, 255, 255, 0))
            p.setPen(Qt.NoPen); p.setBrush(QBrush(fade))
            p.drawPolygon(QPolygonF([QPointF(0, -HOLE + 1), QPointF(-10, -HOLE + 17), QPointF(10, -HOLE + 17)])); p.restore()
        if self.sel is None: title, text = "Tools", "ชี้หรือเลื่อน\nลูกกลิ้งเพื่อเลือก\nแล้วคลิกซ้าย"
        elif self.sel == self.cancel: title, text = "Cancel", "ปิดวงล้อ\nโดยไม่ทำอะไร"
        else:
            title, text = self.items[self.sel][0], self.items[self.sel][2]
            if not self.items[self.sel][4]: text += "\n(ใช้กับตอนนี้ไม่ได้)"
        p.setPen(white); p.setFont(_font(21, True)); p.drawText(QRectF(-82, -18, 164, 36), Qt.AlignCenter, title)
        p.resetTransform(); p.translate(SIZE / 2, SIZE / 2)          # the help sits under the wheel, at normal text size
        box = QRectF(-130, BACK * K + 3, 260, 36); text = text.replace("\n", " "); flags = Qt.AlignCenter | Qt.TextWordWrap
        p.setFont(_font(11, True)); need = p.boundingRect(box, flags, text)
        p.setPen(Qt.NoPen); p.setBrush(QColor(0, 0, 0, 190)); p.drawRoundedRect(need.adjusted(-6, -2, 6, 2), 6, 6)
        p.setPen(white); p.drawText(box, flags, text)


def clip_items(app, c):
    """The tools for clip c (None = nothing selected: only what needs no clip is usable)."""
    A = lambda n: getattr(app, n, None)
    kind = c.get("kind") if c else None; multi = len(getattr(app, "multi", set())) > 1
    out = []

    def add(name, icon, help_, fn, ok=True): out.append((name, icon, help_, fn, bool(ok and fn)))
    add("Split", "split", "ตัดคลิปเป็นสองท่อนที่หัวอ่าน (Ctrl+B)", app.split, c)
    add("Delete", "delete", "ลบคลิป (Del)", app.delete_sel, c)
    add("Copy", "copy", "คัดลอกคลิป (Ctrl+C)", A("copy_clip"), c)
    add("Trim left", "trim_left", "ลบส่วนทางซ้ายของหัวอ่าน (Q)", app.trim_left, c)
    add("Trim right", "trim_right", "ลบส่วนทางขวาของหัวอ่าน (W)", app.trim_right, c)
    add("Cut", "cut", "คัดลอกแล้วลบ (Ctrl+X)", (lambda: (app.copy_clip(), app.delete_sel())) if A("copy_clip") else None, c)
    add("Duplicate", "duplicate", "ทำสำเนาต่อท้ายคลิป (Ctrl+D)", app.duplicate, c)
    add("Keyframe", "keyframe", "เพิ่มหรือลบคีย์เฟรมที่หัวอ่าน", A("key_all"), c)
    # second ring
    if c and c.get("group"): add("Ungroup", "unlink", "แยกกลุ่มคลิป (Ctrl+Shift+G)", app.ungroup_sel)
    else: add("Group", "group", "ให้คลิปที่เลือกเคลื่อนไปด้วยกัน ต้องเลือกหลายคลิป (Ctrl+G)", app.group_sel, multi)
    if kind == "compound": add("Uncompound", "compound", "แตกคลิปรวมกลับเป็นคลิปเดิม", app.uncompound)
    else: add("Compound", "compound", "พับหลายคลิปเป็นคลิปเดียว ต้องเลือกหลายคลิป (Alt+G)", app.make_compound, multi)
    add("Extract", "extract", "แยกเสียงจากวิดีโอเป็นคลิปเสียง", A("extract_audio"), kind in ("video", "compound"))
    add("Dead air", "dead_air", "ตัดช่วงที่ไม่มีคำพูดออกอัตโนมัติ", A("auto_dead_air"), kind in ("video", "audio"))
    if kind == "text": add("Sub style", "subtitle_style", "เปลี่ยนเทมเพลตซับของข้อความ", A("subtitle_templates"))
    else: add("Subtitle", "subtitle", "สร้างซับอัตโนมัติจากเสียงของคลิป", A("auto_subtitle"), kind in ("video", "audio"))
    add("Replace", "replace", "เปลี่ยนไฟล์ของคลิป โดยเก็บการแก้ไขไว้", A("replace_media"), kind in ("video", "image", "gif", "audio"))
    add("Auto mark", "auto_fix_high", "หาจังหวะของเสียงแล้วใส่มาร์กให้", A("auto_mark"))
    add("Beat lock", "beat_lock", "เปิดหรือปิดการดูดมาร์กเข้าจังหวะ", A("toggle_beat_lock"))
    add("Close gaps", "trim_left", "ลบช่องว่างระหว่างคลิปในแทร็กนี้", (lambda: app.close_gaps([c["track"]])) if c else None, c)
    add("Close all", "all_segments", "ลบช่องว่างระหว่างคลิปในทุกแทร็ก", app.close_gaps_all)
    return out


def open_wheel(owner, at, c):
    w = ToolWheel(owner, clip_items(owner.app, c)); w.popup(at)
