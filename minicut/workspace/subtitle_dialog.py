"""Auto subtitle window (transcribe, check the words, insert) and the subtitle template window."""
import sys, threading
from .groupmod import apply_label
from ..shared.deps import *
from ..shared.core import *
from ..shared.core import _sel_clips
from PySide6.QtGui import QFontDatabase
from ..shared.ui import *
from ..render.media import AUDIO, MediaPool
from ..render.renderer import Renderer
from ..render import subtitles as S, subtemplate as T, deadair as DA
from ..render.noisecal import levels_db


# explicit colours: without them the window follows the system theme and the light labels vanish on a light one
STYLE = "QDialog{background:#1c1c21;} QCheckBox{color:#e8e8ee;background:transparent;}"


def _toast(msg): QToolTip.showText(QCursor.pos(), msg)


class TemplatePreview(QLabel):
    """The template on a sample line, playing through the real renderer."""
    def __init__(self, w, h):
        super().__init__(); self.pw, self.ph = w, h; self.setFixedSize(384, int(384 * h / w) if h / w <= 1 else 384)
        if h > w: self.setFixedSize(int(384 * w / h), 384)
        self.proj = None; self.t = 0.0; self.renderer = Renderer(MediaPool())
        self.timer = QTimer(self); self.timer.timeout.connect(self._tick); self.timer.start(66)

    def show_template(self, tpl):
        p = Project("preview", self.pw, self.ph, 30); p.bg = "#30343c"
        c = make_clip("text", "", p.tracks[0]["id"], 0.0, 2.6); c["text"] = "ตัวอย่างซับไตเติล"
        T.apply(c, tpl, self.pw, self.ph); p.clips = [c]; self.proj = p; self.t = 0.0; self.renderer.version += 1

    def _tick(self):
        if self.proj is None or not self.isVisible(): return
        try:
            fr = np.ascontiguousarray(self.renderer.render(self.proj, self.t, self.width() / self.pw))
            h, w = fr.shape[:2]; fmt = QImage.Format_BGR888 if fr.shape[2] == 3 else QImage.Format_ARGB32
            self.setPixmap(QPixmap.fromImage(QImage(fr.data, w, h, fr.strides[0], fmt).copy()))
        except Exception as ex:
            self.setText("แสดงตัวอย่างไม่ได้: %s" % ex); self.proj = None
        self.t = (self.t + 0.066) % 2.6


class TemplateDialog(QDialog):
    """Pick, make, share and apply templates."""
    def __init__(self, app, parent=None):
        super().__init__(parent or app); self.app = app; self.setStyleSheet(STYLE); self.setWindowTitle("เทมเพลตซับไตเติล"); self.resize(860, 520)
        self.items = []
        lay = QHBoxLayout(self); left = QVBoxLayout(); lay.addLayout(left, 1)
        self.list = QListWidget(); left.addWidget(self.list, 1)
        r = QHBoxLayout(); r.addWidget(Btn("นำเข้าไฟล์…", None, "soft", "", self.do_import)); r.addWidget(Btn("ส่งออกไฟล์…", None, "soft", "", self.do_export))
        self.del_btn = Btn("ลบ", None, "danger", "", self.do_delete); r.addWidget(self.del_btn); left.addLayout(r)
        left.addWidget(Btn(apply_label(app, "ใช้กับคลิปข้อความที่เลือก"), None, "accent", "", self.do_apply))
        right = QVBoxLayout(); lay.addLayout(right)
        self.preview = TemplatePreview(app.proj.w, app.proj.h); right.addWidget(self.preview, 0, Qt.AlignCenter)
        right.addWidget(label("สร้างใหม่: แต่งคลิปข้อความ (ฟอนต์ สี ตำแหน่ง เอฟเฟกต์ keyframe) เลือกคลิปนั้น แล้วบันทึกที่นี่", True, 11))
        g = QGridLayout(); right.addLayout(g)
        self.name = QLineEdit(); self.name.setPlaceholderText("ชื่อเทมเพลต"); g.addWidget(label("ชื่อ", False), 0, 0); g.addWidget(self.name, 0, 1, 1, 3)
        self.combo = {}; self.num = {}
        for row, (key, text, options, nkey, ntext, default) in enumerate((
                ("in", "อนิเมชันเข้า", T.IN_OUT, "in_dur", "เวลา (วิ)", .25), ("loop", "เล่นตลอด", T.LOOPS, "period", "รอบละ (วิ)", .8),
                ("out", "อนิเมชันออก", T.IN_OUT, "out_dur", "เวลา (วิ)", .2)), 1):
            cb = QComboBox(); [cb.addItem(t, k) for k, t in options]; s = QDoubleSpinBox(); s.setRange(.05, 5); s.setSingleStep(.05); s.setValue(default)
            g.addWidget(label(text, False), row, 0); g.addWidget(cb, row, 1); g.addWidget(label(ntext, True), row, 2); g.addWidget(s, row, 3)
            self.combo[key] = cb; self.num[nkey] = s; cb.currentIndexChanged.connect(self._draft); s.valueChanged.connect(self._draft)
        self.use_keys = QCheckBox("ใช้ keyframe ของคลิปที่เลือกด้วย (ถ้ามี จะแทนอนิเมชันสำเร็จรูปของค่านั้น)"); self.use_keys.setChecked(True)
        self.use_keys.toggled.connect(self._draft); right.addWidget(self.use_keys)
        right.addWidget(Btn("บันทึกคลิปที่เลือกเป็นเทมเพลต", "text", "soft", "", self.do_save)); right.addStretch()
        self.list.currentRowChanged.connect(self._picked); self.reload()

    def _text_clip(self):
        c = self.app.sel_clip()
        return c if c and c.get("kind") == "text" else None

    def reload(self, select=None):
        self.items = T.all_templates(); self.list.blockSignals(True); self.list.clear()
        for t, builtin in self.items: self.list.addItem(t["name"] + ("   (ในโปรแกรม)" if builtin else ""))
        self.list.blockSignals(False)
        names = [t["name"] for t, _ in self.items]
        self.list.setCurrentRow(names.index(select) if select in names else 0)

    def current(self):
        i = self.list.currentRow()
        return self.items[i] if 0 <= i < len(self.items) else (None, True)

    def _picked(self, _i):
        t, builtin = self.current()
        if not t: return
        self.del_btn.setEnabled(not builtin)
        for k, cb in self.combo.items(): cb.blockSignals(True); cb.setCurrentIndex(max(0, cb.findData(t["anim"].get(k, "none")))); cb.blockSignals(False)
        for k, s in self.num.items(): s.blockSignals(True); s.setValue(t["anim"].get(k, s.value())); s.blockSignals(False)
        self.preview.show_template(t)

    def _anim(self):
        a = {k: cb.currentData() for k, cb in self.combo.items()}; a.update({k: s.value() for k, s in self.num.items()}); return a

    def _from_editor(self, name):
        c = self._text_clip()
        if c: return T.capture(c, name, self._anim(), self.app.proj.w, self.app.proj.h, self.use_keys.isChecked())
        t = copy.deepcopy(self.current()[0]); t["name"] = name; t["anim"].update(self._anim()); return t

    def _draft(self, *_):
        try: self.preview.show_template(self._from_editor("draft"))
        except Exception as ex: self.preview.setText(str(ex))

    def do_save(self):
        name = self.name.text().strip()
        if not self._text_clip(): _toast("เลือกคลิปข้อความบนไทม์ไลน์ก่อน"); return
        if not name or any(b["name"] == name for b in T.BUILTIN): _toast("ตั้งชื่อที่ไม่ซ้ำกับของในโปรแกรม"); return
        if any(t["name"] == name for t, _ in self.items) and QMessageBox.question(self, "บันทึกทับ", "มีเทมเพลตชื่อนี้แล้ว บันทึกทับไหม") != QMessageBox.Yes: return
        try: T.save(self._from_editor(name))
        except Exception as ex: QMessageBox.warning(self, "บันทึกไม่สำเร็จ", str(ex)); return
        self.reload(name)

    def do_import(self):
        path, _ = QFileDialog.getOpenFileName(self, "นำเข้าเทมเพลต", "", "MiniCut subtitle (*.mcsub)")
        if not path: return
        try: t = T.import_file(path)
        except Exception as ex: QMessageBox.warning(self, "นำเข้าไม่สำเร็จ", str(ex)); return
        if t["style"]["font"] not in QFontDatabase.families():
            QMessageBox.information(self, "ไม่มีฟอนต์", "เครื่องนี้ไม่มีฟอนต์ %s จะใช้ฟอนต์สำรองแทน" % t["style"]["font"])
        self.reload(t["name"])

    def do_export(self):
        t = self.current()[0]
        if not t: return
        path, _ = QFileDialog.getSaveFileName(self, "ส่งออกเทมเพลต", t["name"] + T.EXT, "MiniCut subtitle (*.mcsub)")
        if not path: return
        try:
            with open(path, "w", encoding="utf-8") as f: json.dump(t, f, ensure_ascii=False, indent=1)
        except OSError as ex: QMessageBox.warning(self, "ส่งออกไม่สำเร็จ", str(ex))

    def do_delete(self):
        t, builtin = self.current()
        if t and not builtin and QMessageBox.question(self, "ลบ", "ลบเทมเพลต %s ?" % t["name"]) == QMessageBox.Yes:
            T.delete(t["name"]); self.reload()

    def do_apply(self):
        t = self.current()[0]; cs = [c for c in _sel_clips(self.app) if c.get("kind") == "text"]
        if not t or not cs: _toast("เลือกคลิปข้อความบนไทม์ไลน์ก่อน (เลือกได้หลายคลิป)"); return
        before = self.app.begin()
        for c in cs: T.apply(c, t, self.app.proj.w, self.app.proj.h)
        self.app.commit(before); self.app.on_changed(); self.accept()


class SubtitleDialog(QDialog):
    """exec(); when accepted: .rows() = [(start, end, text)] in the clip's own seconds, .template = the chosen template."""
    def __init__(self, app, clip):
        super().__init__(app); self.app = app; self.clip = clip; self.setStyleSheet(STYLE); self.template = None; self.setWindowTitle("ซับอัตโนมัติ – " + clip.get("name", ""))
        self.resize(820, 620); self._cancel = False; self._job = None; self._state = ("", 0.0); self._result = None; self._error = ""; self.sink = None
        v = QVBoxLayout(self)
        top = QHBoxLayout(); v.addLayout(top)
        self.model = QComboBox(); [self.model.addItem(t, k) for k, t in S.MODELS]
        self.lang = QComboBox(); [self.lang.addItem(t, k) for k, t in (("th", "ไทย"), ("en", "English"), ("auto", "ตรวจเอง"))]
        self.chars = QSpinBox(); self.chars.setRange(10, 80); self.chars.setValue(28)
        for text, w in (("โมเดล", self.model), ("ภาษา", self.lang), ("ตัวอักษรต่อบรรทัด", self.chars)): top.addWidget(label(text, False)); top.addWidget(w)
        top.addStretch(); self.run_btn = Btn("ถอดเสียง", "mic", "accent", "", self.start); top.addWidget(self.run_btn)
        v.addWidget(label("ประมวลผลบน CPU ของเครื่องนี้ · โมเดลจะดาวน์โหลดครั้งแรกที่เลือกใช้ · ตรวจคำในตารางก่อนใส่ลงไทม์ไลน์", True, 11))
        self.bar = QProgressBar(); self.bar.setRange(0, 100); v.addWidget(self.bar); self.info = label("", False); self.info.setWordWrap(True); self.info.setTextInteractionFlags(Qt.TextSelectableByMouse); v.addWidget(self.info)
        self.table = QTableWidget(0, 3); self.table.setHorizontalHeaderLabels(["เริ่ม (วิ)", "จบ (วิ)", "ข้อความ"])
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch); self.table.setSelectionBehavior(QAbstractItemView.SelectRows); v.addWidget(self.table, 1)
        r = QHBoxLayout(); v.addLayout(r)
        for text, fn in (("ฟังแถวนี้", self.play_row), ("เพิ่มแถว", self.add_row), ("ลบแถว", self.del_rows), ("รวมกับแถวถัดไป", self.merge_row), ("ส่งออก .srt", self.export_srt)):
            r.addWidget(Btn(text, None, "soft", "", fn))
        r.addStretch()
        b = QHBoxLayout(); v.addLayout(b); b.addWidget(label("เทมเพลต", False)); self.tpl = QComboBox(); self.tpl.setMinimumWidth(180); b.addWidget(self.tpl)
        b.addWidget(Btn("จัดการเทมเพลต…", None, "soft", "", self.manage)); b.addStretch()
        b.addWidget(Btn("ยกเลิก", None, "soft", "", self.reject)); b.addWidget(Btn("ใส่ลงไทม์ไลน์", None, "accent", "", self.insert))
        self._load_templates(); self.timer = QTimer(self); self.timer.timeout.connect(self._tick); self.timer.start(100)

    def _load_templates(self):
        keep = self.tpl.currentText(); self.items = [t for t, _ in T.all_templates()]
        self.tpl.clear(); self.tpl.addItems([t["name"] for t in self.items]); self.tpl.setCurrentIndex(max(0, self.tpl.findText(keep)))

    def manage(self):
        TemplateDialog(self.app, self).exec(); self._load_templates()

    # ---- transcription (worker thread: no widgets there) ----
    def start(self):
        if self._job and self._job.is_alive(): return
        if self.table.rowCount() and QMessageBox.question(self, "ถอดเสียงใหม่", "ข้อความในตารางจะถูกแทนที่ ทำต่อไหม") != QMessageBox.Yes: return
        self._error = ""; self._result = None; self._state = ("กำลังอ่านเสียง…", 0.0); self.run_btn.setEnabled(False)
        args = (self.model.currentData(), self.lang.currentData(), self.chars.value())
        self._job = threading.Thread(target=self._work, args=args, daemon=True); self._job.start()

    def _work(self, model, lang, chars):
        cancelled = lambda: self._cancel
        try:
            import pywhispercpp.model                        # fail early, before downloading hundreds of MB
            data = AUDIO.load(self.clip["path"])
            if data is None or not len(data): raise ValueError("คลิปนี้ไม่มีเสียง")
            raw = np.array(data[max(0, int(self.clip["inp"] * SR)):int(src_time(self.clip, self.clip["dur"]) * SR)], np.int16)
            if len(raw) < SR // 10: raise ValueError("คลิปสั้นเกินไป")
            self.raw = raw
            mono = raw.mean(axis=1, dtype=np.float32) / 32768.0 if raw.ndim == 2 else raw.astype(np.float32) / 32768.0
            path = S.download_model(model, lambda f: setattr(self, "_state", ("กำลังดาวน์โหลดโมเดล %s…" % model, f)), cancelled)
            if not path: return
            speech = None
            try:                                             # only the spoken parts go to the model: better times, less invented text
                self._state = ("กำลังหาช่วงที่มีคนพูด…", 0.0)
                probs = DA.speech_probs(mono, SR, cancelled=cancelled)
                if probs is None: return
                db = levels_db(mono); s = dict(DA.DEFAULTS, noise_db=DA.guess_noise(db))
                speech = [(a, b) for a, b, k in DA.find_segments(probs, DA.frame_levels(db, len(probs)), len(mono) / SR, s) if k]
            except ImportError: pass
            self._state = ("กำลังถอดเสียง…", 0.0)
            rows = S.transcribe(DA.resample_16k(mono, SR), path, lang, speech, chars,
                                progress=lambda f: setattr(self, "_state", ("กำลังถอดเสียง…", f)), cancelled=cancelled)
            if rows is not None: self._result = rows
        except ImportError as ex:
            self._error = "โหลดตัวถอดเสียงไม่ได้: %s\nติดตั้งด้วย:  \"%s\" -m pip install pywhispercpp pythainlp" % (ex, sys.executable)
        except Exception as ex:
            self._error = "ถอดเสียงไม่สำเร็จ: %s" % ex

    def _tick(self):
        if self.sink is not None and self.sink.state().name == "IdleState": self.stop()
        if self._job is None: return
        if self._job.is_alive():
            self.info.setText(self._state[0]); self.bar.setValue(int(self._state[1] * 100)); return
        self._job = None; self.run_btn.setEnabled(True)
        if self._error: self.info.setText(self._error); self.bar.setValue(0)
        elif self._result is not None:
            self.fill(self._local(self._result)); self.bar.setValue(100)
            self.info.setText("ได้ %d บรรทัด" % self.table.rowCount() if self._result else "ไม่พบคำพูดในคลิปนี้")

    def _local(self, rows):
        """Seconds of the sound file -> seconds of the clip (follows its speed)."""
        lts = np.linspace(0.0, self.clip["dur"], max(2, int(self.clip["dur"] * 100) + 1)); src = src_time_arr(self.clip, lts) - self.clip["inp"]
        return [(float(np.interp(a, src, lts)), float(np.interp(b, src, lts)), t) for a, b, t in rows]

    # ---- table ----
    def fill(self, rows):
        self.table.setRowCount(0)
        for r in rows: self._put(self.table.rowCount(), *r)

    def _put(self, i, a, b, text):
        self.table.insertRow(i)
        for col, val in enumerate(("%.2f" % a, "%.2f" % b, text)): self.table.setItem(i, col, QTableWidgetItem(val))

    def _row(self, i):
        a, b, text = (self.table.item(i, c).text().strip() for c in range(3))
        try: return float(a.replace(",", ".")), float(b.replace(",", ".")), text
        except ValueError: raise ValueError("แถว %d: เวลาต้องเป็นตัวเลข" % (i + 1))

    def rows(self):
        """Checked rows in time order; an overlap is trimmed to the next start."""
        out = sorted(self._row(i) for i in range(self.table.rowCount()))
        out = [(max(0.0, a), min(b, self.clip["dur"]), t) for a, b, t in out if t]
        out = [(a, min(b, out[i + 1][0]) if i + 1 < len(out) else b, t) for i, (a, b, t) in enumerate(out)]
        return [(a, b, t) for a, b, t in out if b - a > 0.02]

    def add_row(self):
        i = self.table.rowCount()
        try: a = self._row(i - 1)[1] if i else 0.0
        except ValueError: a = 0.0
        self._put(i, a, min(self.clip["dur"], a + 2.0), "")

    def del_rows(self):
        for i in sorted({x.row() for x in self.table.selectedIndexes()}, reverse=True): self.table.removeRow(i)

    def merge_row(self):
        i = self.table.currentRow()
        if not 0 <= i < self.table.rowCount() - 1: return
        self.table.item(i, 1).setText(self.table.item(i + 1, 1).text())
        self.table.item(i, 2).setText((self.table.item(i, 2).text() + " " + self.table.item(i + 1, 2).text()).strip()); self.table.removeRow(i + 1)

    def play_row(self):
        i = self.table.currentRow()
        if i < 0 or not HAS_AUDIO: return
        try: a, b, _ = self._row(i)
        except ValueError as ex: self.info.setText(str(ex)); return
        data = AUDIO.load(self.clip["path"])
        if data is None: return
        s0 = src_time(self.clip, a); s1 = src_time(self.clip, b); chunk = np.array(data[max(0, int(s0 * SR)):int(s1 * SR)], np.int16)
        self.stop(); fmt = QAudioFormat(); fmt.setSampleRate(SR); fmt.setChannelCount(2 if chunk.ndim == 2 else 1); fmt.setSampleFormat(QAudioFormat.SampleFormat.Int16)
        self.buf = QBuffer(self); self.buf.setData(QByteArray(chunk.tobytes())); self.buf.open(QIODevice.ReadOnly)
        self.sink = QAudioSink(QMediaDevices.defaultAudioOutput(), fmt, self); self.sink.start(self.buf)

    def stop(self):
        if self.sink is not None: self.sink.stop(); self.sink.deleteLater(); self.sink = None

    def export_srt(self):
        try: rows = self.rows()
        except ValueError as ex: self.info.setText(str(ex)); return
        path, _ = QFileDialog.getSaveFileName(self, "ส่งออกซับ", "subtitles.srt", "SubRip (*.srt)")
        if not path: return
        try:                                               # times as on the timeline
            with open(path, "w", encoding="utf-8-sig") as f: f.write(S.to_srt([(a + self.clip["start"], b + self.clip["start"], t) for a, b, t in rows]))
        except OSError as ex: self.info.setText("ส่งออกไม่สำเร็จ: %s" % ex)

    def insert(self):
        try: rows = self.rows()
        except ValueError as ex: self.info.setText(str(ex)); return
        if not rows: self.info.setText("ยังไม่มีข้อความในตาราง"); return
        self.template = self.items[self.tpl.currentIndex()]; self.accept()

    def done(self, r):
        self._cancel = True; self.timer.stop(); self.stop(); super().done(r)
