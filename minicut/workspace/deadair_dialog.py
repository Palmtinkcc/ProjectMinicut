"""Auto dead-air cut window: waveform preview (green = kept, red = cut, orange = loud noise that is not a voice),
a noise line to drag, a few settings, click-to-switch segments and listening before / after."""
import sys, threading
from ..shared.deps import *
from ..shared.core import *
from ..shared.ui import *
from ..render.media import AUDIO
from ..render.noisecal import levels_db, HOP
from ..render import deadair as DA

GREEN, RED, ORANGE, YELLOW = QColor("#3ddc97"), QColor("#ff6b6b"), QColor("#ffa23a"), QColor("#ffd24a")
PRESETS = {"นุ่มนวล": (0.80, 0.20, 0.25, 0.30), "ปกติ": (0.45, 0.20, 0.12, 0.18), "กระชับ": (0.25, 0.15, 0.06, 0.08)}


class DeadAirGraph(QWidget):
    seek = Signal(float); toggle = Signal(float); noiseMoved = Signal(float)
    TOP, BOT, RIBBON = -3.0, -80.0, 26

    def __init__(self):
        super().__init__(); self.db = np.zeros(0); self.segs = []; self.noisy = []; self.total = 1.0; self.thr = -45.0
        self.head = 0.0; self.pps = 0.0; self._drag = False; self.setMinimumHeight(250); self.setMouseTracking(True)

    def set_width(self, view_w, zoom):
        self.pps = view_w * zoom / max(0.001, self.total); self.setMinimumWidth(max(1, int(view_w * zoom))); self.update()

    def _x(self, t): return t / self.total * self.width()
    def _t(self, x): return float(np.clip(x / max(1, self.width()) * self.total, 0, self.total))
    def _h(self): return self.height() - self.RIBBON - 4
    def _y(self, db): return self._h() - (np.clip(db, self.BOT, self.TOP) - self.BOT) / (self.TOP - self.BOT) * (self._h() - 8)
    def _db(self, y): return self.BOT + (self._h() - y) / (self._h() - 8) * (self.TOP - self.BOT)

    def paintEvent(self, e):
        p = QPainter(self); clip = e.rect(); h = self._h()
        p.fillRect(clip, QColor("#17171b"))
        for a, b, keep in self.segs:
            x0, x1 = self._x(a), self._x(b)
            if x1 < clip.left() or x0 > clip.right(): continue
            col = QColor(GREEN if keep else RED); col.setAlpha(28 if keep else 55)
            p.fillRect(QRectF(x0, 0, x1 - x0, h), col)
            r = QRectF(x0 + 0.5, h + 4, max(1.0, x1 - x0 - 1), self.RIBBON - 2)
            p.fillRect(r, QColor("#1f8a62" if keep else "#8f3a40"))
            if r.width() > 34:
                p.setPen(QColor("#ffffff")); p.drawText(r, Qt.AlignCenter, "เก็บ" if keep else "ตัด")
        n = len(self.db)
        if n:
            si = 0; ni = 0; per = n / max(1, self.width())
            for x in range(max(0, clip.left()), min(self.width(), clip.right() + 1)):
                i0 = min(n - 1, int(x * per)); i1 = max(i0 + 1, int((x + 1) * per)); t = self._t(x + 0.5)
                while si < len(self.segs) - 1 and t >= self.segs[si][1]: si += 1
                while ni < len(self.noisy) and t >= self.noisy[ni][1]: ni += 1
                loud_noise = ni < len(self.noisy) and self.noisy[ni][0] <= t
                keep = bool(self.segs) and self.segs[si][2]
                p.setPen(GREEN if keep else ORANGE if loud_noise else QColor("#6c6c78"))
                p.drawLine(QPointF(x + 0.5, h), QPointF(x + 0.5, self._y(self.db[i0:i1].max())))
        y = self._y(self.thr); p.setPen(QPen(YELLOW, 2)); p.drawLine(QPointF(clip.left(), y), QPointF(clip.right() + 1, y))
        p.setPen(QPen(QColor("#ffffff"), 1)); hx = self._x(self.head); p.drawLine(QPointF(hx, 0), QPointF(hx, self.height()))

    def mousePressEvent(self, e):
        if e.button() != Qt.LeftButton: return
        x, y = e.position().x(), e.position().y()
        if y > self._h(): self.toggle.emit(self._t(x))
        elif abs(y - self._y(self.thr)) <= 7: self._drag = True
        else: self.seek.emit(self._t(x))

    def mouseMoveEvent(self, e):
        y = e.position().y()
        if self._drag:
            self.thr = float(np.clip(self._db(y), -80, -10)); self.update(); self.noiseMoved.emit(self.thr)
        else:
            self.setCursor(Qt.SizeVerCursor if abs(y - self._y(self.thr)) <= 7 and y <= self._h() else Qt.PointingHandCursor)

    def mouseReleaseEvent(self, e): self._drag = False


class DeadAirDialog(QDialog):
    """exec(); when accepted, .segments holds [[start, end, keep]] in seconds from the clip's start point in the file."""
    def __init__(self, parent, clip):
        super().__init__(parent); self.clip = clip; self.segments = []; self.overrides = []
        self.setWindowTitle("ตัด Dead air อัตโนมัติ – " + clip.get("name", "")); self.setModal(True); self.resize(940, 640)
        self.mono = None; self.probs = None; self._progress = 0.0; self._error = ""; self._done = False; self._cancel = False
        self.sink = None; self.buf = None; self._parts = []
        self.setStyleSheet("QDialog { background: #1c1c21; }")     # the labels are light text: do not depend on the system theme
        v = QVBoxLayout(self); v.setContentsMargins(16, 14, 16, 14); v.setSpacing(10)
        intro = label("สีเขียว = เสียงพูดที่จะเก็บ · สีแดง = ช่วงที่จะตัด · คลื่นสีส้ม = เสียงดังที่ไม่ใช่เสียงพูด · "
                      "ลากเส้นเหลืองเพื่อตั้งระดับเสียงรบกวน · คลิกคลื่นเพื่อเลือกจุดเริ่มฟัง · คลิกแถบ เก็บ/ตัด ด้านล่างเพื่อสลับ", True, 12)
        intro.setWordWrap(True); v.addWidget(intro)
        self.graph = DeadAirGraph(); self.scroll = QScrollArea(); self.scroll.setWidget(self.graph); self.scroll.setWidgetResizable(True)
        self.scroll.setMinimumHeight(280); v.addWidget(self.scroll, 1)
        row = QHBoxLayout(); row.addWidget(label("ซูม", True, 12)); self.zoom = QSlider(Qt.Horizontal); self.zoom.setRange(0, 100); self.zoom.setFixedWidth(160); row.addWidget(self.zoom)
        row.addSpacing(12)
        self.play_cut = Btn("ฟังหลังตัด", "play", "soft", "ฟังเฉพาะช่วงที่เก็บ เริ่มจากเส้นสีขาว", lambda: self.play(True))
        self.play_all = Btn("ฟังต้นฉบับ", "play", "soft", "ฟังทั้งหมด เริ่มจากเส้นสีขาว", lambda: self.play(False))
        self.stop_btn = Btn("หยุด", "pause", "soft", "", self.stop)
        for b in (self.play_cut, self.play_all, self.stop_btn): row.addWidget(b)
        row.addStretch(); v.addLayout(row)

        grid = QGridLayout(); grid.setHorizontalSpacing(12); grid.setVerticalSpacing(6); self.spins = {}

        def spin(key, text, lo, hi, step, suffix, dec, r, c, tip):
            s = QDoubleSpinBox(); s.setRange(lo, hi); s.setSingleStep(step); s.setDecimals(dec); s.setSuffix(suffix)
            s.setValue(DA.DEFAULTS[key]); s.setButtonSymbols(QAbstractSpinBox.NoButtons); s.setToolTip((tip + "\n" if tip else "") + "พิมพ์ค่า หรือหมุนลูกกลิ้งเมาส์เพื่อปรับ"); s.valueChanged.connect(lambda _: self.recompute())
            grid.addWidget(label(text, True, 12), r, c); grid.addWidget(s, r, c + 1); self.spins[key] = s

        spin("noise_db", "ระดับเสียงรบกวน", -80, -10, 1, " dB", 0, 0, 0, "เสียงที่เบากว่าค่านี้ไม่นับเป็นคำพูด")
        spin("speech", "ความไวจับเสียงพูด", 5, 95, 5, " %", 0, 0, 2, "มาก = เก็บเสียงพูดเบาได้ดีขึ้น  น้อย = เข้มงวดกับเสียงรบกวน")
        spin("min_silence", "เงียบนานเกินนี้จึงตัด", 0.05, 5, 0.05, " วิ", 2, 0, 4, "")
        spin("min_speech", "ทิ้งเสียงที่สั้นกว่า", 0.0, 2, 0.05, " วิ", 2, 1, 0, "")
        spin("pad_before", "เผื่อก่อนคำพูด", 0.0, 1, 0.02, " วิ", 2, 1, 2, "")
        spin("pad_after", "เผื่อหลังคำพูด", 0.0, 1, 0.02, " วิ", 2, 1, 4, "")
        v.addLayout(grid)
        pr = QHBoxLayout(); pr.addWidget(label("แบบสำเร็จรูป", True, 12))
        for name in PRESETS: pr.addWidget(Btn(name, None, "soft", "", lambda _=False, n=name: self.preset(n)))
        pr.addWidget(Btn("เดาระดับเสียงรบกวน", None, "soft", "", self.guess))
        pr.addWidget(Btn("ล้างการสลับเอง", None, "soft", "", self.clear_overrides)); pr.addStretch(); v.addLayout(pr)
        self.info = label("", True, 12); self.info.setWordWrap(True); v.addWidget(self.info)
        foot = QHBoxLayout()
        foot.addWidget(label("ตัดเฉพาะคลิปนี้ และเลื่อนคลิปถัดไปในแทร็กเดียวกันมาชิด (แทร็กอื่นไม่ขยับ) · กด Ctrl+Z เพื่อย้อนกลับได้", True, 11))
        foot.addStretch(); foot.addWidget(Btn("ยกเลิก", None, "soft", "", self.reject))
        self.ok = Btn("ตัดเลย", None, "accent", "", self.accept); self.ok.setEnabled(False); foot.addWidget(self.ok); v.addLayout(foot)

        self.graph.seek.connect(self.set_head); self.graph.toggle.connect(self.toggle_at)
        self.graph.noiseMoved.connect(lambda x: self.spins["noise_db"].setValue(round(x)))
        self.zoom.valueChanged.connect(lambda _: self._fit())
        self.timer = QTimer(self); self.timer.timeout.connect(self._tick); self.timer.start(50)
        self.info.setText("กำลังอ่านเสียง…")
        self.thread = threading.Thread(target=self._analyse, daemon=True); self.thread.start()

    # ---- analysis (worker thread: no widgets here) ----
    def _analyse(self):
        try:
            data = AUDIO.load(self.clip["path"])
            if data is None or not len(data): raise ValueError("คลิปนี้ไม่มีเสียงให้วิเคราะห์")
            i0 = max(0, int(self.clip["inp"] * SR)); i1 = min(len(data), int(src_time(self.clip, self.clip["dur"]) * SR))
            if i1 - i0 < HOP * 4: raise ValueError("คลิปสั้นเกินไป")
            raw = np.array(data[i0:i1], np.int16)
            mono = raw.mean(axis=1, dtype=np.float32) / 32768.0 if raw.ndim == 2 else raw.astype(np.float32) / 32768.0
            db = levels_db(mono)
            probs = DA.speech_probs(mono, SR, progress=lambda f: setattr(self, "_progress", f), cancelled=lambda: self._cancel)
            if probs is None: return
            self.raw = raw; self.db = db; self.levels = DA.frame_levels(db, len(probs)); self.probs = probs; self.mono = mono
        except ImportError as ex:
            self._error = ("โหลด onnxruntime ไม่ได้ จึงยังวิเคราะห์เสียงไม่ได้\n\nPython ที่โปรแกรมใช้อยู่: %d.%d.%d\n%s\n\nข้อผิดพลาด: %s\n\n%s"
                           % (*sys.version_info[:3], sys.executable, ex,
                              "onnxruntime ยังไม่รองรับ Python รุ่นนี้ ให้ลบโฟลเดอร์ .venv แล้วรัน  py -3.14 -m venv .venv  จากนั้นเปิด Run_MiniCut.bat"
                              if sys.version_info >= (3, 15) else "ลองติดตั้งด้วยคำสั่ง:  \"%s\" -m pip install --force-reinstall onnxruntime" % sys.executable))
        except Exception as ex:
            self._error = "วิเคราะห์เสียงไม่สำเร็จ: %s" % ex
        finally:
            self._done = True

    def _tick(self):
        if self._done is True:
            self._done = None
            if self._error: self._show_error(self._error)
            elif self.mono is not None:
                self.graph.db = self.db; self.graph.total = len(self.mono) / SR; self._fit(); self.guess()
        elif self._done is False and self._progress:
            self.info.setText("กำลังหาเสียงพูด… %d %%" % (self._progress * 100))
        if self.sink is not None: self._follow()

    def _show_error(self, text):
        """In place of the empty graph, big enough to read and to copy."""
        box = QLabel(text); box.setWordWrap(True); box.setAlignment(Qt.AlignCenter); box.setTextInteractionFlags(Qt.TextSelectableByMouse)
        box.setStyleSheet("color:#ffd24a;background:#17171b;font-size:14px;padding:24px;")
        self.scroll.takeWidget(); self.scroll.setWidget(box); self.graph.setParent(self); self.graph.hide(); self.info.setText("")
        for w in (self.zoom, self.play_cut, self.play_all, self.stop_btn, *self.spins.values()): w.setEnabled(False)

    # ---- settings -> segments ----
    def settings(self): return {k: s.value() for k, s in self.spins.items()}

    def recompute(self):
        if self.probs is None: return
        self.stop(); s = self.settings(); total = self.graph.total
        segs = DA.apply_overrides(DA.find_segments(self.probs, self.levels, total, s), self.overrides)
        self.segments = segs; self.graph.segs = segs; self.graph.thr = s["noise_db"]; self.graph.noisy = DA.noise_only(self.probs, self.levels, s); self.graph.update()
        kept = sum(b - a for a, b, k in segs if k); cuts = sum(1 for g in segs if not g[2])
        if kept <= 0: self.info.setText("ไม่พบเสียงพูดตามค่าที่ตั้งไว้ ลองลดระดับเสียงรบกวน หรือเพิ่มความไว")
        else: self.info.setText("ตัด %d ช่วง · ความยาว %.1f วิ → %.1f วิ (หายไป %.1f วิ ของไฟล์)" % (cuts, total, kept, total - kept))
        self.ok.setEnabled(kept > 0 and cuts > 0)

    def guess(self):
        if self.probs is None: return
        s = self.spins["noise_db"]; s.blockSignals(True); s.setValue(DA.guess_noise(self.db)); s.blockSignals(False); self.recompute()

    def preset(self, name):
        for key, val in zip(("min_silence", "min_speech", "pad_before", "pad_after"), PRESETS[name]):
            s = self.spins[key]; s.blockSignals(True); s.setValue(val); s.blockSignals(False)
        self.recompute()

    def toggle_at(self, t):
        g = next((g for g in self.segments if g[0] <= t < g[1]), None)
        if g is None: return
        keep = not g[2]; mid = (g[0] + g[1]) / 2
        self.overrides = [(x, k) for x, k in self.overrides if not g[0] <= x < g[1]] + [(mid, keep)]
        self.recompute()

    def clear_overrides(self): self.overrides = []; self.recompute()

    def _fit(self):
        if self.probs is None: return
        view = self.scroll.viewport().width(); zmax = max(1.0, self.graph.total * 200 / max(1, view))
        zoom = zmax ** (self.zoom.value() / 100.0); zoom = min(zoom, 16000000 / max(1, view))      # Qt's widest widget
        self.graph.set_width(view, zoom)

    def resizeEvent(self, e):
        super().resizeEvent(e); self._fit()

    # ---- listening ----
    def set_head(self, t):
        self.stop(); self.graph.head = t; self.graph.update()

    def play(self, cut):
        if self.mono is None or not HAS_AUDIO: return
        self.stop()
        h = self.graph.head; total = self.graph.total
        parts = [[max(a, h), b] for a, b, k in (self.segments if cut else [[0, total, True]]) if k and b > h]
        chunks = []; used = []; length = 0.0
        for a, b in parts:
            b = min(b, a + 120 - length)                        # at most two minutes per press
            if b <= a: break
            chunks.append(self.raw[int(a * SR):int(b * SR)]); used.append((a, b)); length += b - a
        if not chunks: return
        fmt = QAudioFormat(); fmt.setSampleRate(SR); fmt.setChannelCount(2 if self.raw.ndim == 2 else 1); fmt.setSampleFormat(QAudioFormat.SampleFormat.Int16)
        self.buf = QBuffer(self); self.buf.setData(QByteArray(np.concatenate(chunks).tobytes())); self.buf.open(QIODevice.ReadOnly)
        self._parts = used; self.sink = QAudioSink(QMediaDevices.defaultAudioOutput(), fmt, self); self._start = h; self.sink.start(self.buf)

    def _follow(self):
        done = self.sink.processedUSecs() / 1e6; t = None
        for a, b in self._parts:
            if done < b - a: t = a + done; break
            done -= b - a
        if t is None or (self.buf.atEnd() and self.sink.state().name == "IdleState"): self.stop(); return
        self.graph.head = t; self.graph.update(); self.scroll.ensureVisible(int(self.graph._x(t)), 0, 60, 0)

    def stop(self):
        if self.sink is None: return
        self.sink.stop(); self.sink.deleteLater(); self.sink = None
        self.graph.head = getattr(self, "_start", 0.0); self.graph.update()

    def done(self, r):
        self._cancel = True; self.timer.stop(); self.stop(); super().done(r)
