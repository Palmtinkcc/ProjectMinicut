"""What's New (Version 40 Patch A): a full release showcase, TH/EN, with its own typefaces."""
import ast
import os
import threading
import time
import urllib.request

from PySide6.QtCore import QLocale, Signal
from PySide6.QtGui import QFontDatabase, QFontMetricsF
from ..shared.deps import *
from ..shared.core import EASE_PRESETS
from ..shared.theme import UI
from .whatsnew_samples import _CurveSample, _TimelineFxSample, _IconCursorSample

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_FONT_DIR = os.path.join(_ROOT, "fonts", "whatsnew")
_GF = "https://raw.githubusercontent.com/google/fonts/main/ofl/"
_FONTS = (  # Google Fonts, SIL Open Font License
    "chakrapetch/ChakraPetch-Bold.ttf", "chakrapetch/ChakraPetch-SemiBold.ttf",
    "ibmplexsansthai/IBMPlexSansThai-Regular.ttf", "ibmplexsansthai/IBMPlexSansThai-SemiBold.ttf",
)
HEAD, BODY = "Chakra Petch", "IBM Plex Sans Thai"
# effect folders that already shipped in 0.37.3.4
_OLD_FX = {"boxblur", "chromab", "emboss", "exposure", "flip_layer", "mirror", "smart_key"}

# the app's blue-black theme
INK, PANEL, LINE, TEXT, DIM = "#070b14", "#0d1425", "#1c2a48", "#eef4ff", "#9fb3d9"
CYAN, BLUE = UI["ui_accent"], UI["ui_accent2"]


def _missing_fonts():
    return [f for f in _FONTS if not os.path.isfile(os.path.join(_FONT_DIR, os.path.basename(f)))]


def _register_fonts():
    if os.path.isdir(_FONT_DIR):
        for n in os.listdir(_FONT_DIR):
            if n.lower().endswith((".ttf", ".otf")):
                QFontDatabase.addApplicationFont(os.path.join(_FONT_DIR, n))


def _download_fonts():
    os.makedirs(_FONT_DIR, exist_ok=True)
    for f in _missing_fonts():
        with urllib.request.urlopen(_GF + f, timeout=15) as r:
            data = r.read()
        path = os.path.join(_FONT_DIR, os.path.basename(f))
        with open(path + ".part", "wb") as out:
            out.write(data)
        os.replace(path + ".part", path)


def _font(family, px, weight=QFont.Normal):
    f = QFont()
    f.setFamilies([family, "Leelawadee UI", "Segoe UI"])
    f.setPixelSize(px)
    f.setWeight(weight)
    return f


def _label(text, px, color=TEXT, family=BODY, weight=QFont.Normal):
    w = QLabel(text)
    w.setWordWrap(True)
    w.setFont(_font(family, px, weight))
    # the font goes in the style sheet too, so an app-wide style sheet cannot replace it
    w.setStyleSheet(f"color:{color};background:transparent;border:none;font-family:'{family}';"
                    f"font-size:{px}px;font-weight:{int(weight)};")
    return w


def _new_effects():
    """(name, one-line description) of every effect folder added since 0.37.3.4, read from disk."""
    base, out = os.path.join(_ROOT, "fx"), []
    for d in sorted(os.listdir(base)):
        path = os.path.join(base, d, "effect.py")
        if d in _OLD_FX or not os.path.isfile(path):
            continue
        try:
            with open(path, encoding="utf-8") as fh:
                doc = (ast.get_docstring(ast.parse(fh.read())) or "").strip().split("\n")[0]
        except (OSError, SyntaxError, ValueError):
            doc = ""
        out.append((d.replace("_", " ").title(), doc))
    return out


# (id, (th, en) name, (th, en) headline, [((th, en) title, (th, en) text)], live sample)
CHAPTERS = [
    ("fx", ("เอฟเฟกต์", "Effects"), ("คลังเอฟเฟกต์ที่ใหญ่ขึ้นทั้งคลัง", "A far bigger effect library"), [
        (("GPU เป็นหลัก", "GPU first"), ("ถ้าเครื่องมี GPU เอฟเฟกต์ที่มีเวอร์ชัน GPU จะรันบน GPU ถ้าใช้ไม่ได้จะเตือนสีแดง และรันต่อบน CPU เพื่อไม่ให้งานหาย", "Effects with a GPU version run on the GPU. If it fails you get a red warning and the CPU keeps your project alive.")),
        (("เตรียมเอฟเฟกต์ล่วงหน้า", "Prewarm"), ("คอมไพล์ Shader และเตรียมตัวอักษรก่อนคลิปแสดงครั้งแรก", "Shaders compile and glyphs rasterise before a clip is first shown.")),
        (("ดูว่าใครเรนเดอร์", "Render telemetry"), ("Show Frame Detail บอกสัดส่วนเวลา CPU/GPU ต่อเฟรม และอุปกรณ์ที่รันแต่ละเอฟเฟกต์", "Show Frame Detail splits each frame's time into CPU and GPU, per effect.")),
    ], None),
    ("text", ("ข้อความและซับ", "Text & subtitles"), ("ตัวอักษรขยับได้ ภาษาไทยไม่แตก", "Moving letters, Thai kept intact"), [
        (("เอฟเฟกต์ข้อความบน GPU", "GPU text effects"), ("ดัดรูป ขยับรายตัว เงา สีเติม และเส้น โดยสระและวรรณยุกต์ไทยไปพร้อมตัวอักษร", "Warps, per-letter motion, shadows, fills and lines. Thai vowels and tone marks move with their letter.")),
        (("ซับไตเติลอัตโนมัติ", "Auto subtitles"), ("ถอดเสียงด้วย whisper.cpp ตรวจคำ แล้วใส่ลงไทม์ไลน์ รองรับ SRT (ดาวน์โหลดโมเดลก่อนใช้)", "Transcribe with whisper.cpp, check the words, insert. SRT supported; the model is downloaded first.")),
        (("เทมเพลตซับ .mcsub", "Subtitle templates"), ("รวมสไตล์ เอฟเฟกต์ และอนิเมชั่นเข้า วน ออก ส่งให้คนอื่นใช้ต่อได้", "Style, effects and enter, loop, leave animation in one shareable file.")),
    ], None),
    ("time", ("ไทม์ไลน์", "Timeline"), ("ตัดต่อเร็วขึ้น และเห็นว่าเพิ่งทำอะไร", "Faster edits you can see"), [
        (("ตัดช่วงเงียบ", "Dead air cut"), ("Silero VAD หาช่วงที่มีคนพูด ดูคลื่นเสียง ลากเส้นระดับเสียง และฟังก่อนกับหลังตัดได้", "Silero VAD finds speech. Preview the waveform, drag the noise line, listen before and after.")),
        (("Tool Wheel", "Tool wheel"), ("คลิกขวาที่คลิปเพื่อเปิดวงล้อเครื่องมือ เลือกด้วยเมาส์หรือลูกล้อ กด Esc เพื่อยกเลิก", "Right-click a clip. Point or scroll, click to use, Esc to cancel.")),
        (("Group Modify", "Group modify"), ("เลือกหลายคลิปแล้วปรับพร้อมกัน แบบบวกเพิ่ม (±) หรือแทนค่า (=)", "Edit several clips at once, by offset (±) or replace (=).")),
        (("ล็อกจังหวะบีท", "Lock to beat"), ("เส้นบีทบนไทม์ไลน์ และให้จุด Mark ดูดเข้าจังหวะ", "Beat lines on the timeline, with marks snapping to them.")),
        (("อนิเมชั่นตอบการกระทำ", "Action animations"), ("คัดลอกมีแสงเหลือง ลบแล้วคลิปแยกร่วง Undo ลอยกลับ ปิดได้ในตั้งค่า", "Copy glows yellow, delete splits and drops, undo rises back. Can be turned off.")),
    ], _TimelineFxSample),
    ("key", ("คีย์เฟรมและ Curve", "Keys & curves"), ("คุมจังหวะได้ละเอียดกว่าเดิม", "Finer control of motion"), [
        (("หลายโหมด พร้อมรายการโปรด", "Curve modes and favorites"), ("ค้นหา Preset ติดดาว และกลับด้านเส้นโค้งได้ คลิกตัวอย่างด้านล่างเพื่อสลับแบบ", "Search presets, star them, reverse a curve. Click the sample to switch.")),
        (("จัดการคีย์ที่เลือก", "Selected keys"), ("คัดลอก วาง ทำซ้ำ ลบ และกลับลำดับคีย์เฟรม", "Copy, paste, duplicate, delete and reverse keyframes.")),
        (("ตัดคลิปแล้วอนิเมชั่นไม่เพี้ยน", "Cuts keep motion"), ("แต่ละท่อนเก็บการเคลื่อนไหวเดิม และมีเส้นประโยงคีย์ตามรูปโค้ง", "Each piece keeps its animation; dashed links follow the curve.")),
    ], _CurveSample),
    ("node", ("สร้างเอฟเฟกต์", "FX nodes"), ("ต่อโหนด สร้างเอฟเฟกต์ของคุณเอง", "Wire up your own effects"), [
        (("Shader Node 79 ชนิด", "79 shader nodes"), ("แบ่ง 9 หมวด คอมไพล์เป็น Uber-shader และตัดโหนดที่ไม่ได้ใช้ออก", "9 categories, compiled into one shader with unused nodes removed.")),
        (("ออกแบบการ์ดเอฟเฟกต์", "Design the effect card"), ("ลากจัดตำแหน่งปุ่มปรับค่า แถบไล่สีหลายจุด และเลือกพื้นที่บนภาพ", "Drag controls into place, multi-stop gradients, on-picture area picker.")),
    ], None),
    ("bone", ("Bone2D", "Bone2D"), ("หุ่นเชิดที่ปั้นง่ายขึ้น", "Easier puppet rigging"), [
        (("Auto Mesh", "Auto mesh"), ("สร้าง Mesh แบบ Live2D พร้อม Preset และดูผลสด", "Live2D-style mesh generation with presets and live preview.")),
        (("เครื่องมือ Mesh", "Mesh tools"), ("ตัดชิ้นส่วน รวมจุด สะท้อน Mesh และแบ่งเส้นขอบ", "Cut parts, merge vertices, mirror, subdivide edges.")),
        (("คีย์และเชื่อมกระดูก", "Keys and links"), ("คัดลอกและวางคีย์ได้ เชื่อมกระดูกอัตโนมัติด้วย Ctrl+R", "Copy and paste keys; Ctrl+R connects bones automatically.")),
    ], None),
    ("ui", ("หน้าตาและการใช้งาน", "Look & feel"), ("รายละเอียดที่จับต้องได้", "Details you can feel"), [
        (("ไอคอน Material", "Material icons"), ("ไอคอนชุดเดียวกันทั้งโปรแกรม อ่านความหมายได้ชัดขึ้น", "One consistent, clearer icon set.")),
        (("เคอร์เซอร์ Bibata", "Bibata cursor"), ("เคอร์เซอร์ Modern Ice พร้อมแสงรอบเมาส์", "Modern Ice cursor with a light aura.")),
        (("ปรับธีมและขนาด", "Theme and scale"), ("ปรับความมนของปุ่ม อนิเมชั่น และย่อหน้าจอโปรแกรมให้พอดีจอเล็กบน Windows", "Corner radius and animation settings; the UI shrinks to fit small Windows screens.")),
    ], _IconCursorSample),
]


class _Hero(QWidget):
    """The big '40'. A playhead crosses it once and turns the outline into colour."""

    def __init__(self, lang):
        super().__init__()
        self.th = lang == "th"
        self.setFixedHeight(290)
        self.t0 = time.monotonic()
        self.tm = QTimer(self)
        self.tm.setInterval(16)
        self.tm.timeout.connect(self._tick)

    def showEvent(self, e):
        self.t0 = time.monotonic()
        self.tm.start()

    def _tick(self):
        if time.monotonic() - self.t0 > 1.8:
            self.tm.stop()
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        k = min(1.0, (time.monotonic() - self.t0) / 1.6)
        k = 1 - (1 - k) ** 3
        big = _font(HEAD, 250, QFont.Bold)
        path = QPainterPath()
        path.addText(0, 228, big, "40")
        br = path.boundingRect()
        path.translate(-br.left() + 4, 0)
        br = path.boundingRect()
        p.setPen(QPen(QColor(LINE), 2))
        p.drawPath(path)
        x = br.left() + br.width() * k
        p.save()
        p.setClipRect(QRectF(0, 0, x, self.height()))
        g = QLinearGradient(br.topLeft(), br.bottomRight())
        g.setColorAt(0, QColor(CYAN))
        g.setColorAt(1, QColor(BLUE))
        p.fillPath(path, QBrush(g))
        p.restore()
        p.setPen(QPen(QColor(CYAN), 2))
        p.drawLine(QPointF(x, 18), QPointF(x, 252))
        for i in range(0, int(self.width()), 12):
            p.drawLine(QPointF(i, 262), QPointF(i, 274 if i % 60 == 0 else 267))
        tx = br.right() + 36
        w = self.width() - tx
        p.setPen(QColor(TEXT))
        p.setFont(_font(HEAD, 46, QFont.Bold))
        p.drawText(QRectF(tx, 40, w, 62), Qt.AlignLeft | Qt.AlignVCenter, "MiniCut")
        p.setPen(QColor(CYAN))
        p.setFont(_font(HEAD, 26, QFont.DemiBold))
        p.drawText(QRectF(tx, 100, w, 38), Qt.AlignLeft | Qt.AlignVCenter, "Version 40 Patch A")
        p.setPen(QColor(DIM))
        p.setFont(_font(BODY, 17))
        p.drawText(QRectF(tx, 150, w, 90), Qt.AlignLeft | Qt.TextWordWrap,
                   "อัปเดตครั้งใหญ่จาก 0.37.3.4 เอฟเฟกต์ ข้อความ ไทม์ไลน์ และ Bone2D ยกระดับพร้อมกัน"
                   if self.th else "The big step up from 0.37.3.4: effects, text, timeline and Bone2D.")


class WhatsNewDialog(QDialog):
    fonts_ready = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        _register_fonts()
        self.lang = "th" if QLocale.system().name().lower().startswith("th") else "en"
        self.effects = _new_effects()
        self.setWindowTitle("MiniCut — What's New")
        self.setModal(True)
        screen = (parent.screen() if parent else QApplication.primaryScreen()).availableGeometry()
        self.resize(min(1160, screen.width() - 60), min(780, screen.height() - 80))
        self.setStyleSheet(
            f"QDialog{{background:{INK};}} QScrollArea,QWidget#page{{background:{INK};border:none;}}"
            f"QPushButton{{background:transparent;color:{DIM};border:none;border-radius:8px;padding:9px 12px;"
            f"text-align:left;font-family:'{BODY}';font-size:14px;}}"
            f"QPushButton:hover{{background:{PANEL};color:{TEXT};}} QPushButton:focus{{border:1px solid {CYAN};}}"
            f"QPushButton:checked{{background:{CYAN};color:{INK};font-weight:600;}}"
            f"QLineEdit{{background:{PANEL};color:{TEXT};border:1px solid {LINE};border-radius:8px;padding:8px 12px;"
            f"font-family:'{BODY}';font-size:14px;}}")
        self.root = QVBoxLayout(self)
        self.root.setContentsMargins(0, 0, 0, 0)
        self.body = None
        self._build()
        self.fonts_ready.connect(self._fonts_arrived)
        if _missing_fonts():
            threading.Thread(target=self._fetch, daemon=True).start()

    def _fetch(self):
        try:
            _download_fonts()
            self.fonts_ready.emit()
        except Exception as ex:  # offline: keep the fallback fonts, try again next time
            print("What's New fonts not downloaded:", ex)

    def _fonts_arrived(self):
        _register_fonts()
        self._build()

    def _t(self, pair):
        return pair[0 if self.lang == "th" else 1]

    def _set_lang(self, lang):
        self.lang = lang
        # rebuild after the click has finished, because it deletes the clicked button
        QTimer.singleShot(0, self._build)

    def _build(self):
        if self.body is not None:
            self.root.removeWidget(self.body)
            self.body.hide()
            self.body.deleteLater()
        self.body = QWidget()
        self.root.addWidget(self.body)
        row = QHBoxLayout(self.body)
        row.setContentsMargins(16, 20, 0, 16)
        row.setSpacing(12)

        rail = QVBoxLayout()
        rail.setSpacing(4)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        page = QWidget(objectName="page")
        col = QVBoxLayout(page)
        col.setContentsMargins(28, 0, 32, 40)
        col.setSpacing(14)
        col.addWidget(_Hero(self.lang))

        stats = QHBoxLayout()
        for num, name in ((f"+{len(self.effects)}", ("โฟลเดอร์เอฟเฟกต์ใหม่", "new effect folders")),
                          (str(len(EASE_PRESETS)), ("Curve preset", "curve presets")),
                          ("79", ("Shader node", "shader nodes"))):
            box = QVBoxLayout()
            box.addWidget(_label(num, 56, CYAN, HEAD, QFont.Bold))
            box.addWidget(_label(self._t(name), 14, DIM))
            stats.addLayout(box, 1)
        col.addLayout(stats)

        anchors = []
        for cid, name, headline, items, sample in CHAPTERS:
            head = _label(self._t(headline), 30, TEXT, HEAD, QFont.Bold)
            head.setContentsMargins(0, 34, 0, 6)
            col.addWidget(head)
            anchors.append((self._t(name), head))
            grid = QGridLayout()
            grid.setSpacing(12)
            for i, (title, text) in enumerate(items):
                card = QFrame(objectName="c")
                card.setStyleSheet(f"QFrame#c{{background:{PANEL};border:1px solid {LINE};border-radius:14px;}}")
                box = QVBoxLayout(card)
                box.setContentsMargins(18, 16, 18, 18)
                box.addWidget(_label(self._t(title), 17, CYAN, BODY, QFont.DemiBold))
                box.addWidget(_label(self._t(text), 14, DIM))
                box.addStretch()
                wide = i == len(items) - 1 and i % 2 == 0
                grid.addWidget(card, i // 2, i % 2, 1, 2 if wide else 1)
            grid.setColumnStretch(0, 1)
            grid.setColumnStretch(1, 1)
            col.addLayout(grid)
            if sample:
                s = sample()
                s.setFont(_font(BODY, 12))
                col.addWidget(s)
            if cid == "fx":
                self._effect_list(col)
        col.addStretch()
        self.scroll.setWidget(page)

        for text, target in anchors:
            b = QPushButton(text)
            b.setCursor(Qt.PointingHandCursor)
            b.setAutoDefault(False)
            b.clicked.connect(lambda _=False, w=target: self.scroll.verticalScrollBar().setValue(w.y()))
            rail.addWidget(b)
        rail.addStretch()
        langs = QHBoxLayout()
        for code, text in (("th", "ไทย"), ("en", "English")):
            b = QPushButton(text)
            b.setCheckable(True)
            b.setChecked(self.lang == code)
            b.setAutoDefault(False)
            b.clicked.connect(lambda _=False, c=code: self._set_lang(c))
            langs.addWidget(b)
        rail.addLayout(langs)
        close = QPushButton(self._t(("เริ่มตัดต่อ", "Start editing")))
        close.setCheckable(True)
        close.setChecked(True)
        close.clicked.connect(self.accept)
        rail.addWidget(close)
        side = QWidget()
        side.setFixedWidth(190)
        side.setLayout(rail)
        row.addWidget(side)
        row.addWidget(self.scroll, 1)

    def _effect_list(self, col):
        col.addWidget(_label(self._t((f"รายชื่อเอฟเฟกต์ใหม่ทั้งหมด {len(self.effects)} รายการ",
                                      f"All {len(self.effects)} new effects")), 17, TEXT, BODY, QFont.DemiBold))
        search = QLineEdit()
        search.setPlaceholderText(self._t(("ค้นหาเอฟเฟกต์ เช่น glitch, blur", "Search effects, e.g. glitch, blur")))
        col.addWidget(search)
        holder = QWidget()
        grid = QGridLayout(holder)
        grid.setContentsMargins(0, 0, 0, 0)
        cells = []
        for name, doc in self.effects:
            w = _label(name, 13, DIM)
            w.setParent(holder)
            w.setToolTip(doc)
            cells.append((w, f"{name} {doc}".lower()))

        def arrange(q=""):
            n = 0
            for w, key in cells:
                grid.removeWidget(w)
                show = q.lower().strip() in key
                if show:
                    grid.addWidget(w, n // 4, n % 4)
                    n += 1
                w.setVisible(show)

        col.addWidget(holder)
        arrange()
        search.textChanged.connect(arrange)
