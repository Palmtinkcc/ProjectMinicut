"""Futuristic Neon 'What's New?' dialog for Version 40 Patch A with bilingual TH/EN auto-locale and live samples."""
import math
import os
import time

from PySide6.QtCore import QLocale
from ..shared.deps import *
from ..shared.core import bezier_ease, EASE_PRESETS
from ..shared.icons import svg_pixmap
from ..shared.theme import UI
from ..shared.widgets import Btn, AnimatedDialog


def detect_lang():
    try:
        nm = QLocale.system().name().lower()
        return "th" if nm.startswith("th") else "en"
    except Exception:
        return "en"


# ───────────────────────── Live Visual Samples ─────────────────────────

class _GpuRenderSample(QWidget):
    """Renders real stylized text via MiniCut's text/effect engine as a live GPU 254/254 sample."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(96)
        self._pm = None
        self._t0 = time.monotonic()
        self._tm = QTimer(self)
        self._tm.setInterval(33)
        self._tm.timeout.connect(self.update)
        self._render_real_sample()

    def showEvent(self, e):
        self._tm.start()

    def hideEvent(self, e):
        self._tm.stop()

    def _render_real_sample(self):
        try:
            from ..render.renderer import render_text, text_at
            from ..render import textfx
            c = {
                "id": "wn_gpu", "kind": "text", "text": "V40 · สวัสดี GPU",
                "font": "Segoe UI", "fsize": 34, "tcolor": "#ffffff", "bold": True,
                "stroke": 2, "scolor": "#09101a", "tspace": 0, "tskew": 0, "tcurve": 0,
                "effects": [
                    {"type": "tx_neon", "on": True, "p": {pr[0]: pr[3] for pr in textfx.SPECS["tx_neon"][1]}},
                    {"type": "tx_gradient", "on": True, "p": {"color": "#22d3ee", "color2": "#ec4899", "angle": 90}},
                ],
            }
            arr = render_text(text_at(c, 0.0), 1.0)
            h, w = arr.shape[:2]
            qi = QImage(arr.data, w, h, w * 4, QImage.Format_ARGB32).copy()
            self._pm = QPixmap.fromImage(qi)
        except Exception:
            self._pm = None

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        g = QLinearGradient(r.topLeft(), r.bottomRight())
        g.setColorAt(0.0, QColor("#08101c"))
        g.setColorAt(1.0, QColor("#120922"))
        p.setPen(QPen(QColor("#1e3a5f"), 1))
        p.setBrush(g)
        p.drawRoundedRect(r, 10, 10)

        # Animated scan line across sample
        t = time.monotonic() - self._t0
        sx = r.left() + ((t * 0.45) % 1.0) * r.width()
        sc = QLinearGradient(sx - 40, 0, sx + 40, 0)
        sc.setColorAt(0.0, QColor(34, 211, 238, 0))
        sc.setColorAt(0.5, QColor(34, 211, 238, 45))
        sc.setColorAt(1.0, QColor(34, 211, 238, 0))
        p.setPen(Qt.NoPen); p.setBrush(sc); p.drawRoundedRect(r, 10, 10)

        if self._pm is not None and not self._pm.isNull():
            sc_pm = self._pm.scaled(int(r.width() * 0.62), int(r.height() - 18), Qt.KeepAspectRatio, Qt.SmoothTransformation)
            p.drawPixmap(int(r.left() + 14), int(r.center().y() - sc_pm.height() * 0.5), sc_pm)

        # Right side metrics pill (old 36 vs new 254/254 GPU)
        bx = r.right() - 154
        p.setBrush(QColor(15, 23, 42, 210)); p.setPen(QPen(QColor("#22d3ee"), 1.2))
        p.drawRoundedRect(QRectF(bx, r.top() + 12, 140, 70), 8, 8)
        f = QFont(p.font()); f.setPixelSize(10); f.setBold(True); p.setFont(f)
        p.setPen(QColor("#64748b")); p.drawText(QRectF(bx + 10, r.top() + 18, 120, 14), Qt.AlignLeft, "v0.37.3.4:  ~36 GPU")
        p.setPen(QColor("#22d3ee")); f.setPixelSize(13); p.setFont(f)
        p.drawText(QRectF(bx + 10, r.top() + 36, 120, 20), Qt.AlignLeft, "v40: 254 / 254 [GPU]")
        p.setPen(QColor("#a855f7")); f.setPixelSize(10); f.setBold(False); p.setFont(f)
        p.drawText(QRectF(bx + 10, r.top() + 58, 120, 14), Qt.AlignLeft, "197 Image + 57 Text")


class _CurveSample(QWidget):
    """Interactive live preview of Alight-Motion-style curve modes using real core.bezier_ease."""

    MODES = (
        ("Bounce Out", "Bounce Out"),
        ("Cycle 3x", "Cycle Sine 3x"),
        ("Free Loop", {"mode": "free", "pts": [[0.0, 0.0], [0.25, 0.95], [0.55, 0.25], [0.8, 1.0], [1.0, 0.0]], "loop": 2, "smooth": True, "pingpong": False}),
    )

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(96)
        self._idx = 0
        self._t0 = time.monotonic()
        self.setCursor(Qt.PointingHandCursor)
        self._tm = QTimer(self)
        self._tm.setInterval(20)
        self._tm.timeout.connect(self.update)

    def showEvent(self, e):
        self._tm.start()

    def hideEvent(self, e):
        self._tm.stop()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._idx = (self._idx + 1) % len(self.MODES)
            self.update()

    def paintEvent(self, e):
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        p.setPen(QPen(QColor("#1c2a48"), 1)); p.setBrush(QColor("#0a0f1c")); p.drawRoundedRect(r, 10, 10)

        label, spec = self.MODES[self._idx]
        cv = EASE_PRESETS.get(spec, spec) if isinstance(spec, str) else spec

        gr = QRectF(r.left() + 12, r.top() + 10, r.width() - 152, r.height() - 20)
        p.setPen(QPen(QColor("#17223c"), 1))
        for i in range(1, 4):
            p.drawLine(QPointF(gr.left() + gr.width() * i / 4, gr.top()), QPointF(gr.left() + gr.width() * i / 4, gr.bottom()))

        def mp(x, y):
            return QPointF(gr.left() + x * gr.width(), gr.bottom() - (y + 0.25) / 1.5 * gr.height())

        N = 90
        pts = [mp(i / N, bezier_ease(cv, i / N)) for i in range(N + 1)]
        path = QPainterPath(pts[0])
        for pt in pts[1:]:
            path.lineTo(pt)
        p.setPen(QPen(QColor("#22d3ee"), 2.4, Qt.SolidLine, Qt.RoundCap)); p.setBrush(Qt.NoBrush); p.drawPath(path)

        ph = ((time.monotonic() - self._t0) / 1.4) % 1.0
        cur_pt = mp(ph, bezier_ease(cv, ph))
        p.setBrush(QColor("#2f7bff")); p.setPen(QPen(QColor("#ffffff"), 1.5)); p.drawEllipse(cur_pt, 4.5, 4.5)

        rx = r.right() - 128
        f = QFont(p.font()); f.setPixelSize(11); f.setBold(True); p.setFont(f)
        p.setPen(QColor("#facc15")); p.drawText(QRectF(rx, r.top() + 12, 118, 18), Qt.AlignLeft, f"★ {label}")
        f.setPixelSize(10); f.setBold(False); p.setFont(f)
        p.setPen(QColor("#94a3b8")); p.drawText(QRectF(rx, r.top() + 34, 118, 32), Qt.AlignLeft | Qt.TextWordWrap, "Click to switch curve\n24 Presets + Search")


class _TimelineFxSample(QWidget):
    """Animated mini-timeline showing Group Delta/Sync, Yellow Multi-Copy Orb & Delete/Undo rise."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(96)
        self._t0 = time.monotonic()
        self._tm = QTimer(self)
        self._tm.setInterval(20)
        self._tm.timeout.connect(self.update)

    def showEvent(self, e):
        self._tm.start()

    def hideEvent(self, e):
        self._tm.stop()

    def paintEvent(self, e):
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        p.setPen(QPen(QColor("#1e293b"), 1)); p.setBrush(QColor("#0a0f1c")); p.drawRoundedRect(r, 10, 10)

        t = (time.monotonic() - self._t0) % 3.2
        # Left mini GroupModeBar preview
        gb = QRectF(r.left() + 10, r.top() + 12, 140, 26)
        p.setPen(QPen(QColor("#283040"), 1)); p.setBrush(QColor("#11151e")); p.drawRoundedRect(gb, 13, 13)
        p.setPen(Qt.NoPen); p.setBrush(QColor("#22d3ee")); p.drawRoundedRect(QRectF(gb.left() + 40, gb.top() + 3, 48, 20), 10, 10)
        f = QFont(p.font()); f.setPixelSize(10); f.setBold(True); p.setFont(f)
        p.setPen(QColor("#22d3ee")); p.drawText(QRectF(gb.left() + 8, gb.top(), 30, 26), Qt.AlignCenter, "G(3)")
        p.setPen(QColor("#091016")); p.drawText(QRectF(gb.left() + 40, gb.top(), 48, 26), Qt.AlignCenter, "± Delta")
        p.setPen(QColor("#8a95a8")); p.drawText(QRectF(gb.left() + 90, gb.top(), 44, 26), Qt.AlignCenter, "= Sync")

        # Clips lane with animated yellow glow + split/undo + flying orb
        c1 = QRectF(r.left() + 12, r.top() + 48, 92, 32)
        c2 = QRectF(r.left() + 114, r.top() + 48, 92, 32)
        for cr in (c1, c2):
            p.setBrush(QColor("#1a3a7a")); p.setPen(QPen(QColor("#facc15"), 2.0)); p.drawRoundedRect(cr, 6, 6)

        # Clip 3: animated Delete split -> Undo rise
        c3 = QRectF(r.right() - 122, r.top() + 42, 104, 34)
        u = min(1.0, (t / 1.4)) if t < 1.6 else max(0.0, 1.0 - (t - 1.6) / 1.4)
        hw = c3.width() * 0.5
        drop = (u * u) * 14.0
        fade = max(0.15, 1.0 - u * 0.85)
        for side in (-1, 1):
            p.save()
            cx = (c3.left() + hw * 0.5 if side == -1 else c3.left() + hw * 1.5) + side * u * 5.0
            cy = c3.center().y() + drop
            p.translate(cx, cy); p.rotate(side * u * 10.0)
            p.setBrush(QColor(239, 68, 68, int(200 * fade))); p.setPen(QPen(QColor(248, 113, 113, int(240 * fade)), 1.4))
            p.drawRoundedRect(QRectF(-hw * 0.5, -c3.height() * 0.5, hw, c3.height()), 5, 5)
            p.restore()

        # Flying Orb (from clip 1 to top-right mouse target)
        op = (t % 1.6) / 1.6
        eo = 1.0 - (1.0 - op) ** 3
        opt = QPointF(c1.center().x() + eo * 145.0, c1.center().y() - math.sin(eo * math.pi) * 28.0 - eo * 20.0)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(250, 204, 21, 140)); p.drawEllipse(opt, 11, 11)
        p.setBrush(QColor(250, 204, 21, 235)); p.drawEllipse(opt, 8.5, 8.5)
        p.setBrush(QColor(255, 255, 255, 255)); p.drawEllipse(opt, 5.8, 5.8)

        f.setPixelSize(10); p.setFont(f); p.setPen(QColor("#94a3b8"))
        p.drawText(QRectF(r.right() - 140, r.top() + 12, 130, 18), Qt.AlignRight, "Delete ↔ Undo Rise")


class _IconCursorSample(QWidget):
    """Displays real Material Icons Round pixmaps + Bibata Modern Ice Pointer.cur preview."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(76)
        cur_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "cursors", "bibata", "Pointer.cur")
        self._cur_img = QImage(cur_path)

    def paintEvent(self, e):
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        p.setPen(QPen(QColor("#243044"), 1)); p.setBrush(QColor("#0e131d")); p.drawRoundedRect(r, 10, 10)

        icons_list = ("split", "trim_left", "trim_right", "delete", "duplicate", "export", "curve", "group_modify")
        x = r.left() + 14
        for ic in icons_list:
            p.setBrush(QColor("#1a2233")); p.setPen(QPen(QColor("#334155"), 1))
            p.drawRoundedRect(QRectF(x, r.top() + 14, 34, 34), 8, 8)
            pm = svg_pixmap(ic, "#22d3ee", 20)
            p.drawPixmap(int(x + 7), int(r.top() + 21), pm)
            f = QFont(p.font()); f.setPixelSize(8); p.setFont(f); p.setPen(QColor("#94a3b8"))
            p.drawText(QRectF(x - 2, r.top() + 52, 38, 14), Qt.AlignCenter, ic.replace("_", " "))
            x += 42

        # Bibata Cursor pill on right
        bx = r.right() - 120
        p.setBrush(QColor("#161d2b")); p.setPen(QPen(QColor("#2f7bff"), 1.2))
        p.drawRoundedRect(QRectF(bx, r.top() + 12, 108, 52), 8, 8)
        if not self._cur_img.isNull():
            c_pm = QPixmap.fromImage(self._cur_img).scaled(26, 26, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            p.drawPixmap(int(bx + 10), int(r.top() + 24), c_pm)
        f = QFont(p.font()); f.setPixelSize(10); f.setBold(True); p.setFont(f); p.setPen(QColor("#e2e8f0"))
        p.drawText(QRectF(bx + 40, r.top() + 18, 64, 40), Qt.AlignLeft | Qt.AlignVCenter | Qt.TextWordWrap, "Bibata\nCursor")


class _NeonHero(QWidget):
    """Animated futuristic Neon banner for 'VERSION 40 · PATCH A'."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(112)
        self._t0 = time.monotonic()
        self._tm = QTimer(self); self._tm.setInterval(25); self._tm.timeout.connect(self.update)

    def showEvent(self, e): self._tm.start()
    def hideEvent(self, e): self._tm.stop()

    def paintEvent(self, e):
        p = QPainter(self); p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(2, 2, -2, -2)
        t = time.monotonic() - self._t0

        # Cyber background
        bg = QLinearGradient(r.topLeft(), r.bottomRight())
        bg.setColorAt(0.0, QColor("#050914"))
        bg.setColorAt(0.5, QColor("#0b1126"))
        bg.setColorAt(1.0, QColor("#180828"))
        p.setPen(QPen(QColor("#22d3ee"), 1.6)); p.setBrush(bg); p.drawRoundedRect(r, 14, 14)

        # Animated subtle cyber grid
        p.save()
        clip = QPainterPath(); clip.addRoundedRect(r, 14, 14); p.setClipPath(clip)
        p.setPen(QPen(QColor(34, 211, 238, 22), 1))
        for gx in range(int(r.left()), int(r.right()), 26):
            p.drawLine(QPointF(gx, r.top()), QPointF(gx, r.bottom()))
        for gy in range(int(r.top()), int(r.bottom()), 22):
            p.drawLine(QPointF(r.left(), gy), QPointF(r.right(), gy))

        # Moving neon glow sweep
        cx = r.left() + (0.5 + 0.42 * math.sin(t * 1.4)) * r.width()
        glow = QRadialGradient(QPointF(cx, r.center().y()), 170)
        glow.setColorAt(0.0, QColor(34, 211, 238, 70))
        glow.setColorAt(0.5, QColor(168, 85, 247, 45))
        glow.setColorAt(1.0, QColor(0, 0, 0, 0))
        p.setPen(Qt.NoPen); p.setBrush(glow); p.drawRect(r)
        p.restore()

        # Neon title: VERSION 40 + PATCH A badge
        f = QFont("Segoe UI", -1, QFont.Black)
        f.setPixelSize(38); f.setLetterSpacing(QFont.AbsoluteSpacing, 3.0); p.setFont(f)
        title = "VERSION 40"
        t_rect = QRectF(r.left() + 24, r.top() + 14, r.width() - 210, 52)
        for off, col in ((3, QColor(34, 211, 238, 70)), (1, QColor(168, 85, 247, 130))):
            p.setPen(col); p.drawText(t_rect.translated(off, off), Qt.AlignVCenter | Qt.AlignLeft, title)
        tg = QLinearGradient(t_rect.topLeft(), t_rect.topRight())
        tg.setColorAt(0.0, QColor("#67e8f9"))
        tg.setColorAt(0.6, QColor("#e0f2fe"))
        tg.setColorAt(1.0, QColor("#e879f9"))
        p.setPen(QPen(QBrush(tg), 1)); p.drawText(t_rect, Qt.AlignVCenter | Qt.AlignLeft, title)

        # Glowing PATCH A pill
        pb = QRectF(r.right() - 168, r.top() + 20, 144, 38)
        pg = QLinearGradient(pb.topLeft(), pb.bottomRight())
        pg.setColorAt(0.0, QColor("#06b6d4")); pg.setColorAt(1.0, QColor("#a855f7"))
        p.setPen(QPen(QColor("#a5f3fc"), 1.5)); p.setBrush(pg); p.drawRoundedRect(pb, 19, 19)
        pf = QFont(p.font()); pf.setPixelSize(16); pf.setBold(True); pf.setLetterSpacing(QFont.AbsoluteSpacing, 2.0); p.setFont(pf)
        p.setPen(QColor("#ffffff")); p.drawText(pb, Qt.AlignCenter, "PATCH A")

        # Subtitle line
        sf = QFont("Segoe UI"); sf.setPixelSize(12); sf.setBold(True); p.setFont(sf)
        p.setPen(QColor("#94a3b8"))
        p.drawText(QRectF(r.left() + 26, r.bottom() - 34, r.width() - 52, 22), Qt.AlignVCenter | Qt.AlignLeft,
                   "BUILD UPGRADE:  v0.37.3.4  ──▶  v40 Patch A  ·  100% GPU Engine & Alight Motion Workflow")


# ───────────────────────── Dialog Content (Bilingual) ─────────────────────────

def _entries(lang):
    th = (lang == "th")
    return [
        ("new", "✨ What's New?" if not th else "✨ What's New? (สิ่งที่เปลี่ยนใหม่ระดับแกนหลัก)", "#22d3ee", [
            (
                "254 / 254 GPU Effects & Thai Text Atlas" if not th else "Effect ทั้งหมด 254/254 ตัวทำงานบน GPU (รวมข้อความภาษาไทย 57 ตัว)",
                "Upgraded from ~36 GPU effects in v0.37.3.4 to all 197 image effects + 57 text effects (tx_*, text_*) running via OpenGL shaders and cached Glyph Atlas with automatic CPU fallback."
                if not th else
                "อัปเกรดจากเดิมใน v0.37.3.4 ที่มี GPU ประมาณ 36 ตัว เป็นครบ 100% (ภาพ 197 + ข้อความ 57 ตัว) พร้อม Glyph Atlas แยกสระ/วรรณยุกต์ไทย และสลับกลับ CPU อัตโนมัติหากเครื่องไม่มีการ์ดจอ",
                "gpu",
            ),
            (
                "Alight Motion-Style Keys & Curve System" if not th else "ระบบ Keys & Curve ใหม่สไตล์ Alight Motion (ค้นหา/โปรด/หลายโหมด)",
                "Expanded from 6 presets to 24 presets across 5 editable modes (Bezier, Bounce/Elastic, Loop/Cycle, Free Style multi-point & Step) with Search, Favorites, Reverse and cross-clip Copy/Paste/Duplicate Keys."
                if not th else
                "เพิ่มจาก 6 Preset เดิมเป็น 24 Preset ใน 5 โหมดปรับอิสระ (Bezier, Bounce/Elastic, Loop/Cycle, Free Style เพิ่มจุดบนกราฟ & Step) พร้อมช่อง Search, ติดดาว Favorite และก๊อป/วาง/ทำซ้ำคีย์เฟรมข้ามคลิป",
                "curve",
            ),
            (
                "Auto Group Modify & Timeline Animations" if not th else "Group Modify อัตโนมัติ + อนิเมชั่น Timeline ไร้ดีเลย์",
                "Auto-enables when selecting >1 clip with a sleek ± Delta / = Sync bar, Group ripple wave, Copy/Cut Orb + 10s yellow clip glow, Delete 2-piece drop & Undo rise animation, plus forced Bibata Modern Ice cursor."
                if not th else
                "เปิดปิดเองอัตโนมัติเมื่อเลือกหลายคลิป พร้อมแถบสลับ ± Delta / = Sync, คลื่นเรืองแสงตาม Playhead, Orb ลอยเวลา Copy/Cut + ขอบเหลืองทุกคลิปที่ก๊อป, อนิเมชั่น Delete ผ่าครึ่ง/Undo ลอยกลับ และเคอร์เซอร์ Bibata",
                "tlfx",
            ),
            (
                "Unified Material Icons Round & Updated Controls" if not th else "เปลี่ยนยกชุดเป็น Material Icons Round + แก้ไอคอนเครื่องมือ",
                "Switched the entire application to bundled MaterialIconsRound-Regular.otf fonts. Fixed Split (scissors), Trim Left/Right (edge brackets), Delete, Export, and Show Frame Detail HUD."
                if not th else
                "เปลี่ยนไอคอนทั้งโปรแกรมให้ใช้ชุด Material Icons Round ที่แนบมา พร้อมแก้ไขไอคอน Split (กรรไกร), Trim Left/Right, Delete, Export และเพิ่ม HUD แสดงรายละเอียดเฟรม CPU/GPU รายตัว",
                "icons",
            ),
        ]),
        ("add", "🚀 What's Added" if not th else "🚀 What's Added (ฟีเจอร์และโมดูลใหม่จาก v0.37.3.4)", "#a855f7", [
            (
                "+163 Shader Effect Folders & Custom FX Node Editor" if not th else "เพิ่มโฟลเดอร์ Shader ใหม่ +163 โฟลเดอร์ & ระบบ Node สร้าง Effect เอง",
                "Added FX Node Editor (79+ nodes, Uber-shader compiler, ping-pong buffers, Rete-style Shader/Video Node themes) and .mcfx custom effect packages."
                if not th else
                "เพิ่มหน้าต่าง Shader Node Editor สำหรับสร้าง Custom Effect (.mcfx) ต่อสายเหมือน Blender/Rete.js พร้อม Uber-shader Compiler และตั้งค่าธีมโหนดแยก Video/Shader ได้",
                None,
            ),
            (
                "Smart Media Tools: Auto Subtitles, Dead Air Cut & Tool Wheel" if not th else "เครื่องมืออัจฉริยะใหม่: Auto Subtitles, ตัด Dead Air และ Tool Wheel",
                "Added Smart Cut Dead Air (silence removal), Auto Subtitles with templates, Beat Lock marker snap, Audio/Video Timeline Waveforms & Show Frame Detail telemetry."
                if not th else
                "เพิ่มระบบตัดช่วงเงียบ (Dead Air), สร้างซับไตเติลอัตโนมัติพร้อมเทมเพลต, ล็อกจังหวะบีท (Beat Lock), วงล้อเครื่องมือ Tool Wheel และแสดงเวลาการวาดเฟรมอย่างละเอียด",
                None,
            ),
            (
                "Timeline Animations & Bibata Cursor Settings" if not th else "ตั้งค่าสี/ความเร็วอนิเมชั่น Timeline & คอร์เซอร์ Bibata",
                "Added Settings → Theme → Timeline animations (Enable, Duration, Glow/Neon/Ring style, Group wave, Copy Orb & Delete flash colors) plus automatic Windows Bibata cursor."
                if not th else
                "เพิ่มหมวด Timeline animations ในหน้า Settings ให้ปรับเวลา สี สไตล์ (Glow/Neon/Ring) และเปิด/ปิดได้ รวมถึงติดตั้งชุดเคอร์เซอร์ Bibata-Modern-Ice ให้อัตโนมัติ",
                None,
            ),
        ]),
        ("del", "🗑️ What's Deleted / Replaced" if not th else "🗑️ What's Deleted / Replaced (สิ่งที่ถูกลบหรือแทนที่)", "#f43f5e", [
            (
                "Removed Feather SVG Icon Layer & Online Font Downloader" if not th else "ลบระบบไอคอน Feather SVG เก่า และตัวโหลดฟอนต์จากเน็ต",
                "Removed FEATHER/SVG_DIR fallbacks and external FONT_URLS lookups in shared/icons.py — all 117+ app icons now load strictly from local MaterialIconsRound-Regular.otf."
                if not th else
                "ตัดระบบไอคอน Feather SVG และโค้ดดาวน์โหลดฟอนต์ออนไลน์ทิ้งทั้งหมด ปัจจุบันโปรแกรมอ่านไอคอนทั้ง 117+ ตัวจากฟอนต์ Material Icons Round ในเครื่อง 100%",
                None,
            ),
            (
                "Replaced Misleading Split/Trim Icons & Old Basic Curve Box" if not th else "แทนที่ไอคอน Split/Trim ที่ดูยาก และกล่อง Curve แบบเดิม",
                "Replaced the old trash-can Trim Left/Right icons, vertical-split icon, 6-preset-only curve list, and single-clip-only Copy/Paste highlight with the Version 40 system."
                if not th else
                "แทนที่ไอคอนถังขยะบนปุ่ม Trim Left/Right, ไอคอน Split เดิมที่ดูไม่ออก, กล่อง Curve ที่มีแค่ 6 Preset และระบบ Copy/Paste เดิมที่ก๊อปได้ทีละอันไม่มีอนิเมชั่น",
                None,
            ),
            (
                "Retired CPU-Locked Bottlenecks for Text & 160+ Effects" if not th else "ปลดล็อกข้อจำกัด CPU-Only เดิมของ Effect 160+ ตัวและข้อความ",
                "Replaced CPU-only execution paths with OpenGL GPU pipelines while preserving automatic CPU fallback for headless exports or GPU-less machines."
                if not th else
                "ปลดล็อกข้อจำกัดเดิมที่บังคับคำนวณ Effect 160+ ตัวและข้อความบน CPU มาเป็น OpenGL Shader บน GPU เต็มรูปแบบ (โดยยังเก็บระบบ CPU เก่าไว้เป็นตัวสำรอง)",
                None,
            ),
        ]),
    ]


class WhatsNewDialog(QDialog):
    """Centered futuristic Neon popup showing Version 40 Patch A changelog with TH/EN switcher & live samples."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowFlags(Qt.Dialog | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setModal(True)
        self.resize(840, 660)
        self.lang = detect_lang()

        outer = QVBoxLayout(self)
        outer.setContentsMargins(24, 24, 24, 24)
        self.card = QFrame()
        self.card.setObjectName("Card")
        self.card.setStyleSheet(
            "QFrame#Card{background:#090d16;border:1.5px solid #22d3ee;border-radius:18px;}"
        )
        sh = QGraphicsDropShadowEffect(self.card)
        sh.setBlurRadius(24); sh.setColor(QColor(34, 211, 238, 90)); sh.setOffset(0, 4)
        self.card.setGraphicsEffect(sh)
        outer.addWidget(self.card)

        root = QVBoxLayout(self.card)
        root.setContentsMargins(20, 16, 20, 16)
        root.setSpacing(12)

        # Top control bar (Lang toggle TH/EN + Close)
        top = QHBoxLayout(); top.setSpacing(8)
        self.tag_lbl = QLabel("MINICUT RELEASE NOTES")
        self.tag_lbl.setStyleSheet("color:#22d3ee;font-size:11px;font-weight:700;letter-spacing:2px;")
        top.addWidget(self.tag_lbl)
        top.addStretch()
        self.lang_th = Btn("ไทย", None, "accent" if self.lang == "th" else "soft", "สลับเป็นภาษาไทย", lambda: self.set_lang("th"), h=26)
        self.lang_en = Btn("EN", None, "accent" if self.lang == "en" else "soft", "Switch to English", lambda: self.set_lang("en"), h=26)
        top.addWidget(self.lang_th); top.addWidget(self.lang_en)
        cls = Btn("", "close", "ghost", "Close", self.accept, h=28)
        top.addWidget(cls)
        root.addLayout(top)

        # Giant Futuristic Neon Hero
        self.hero = _NeonHero(self)
        root.addWidget(self.hero)

        # Scrollable Changelog Sections
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setStyleSheet("QScrollArea{background:transparent;border:none;}")
        self.body_w = QWidget(); self.body_w.setStyleSheet("background:transparent;")
        self.body_lay = QVBoxLayout(self.body_w)
        self.body_lay.setContentsMargins(2, 4, 8, 8)
        self.body_lay.setSpacing(14)
        self.scroll.setWidget(self.body_w)
        root.addWidget(self.scroll, 1)

        # Bottom footer
        foot = QHBoxLayout()
        self.loc_lbl = QLabel("")
        self.loc_lbl.setStyleSheet("color:#64748b;font-size:11px;")
        foot.addWidget(self.loc_lbl); foot.addStretch()
        self.ok_btn = Btn("Got it!", "check", "accent", "", self.accept, h=32)
        foot.addWidget(self.ok_btn)
        root.addLayout(foot)

        self._rebuild_content()
        if parent is not None:
            pg = parent.frameGeometry()
            self.move(pg.center() - self.rect().center())

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton and e.position().y() < 150 and self.windowHandle():
            self.windowHandle().startSystemMove()

    def set_lang(self, lang):
        if self.lang == lang:
            return
        self.lang = lang
        self.lang_th.kind = "accent" if lang == "th" else "soft"; self.lang_th.update()
        self.lang_en.kind = "accent" if lang == "en" else "soft"; self.lang_en.update()
        self._rebuild_content()

    def _clear_lay(self, lay):
        while lay.count():
            it = lay.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
            elif it.layout():
                self._clear_lay(it.layout())

    def _make_sample(self, key):
        if key == "gpu": return _GpuRenderSample(self.body_w)
        if key == "curve": return _CurveSample(self.body_w)
        if key == "tlfx": return _TimelineFxSample(self.body_w)
        if key == "icons": return _IconCursorSample(self.body_w)
        return None

    def _rebuild_content(self):
        self._clear_lay(self.body_lay)
        th = (self.lang == "th")
        self.ok_btn.label = "เข้าใจแล้ว · เริ่มใช้งาน" if th else "Awesome · Let's Edit"
        self.ok_btn.update()
        sys_loc = QLocale.system().name()
        self.loc_lbl.setText(("ตรวจจับภาษาเครื่อง: " if th else "System Locale: ") + sys_loc)

        for _sec_id, sec_title, accent, items in _entries(self.lang):
            hdr = QLabel(sec_title)
            hdr.setStyleSheet(f"color:{accent};font-size:15px;font-weight:800;padding:4px 2px;")
            self.body_lay.addWidget(hdr)

            for title, desc, sample_key in items:
                card = QFrame()
                card.setObjectName("WNCard")
                card.setStyleSheet(f"QFrame#WNCard{{background:#0f1625;border:1px solid #1e293b;border-left:3px solid {accent};border-radius:12px;}}")
                cl = QVBoxLayout(card); cl.setContentsMargins(14, 10, 14, 10); cl.setSpacing(8)
                tl = QLabel(title)
                tl.setStyleSheet("color:#f1f5f9;font-size:13px;font-weight:700;border:none;background:transparent;")
                dl = QLabel(desc); dl.setWordWrap(True)
                dl.setStyleSheet("color:#94a3b8;font-size:12px;border:none;background:transparent;")
                cl.addWidget(tl); cl.addWidget(dl)
                sw = self._make_sample(sample_key)
                if sw is not None:
                    cl.addWidget(sw)
                self.body_lay.addWidget(card)
        self.body_lay.addStretch()
