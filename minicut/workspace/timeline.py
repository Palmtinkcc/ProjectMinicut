"""Timeline: tracks, clips, keyframes, box selection, snapping, context menu."""
import time, math
from .toolwheel import open_wheel
from ..shared.deps import *
from .keytracks import time_layers, stack_offsets, layer_keys, tracks
from ..shared.icons import *
from ..shared.theme import *
from ..shared import marks as MK
from ..shared import marks_ui as MKU
from ..shared.core import *
from ..shared.core import _group_ids
from ..shared.compound import compound_wave, wave_signature, wave_at
from .timeline_ops import (trim_l_bounds, trim_r_bounds, neighbor_before, neighbor_after, touches,
                            propagate_group_delta, vol_to_y, y_to_vol)
from ..shared.widgets import *
from ..shared.ui import *
from ..render.media import proxy_pieces, proxy_sources, proxy_runs, PROXY_CHUNK


class Timeline(QWidget):
    @property
    def HEAD(self): return int(UI["tl_head_w"])
    @property
    def RULER(self): return int(UI["tl_ruler_h"])
    def __init__(self, app):
        super().__init__(); self.app = app; self.pps = 80.0; self.xoff = 0; self.yoff = 0
        self.hbar = QScrollBar(Qt.Horizontal); self.hbar.setObjectName("TimelineHBar"); self.vbar = QScrollBar(Qt.Vertical)
        self.hbar.valueChanged.connect(lambda v: (setattr(self, "xoff", v), self.update()))
        self.vbar.valueChanged.connect(lambda v: (setattr(self, "yoff", v), self.update()))
        self.hbar.sliderPressed.connect(self._mark_manual_scroll)
        self.hbar.sliderMoved.connect(self._mark_manual_scroll)
        self.vbar.sliderPressed.connect(self._mark_manual_scroll)
        self.vbar.sliderMoved.connect(self._mark_manual_scroll)
        self.drag = None; self.snap_line = None; self.drop_hint = None; self.track_line = None
        self.sel_marks = set(); self.marks_vis = None; self._manual_scroll_until = 0.0; self._cyc = None
        self._fx_ripples = []   # [{"cid": str, "origin_t": float, "t0": float, "dur": float}]
        self._fx_del = []       # [{"track": str, "start": float, "dur": float, "col": str, "name": str, "t0": float, "dur_anim": float}]
        self._fx_timer = QTimer(self); self._fx_timer.setInterval(16); self._fx_timer.timeout.connect(self._fx_tick)
        self._bake_sig = None; self._bk = QTimer(self); self._bk.timeout.connect(self._bake_tick); self._bk.start(1000)      # Patch 43: proxy strip
        # Thumbnail workers complete asynchronously. Coalesce bursts of completion signals so
        # scrolling does not trigger one full timeline repaint per decoded thumbnail.
        self._thumb_repaint_timer = QTimer(self); self._thumb_repaint_timer.setSingleShot(True)
        self._thumb_repaint_timer.setInterval(40); self._thumb_repaint_timer.timeout.connect(self.update)
        try: self.app.thumbs.updated.connect(self._schedule_thumb_repaint)
        except Exception: pass
        self.setMouseTracking(True); self.setAcceptDrops(True); self.setMinimumHeight(1); self.setFocusPolicy(Qt.ClickFocus)
    def _mark_manual_scroll(self, *_):
        self._manual_scroll_until = time.monotonic() + 2.0
    def mark_bar_visible(self):
        if self.marks_vis is not None: return bool(self.marks_vis)
        P = self.app.proj
        return bool(P and getattr(P, "markers", ()))
    def toggle_mark_bar(self):
        self.marks_vis = not self.mark_bar_visible()
        self.update_scroll(); self.update()
    @property
    def MARK_H(self): return 18 if self.mark_bar_visible() else 0
    def _schedule_thumb_repaint(self):
        """Batch thumbnail completion notifications into at most one repaint per short interval."""
        if not self._thumb_repaint_timer.isActive(): self._thumb_repaint_timer.start()
    def track_h(self, tr): return int(UI["tl_video_h"]) if tr["kind"] == "video" else int(UI["tl_audio_h"])
    def lanes(self):
        y = self.RULER + 8 - self.yoff; out = []
        for tr in self.app.proj.tracks: h = self.track_h(tr); out.append((tr, y, h)); y += h + int(UI["tl_gap"])
        return out
    def content_h(self): return self.RULER + 8 + sum(self.track_h(t) + int(UI["tl_gap"]) for t in self.app.proj.tracks) + 50 + self.MARK_H
    def t2x(self, t): return self.HEAD + t * self.pps - self.xoff
    def x2t(self, x): return (x - self.HEAD + self.xoff) / self.pps
    def rec_end(self):
        """Where the take that is being recorded ends (0 when nothing is recorded)."""
        r = getattr(self.app, "_rec", None); rec = getattr(self.app, "recorder", None)
        return (r["start"] + rec.seconds()) if (r and rec is not None) else 0.0
    def update_scroll(self):
        if not self.app.proj: return
        vis = max(1, self.width() - self.HEAD); total = int((max(self.app.proj.duration(), 10, self.rec_end()) + 30) * self.pps)
        self.hbar.setRange(0, max(0, total - vis)); self.hbar.setPageStep(vis)
        vis_h = max(1, self.height() - self.MARK_H)
        ch = self.content_h(); self.vbar.setRange(0, max(0, ch - vis_h)); self.vbar.setPageStep(vis_h)
        self.vbar.setVisible(ch > vis_h)
    def resizeEvent(self, e): self.update_scroll()
    def set_zoom(self, pps, anchor=None):
        if anchor is None: anchor = (self.app.t, self.t2x(self.app.t))
        t, mx = anchor; self.pps = max(2.0, min(2000.0, pps)); self.update_scroll()
        self.hbar.setValue(int(t * self.pps - (mx - self.HEAD))); self.update()
        self.app.sync_zoom_slider()
    def zoom_fit(self):
        self.pps = max(2.0, (self.width() - self.HEAD - 60) / max(5.0, self.app.proj.duration()))
        self.update_scroll(); self.hbar.setValue(0); self.update(); self.app.sync_zoom_slider()
    def follow(self):
        x = self.t2x(self.app.t)
        if x > self.width() - 60 or x < self.HEAD: self.hbar.setValue(int(self.app.t * self.pps - (self.width() - self.HEAD) * 0.15))
    def chips(self, tr, y, h):
        keys = [("hidden", "H", "Hide"), ("muted", "M", "Mute"), ("locked", "L", "Lock")] if tr["kind"] == "video" else [("muted", "M", "Mute"), ("locked", "L", "Lock")]
        out = []; x = self.HEAD - 12 - 24 * len(keys)
        for k, lab, tip in keys: out.append((k, QRectF(x, y + h / 2 - 10, 20, 20), lab, tr[k])); x += 24
        return out
    # ---- painting ----
    def clip_global_center(self, c):
        if not c or not self.app.proj: return self.mapToGlobal(QPoint(self.width() // 2, self.height() // 2))
        lane = next(((y, h) for tr, y, h in self.lanes() if tr["id"] == c["track"]), None)
        x = max(self.HEAD, min(self.width(), self.t2x(c["start"] + c["dur"] * 0.5)))
        y = (lane[0] + lane[1] * 0.5) if lane else self.height() * 0.5
        return self.mapToGlobal(QPoint(int(x), int(y)))
    def clip_global_rect(self, c):
        """The visible part of a clip in screen coordinates, or None when it is scrolled out of view."""
        if not c or not self.app.proj: return None
        lane = next(((y, h) for tr, y, h in self.lanes() if tr["id"] == c["track"]), None)
        if lane is None: return None
        x = self.t2x(c["start"]); r = QRectF(x, lane[0] + 2, max(3.0, c["dur"] * self.pps), lane[1] - 4)
        r = r.intersected(QRectF(self.HEAD, 0, self.width() - self.HEAD, self.height()))
        if r.isEmpty(): return None
        return QRectF(QPointF(self.mapToGlobal(r.topLeft().toPoint())), r.size())
    def fx_group_ripple(self, clip_ids, origin_t):
        """Queue the Group Edit wave: it plays once, after the values and the mouse have come to rest."""
        if not UI.get("tl_fx_on", True) or not clip_ids: return
        if not hasattr(self, "_gw_timer"):
            self._gw_ids = {}; self._gw_timer = QTimer(self); self._gw_timer.setSingleShot(True)
            self._gw_timer.setInterval(180); self._gw_timer.timeout.connect(self._group_wave_due)
        self._gw_ids.update(dict.fromkeys(clip_ids)); self._gw_origin = origin_t
        self._gw_pos = QCursor.pos(); self._gw_timer.start()
    def _group_wave_due(self):
        if QCursor.pos() != self._gw_pos:          # still moving: wait some more
            self._gw_pos = QCursor.pos(); self._gw_timer.start(); return
        ids = list(self._gw_ids); self._gw_ids = {}
        self._play_group_wave(ids, self._gw_origin)
    def _play_group_wave(self, clip_ids, origin_t):
        if not UI.get("tl_fx_on", True) or not clip_ids: return
        now = time.monotonic(); dur = max(0.9, float(UI.get("tl_fx_dur", 0.35)) * 3.0)      # long enough to see the light go round
        seen = {r["cid"]: r for r in self._fx_ripples}
        for cid in clip_ids:
            if cid in seen:
                seen[cid]["t0"] = now; seen[cid]["origin_t"] = origin_t; seen[cid]["dur"] = dur
            else:
                self._fx_ripples.append({"cid": cid, "origin_t": origin_t, "t0": now, "dur": dur})
        if not self._fx_timer.isActive(): self._fx_timer.start()
        self.update()
    def fx_delete_split(self, clips):
        if not UI.get("tl_fx_on", True) or not clips: return
        now = time.monotonic(); dur = max(0.12, float(UI.get("tl_fx_dur", 0.35)))
        for c in clips:
            self._fx_del.append({
                "cid": c["id"], "track": c["track"], "start": float(c["start"]), "dur": float(c["dur"]),
                "col": CLIP_COLORS.get(c["kind"], "#1f4fbf"), "name": c.get("name", ""),
                "t0": now, "dur_anim": dur, "reverse": False,
            })
        if not self._fx_timer.isActive(): self._fx_timer.start()
        self.update()
    def fx_undo_rise(self, clips):
        if not UI.get("tl_fx_on", True) or not clips: return
        now = time.monotonic(); dur = max(0.12, float(UI.get("tl_fx_dur", 0.35)))
        for c in clips:
            self._fx_del.append({
                "cid": c["id"], "track": c["track"], "start": float(c["start"]), "dur": float(c["dur"]),
                "col": CLIP_COLORS.get(c["kind"], "#1f4fbf"), "name": c.get("name", ""),
                "t0": now, "dur_anim": dur, "reverse": True,
            })
        if not self._fx_timer.isActive(): self._fx_timer.start()
        self.update()
    def _fx_tick(self):
        now = time.monotonic()
        self._fx_ripples = [r for r in self._fx_ripples if (now - r["t0"]) < r["dur"]]
        self._fx_del = [d for d in self._fx_del if (now - d["t0"]) < d["dur_anim"]]
        if not self._fx_ripples and not self._fx_del:
            self._fx_timer.stop()
        self.update()
    def _draw_fx_ripples(self, p, lane_of, W):
        if not self._fx_ripples or not self.app.proj: return
        now = time.monotonic(); col = QColor(UI.get("tl_fx_group_color", "#22d3ee")); style = UI.get("tl_fx_style", "glow")
        by_id = {c["id"]: c for c in self.app.proj.clips}
        rad_r = float(UI["tl_radius"])
        for rp in self._fx_ripples:
            c = by_id.get(rp["cid"])
            if not c or c["track"] not in lane_of: continue
            u = min(1.0, max(0.0, (now - rp["t0"]) / rp["dur"]))
            y, h = lane_of[c["track"]]; x = self.t2x(c["start"]); w = max(3.0, c["dur"] * self.pps)
            if x > W or x + w < self.HEAD: continue
            r = QRectF(x, y + 2, w, h - 4)
            path = QPainterPath(); path.addRoundedRect(r, rad_r, rad_r)
            fade = min(1.0, (1.0 - u) * 3.0)
            head = 1.0 - (1.0 - u) ** 2 * (1.0 - u * 0.2)       # fast start, soft landing
            run = head * 1.35
            p.save(); p.setBrush(Qt.NoBrush)
            for width, a in ((8.0, 40), (3.0, 110)):               # the whole outline stays softly lit
                cc = QColor(col); cc.setAlpha(int(a * fade)); p.setPen(QPen(cc, width)); p.drawPath(path)
            for k in range(22):                                     # comet: bright head, fading tail
                p0 = (run - k * 0.016) % 1.0; p1 = (p0 + 0.018) % 1.0
                if run - k * 0.016 < 0: break
                q0, q1 = path.pointAtPercent(p0), path.pointAtPercent(min(1.0, p0 + 0.018))
                seg = QPainterPath(q0)
                for j in range(1, 4): seg.lineTo(path.pointAtPercent(min(1.0, p0 + 0.006 * j)))
                k_a = 1.0 - k / 22.0
                cc = QColor(col); cc.setAlpha(int(110 * k_a * fade)); p.setPen(QPen(cc, 9.0, Qt.SolidLine, Qt.RoundCap)); p.drawPath(seg)
                cc = QColor("#fffbe6" if k < 4 else col); cc.setAlpha(int(255 * k_a * fade)); p.setPen(QPen(cc, 3.0, Qt.SolidLine, Qt.RoundCap)); p.drawPath(seg)
            p.restore()

    def _draw_fx_deletes(self, p, lane_of, W):
        if not self._fx_del: return
        now = time.monotonic(); dcol = QColor(UI.get("tl_fx_del_color", "#ef4444"))
        rad_r = float(UI["tl_radius"])
        for d in self._fx_del:
            if d["track"] not in lane_of: continue
            raw_u = min(1.0, max(0.0, (now - d["t0"]) / d["dur_anim"]))
            rev = bool(d.get("reverse"))
            u = (1.0 - raw_u) if rev else raw_u
            y, h = lane_of[d["track"]]; x = self.t2x(d["start"]); w = max(6.0, d["dur"] * self.pps)
            if x > W or x + w < self.HEAD: continue
            r = QRectF(x, y + 2, w, h - 4)
            hw = r.width() * 0.5
            drop = (u * u) * 34.0
            fade = (0.35 + 0.65 * raw_u) if rev else max(0.0, 1.0 - u)
            red_mix = min(1.0, u * 2.2)
            base_c = QColor(d["col"]).darker(130)
            fill_c = QColor(
                int(base_c.red() + (dcol.red() - base_c.red()) * red_mix),
                int(base_c.green() + (dcol.green() - base_c.green()) * red_mix),
                int(base_c.blue() + (dcol.blue() - base_c.blue()) * red_mix),
                int(220 * fade),
            )
            edge_c = QColor(dcol); edge_c.setAlpha(int(240 * fade))
            for side in (-1, 1):
                p.save()
                rx = r.left() if side == -1 else r.left() + hw
                half = QRectF(rx, r.top(), hw, r.height())
                cx = half.center().x() + side * u * 8.0
                cy = half.center().y() + drop
                p.translate(cx, cy); p.rotate(side * u * 12.0)
                loc = QRectF(-hw * 0.5, -r.height() * 0.5, hw, r.height())
                p.setPen(QPen(edge_c, 1.5)); p.setBrush(fill_c); p.drawRoundedRect(loc, rad_r, rad_r)
                p.restore()
    def _draw_rec_clip(self, p, lane_of, W):
        """The take that is being recorded: an audio clip that grows with its waveform drawn live."""
        r = getattr(self.app, "_rec", None); rec = getattr(self.app, "recorder", None)
        if not r or rec is None or r["track"] not in lane_of: return
        y, h = lane_of[r["track"]]; dur = max(rec.seconds(), 0.02); x = self.t2x(r["start"]); w = dur * self.pps
        if x > W or x + w < self.HEAD: return
        rc = QRectF(x, y + 2, max(w, 3), h - 4); path = QPainterPath(); path.addRoundedRect(rc, UI["tl_radius"], UI["tl_radius"])
        p.save(); p.setClipPath(path, Qt.IntersectClip); p.fillRect(rc, QColor(CLIP_COLORS.get("audio", "#0f7c8c")).darker(140))
        band = QRectF(rc.left(), rc.top() + 16, rc.width(), rc.height() - 16); p.fillRect(band, QColor(0, 0, 0, 90))
        peaks = rec.peaks_view(); gain = float(self.app.settings["waveform_gain"])
        if len(peaks):
            mid, amp = band.center().y(), band.height() / 2 - 1; lines = []
            for xi in range(int(max(band.left(), self.HEAD)), int(min(band.right(), W)), 2):
                idx = int((xi - rc.left()) / self.pps * 100)
                if 0 <= idx < len(peaks): a = min(1.0, float(peaks[idx]) * gain) * amp; lines.append(QLineF(xi, mid - a, xi, mid + a))
            p.setPen(QPen(QColor(UI["tl_wave"]), 1)); p.drawLines(lines)
        p.fillRect(QRectF(rc.left(), rc.top(), rc.width(), 15), QColor(0, 0, 0, 120))
        p.setPen(Qt.NoPen); p.setBrush(QColor("#ff3b4f")); p.drawEllipse(QPointF(rc.left() + 10, rc.top() + 7.5), 3.5, 3.5)
        p.setPen(QColor("#ffd5da")); p.drawText(QRectF(rc.left() + 18, rc.top(), max(0, rc.width() - 22), 15), Qt.AlignVCenter | Qt.AlignLeft, "REC  \u00b7  %.1fs" % dur)
        p.restore(); p.setBrush(Qt.NoBrush); p.setPen(QPen(QColor("#ff3b4f"), 2)); p.drawRoundedRect(rc, UI["tl_radius"], UI["tl_radius"])
    def _paint_core(self, ev):
        if not self.app.proj: return
        p = QPainter(self._dev or self); p.setRenderHint(QPainter.Antialiasing); W, H = self.width(), self.height()
        p.fillRect(self.rect(), QColor(UI["tl_bg"])); lanes = self.lanes(); lane_of = {tr["id"]: (y, h) for tr, y, h in lanes}
        p.setClipRect(QRect(self.HEAD, self.RULER, W - self.HEAD, H - self.RULER))
        for tr, y, h in lanes: p.fillRect(QRectF(self.HEAD, y, W, h), QColor(UI["tl_lane_video"] if tr["kind"] == "video" else UI["tl_lane_audio"]))
        for c in self.app.proj.clips:
            if c["track"] in lane_of: self.draw_clip(p, c, *lane_of[c["track"]], W)
        self._draw_fx_ripples(p, lane_of, W)
        self._draw_fx_deletes(p, lane_of, W)
        self._draw_rec_clip(p, lane_of, W)
        if self.drop_hint and lanes:
            y = lanes[0][1] - 4 if self.drop_hint == "top" else lanes[-1][1] + lanes[-1][2] + 2
            p.setPen(QPen(QColor(UI["tl_snap"]), 2)); p.drawLine(QPointF(self.HEAD, y), QPointF(W, y))
        if self.track_line is not None:
            p.setPen(QPen(QColor("#22d3ee"), 2)); p.drawLine(QPointF(self.HEAD, self.track_line), QPointF(W, self.track_line))
        if self.snap_line is not None:
            x = self.t2x(self.snap_line); p.setPen(QPen(QColor(UI["tl_snap"]), 1, Qt.DashLine)); p.drawLine(QPointF(x, self.RULER), QPointF(x, H))
        p.setClipping(False); p.setClipRect(QRect(0, self.RULER, self.HEAD, H))
        p.fillRect(QRect(0, self.RULER, self.HEAD, H), QColor(UI["tl_bg"]))
        for tr, y, h in lanes: self.draw_header(p, tr, y, h)
        p.setClipping(False); self.draw_ruler(p, W); self.draw_proxy_strip(p, W)
        if not getattr(self, "_hide_ph", False): self._draw_playhead(p, H)
        d = self.drag
        if d and d.get("mode") == "marquee" and d.get("moved"):
            rr = QRectF(QPointF(d["x0"], d["y0"]), QPointF(d["x"], d["y"])).normalized()
            p.setClipRect(QRectF(self.HEAD, self.RULER, W - self.HEAD, H - self.RULER - self.MARK_H))
            mc = QColor(UI["key_marquee"] if d.get("keys") else UI["marquee"]); fc = QColor(mc); fc.setAlpha(50)
            p.setPen(QPen(mc, 1)); p.setBrush(fc); p.drawRect(rr)
        elif d and d.get("mode") == "mark_marquee" and d.get("moved") and self.mark_bar_visible():
            rr = QRectF(QPointF(d["x0"], d["y0"]), QPointF(d["x"], d["y"])).normalized()
            p.setClipRect(QRectF(self.HEAD, H - self.MARK_H, W - self.HEAD, self.MARK_H))
            mc = QColor(UI["tl_mark_marquee"]); fc = QColor(mc); fc.setAlpha(60)
            p.setPen(QPen(mc, 1)); p.setBrush(fc); p.drawRect(rr)
    def draw_header(self, p, tr, y, h):
        r = QRectF(6, y + 2, self.HEAD - 12, h - 4); p.setPen(Qt.NoPen); p.setBrush(QColor(UI["tl_header_bg"])); p.drawRoundedRect(r, 6, 6)
        p.setPen(QColor("#9fb3d9")); fm = p.fontMetrics()
        p.drawText(r.adjusted(10, 0, -78, 0), Qt.AlignVCenter | Qt.AlignLeft, fm.elidedText(tr["name"], Qt.ElideRight, int(r.width() - 88)))
        for k, rc, lab, act in self.chips(tr, y, h):
            p.setPen(Qt.NoPen); p.setBrush(QColor("#0f6b78" if act else "#222226")); p.drawRoundedRect(rc, 5, 5)
            ic = {"hidden": ("hide", "show"), "muted": ("mute", "sound"), "locked": ("lock", "unlock")}[k][0 if act else 1]
            pm = svg_pixmap(ic, "#ffffff" if act else "#8a8a94", 14); p.drawPixmap(int(rc.center().x() - 7), int(rc.center().y() - 7), pm)
    def _bake_tick(self):
        bm = getattr(getattr(self.app, "renderer", None), "bake", None)
        if bm is None or not self.isVisible(): return
        sig = tuple(sorted(bm.status().items()))
        if sig != self._bake_sig: self._bake_sig = sig; self.update(QRect(0, 0, self.width(), self.RULER + 2))
    def draw_proxy_strip(self, p, W):
        """Patch 43: a thin strip under the ruler: green = baked (plays from a proxy), cyan = baking now, amber = heavy, waiting for a bake."""
        from ..shared.core import CFG
        bm = getattr(getattr(self.app, "renderer", None), "bake", None)
        if bm is None or not CFG.get("bake") or not self.app.proj: return
        col = {"BAKED": "#22c55e", "BAKING": "#22d3ee", "DIRTY": "#f59e0b"}
        for a, b, st in bm.segments(max(1, self.app.proj.fps)):
            x0, x1 = max(self.t2x(a), self.HEAD), self.t2x(b)
            if x1 > x0 and x0 < W and st in col: p.fillRect(QRectF(x0, self.RULER - 3, max(1.0, x1 - x0), 3), QColor(col[st]))
    def draw_ruler(self, p, W):
        p.fillRect(QRect(0, 0, W, self.RULER), QColor(UI["tl_ruler_bg"]))
        steps = [1 / 30, .1, .25, .5, 1, 2, 5, 10, 15, 30, 60, 120, 300, 600]
        major = next((s for s in steps if s * self.pps >= 90), 600); minor = major / 5
        t1 = self.x2t(W); i = int(math.floor(max(0, self.x2t(self.HEAD)) / minor))
        while i * minor <= t1:
            t = i * minor; x = self.t2x(t)
            if x >= self.HEAD:
                mj = abs(t / major - round(t / major)) < 1e-6
                p.setPen(QColor("#4a5f8a" if mj else "#26324d")); p.drawLine(QPointF(x, self.RULER - (10 if mj else 5)), QPointF(x, self.RULER))
                if mj:
                    p.setPen(QColor("#7d8fb3"))
                    lab = f"{int(t // 60):02d}:{int(t % 60):02d}" + (f".{int(round((t % 1) * self.app.proj.fps)):02d}f" if major < 1 else "")
                    p.drawText(QPointF(x + 4, 13), lab)
            i += 1
        P = self.app.proj
        if P.beat_grid.get("show"): MKU.draw_beat_ticks(p, P.beat_grid, max(0.0, self.x2t(self.HEAD)), self.x2t(W), self.t2x, self.RULER, self.HEAD, W)      # Patch 44: beat lines
        if self.mark_bar_visible():
            H = self.height(); mh = self.MARK_H; my = H - mh
            p.fillRect(QRectF(self.HEAD, my, W - self.HEAD, mh), QColor(UI["tl_mark_bg"]))
            p.fillRect(QRectF(0, my, self.HEAD, mh), QColor(UI["tl_header_bg"]))
            p.setPen(QPen(QColor(UI["tl_mark"]), 1)); p.drawLine(QPointF(self.HEAD, my), QPointF(W, my))
            p.setPen(QColor(UI["tl_mark"])); p.drawText(QRect(10, my, self.HEAD - 16, mh), Qt.AlignVCenter, "Marks")
            for mk in getattr(P, "markers", ()):          # Patch 42/44: marks (own colour, line down through the tracks)
                mx = self.t2x(mk)
                if mx >= self.HEAD - 6:
                    if mx >= self.HEAD: lc = QColor(MK.color_of(P, mk)); lc.setAlpha(110); p.setPen(QPen(lc, 1, Qt.DashLine)); p.drawLine(QPointF(mx, self.RULER), QPointF(mx, my))
                    is_sel = (MK.key(mk) in self.sel_marks) or bool(self.drag and self.drag.get("mode") == "markdrag" and abs(self.drag.get("cur", -9) - mk) < 1e-3)
                    MKU.draw_mark_flag(p, mx, my, H - 1, MK.color_of(P, mk), P.marker_names.get("%.3f" % mk, ""), line_to=None, selected=is_sel)
        p.fillRect(QRect(0, 0, self.HEAD, self.RULER), QColor(UI["tl_ruler_bg"]))
    def _draw_clip_core(self, p, c, y, h, W):
        if any(d.get("reverse") and d.get("cid") == c["id"] for d in self._fx_del): return
        x = self.t2x(c["start"]); w = c["dur"] * self.pps
        if x > W or x + w < self.HEAD: return
        r = QRectF(x, y + 2, max(w, 3), h - 4); col = QColor(CLIP_COLORS.get(c["kind"], "#1f4fbf"))
        sel = c["id"] == self.app.sel; path = QPainterPath(); path.addRoundedRect(r, UI["tl_radius"], UI["tl_radius"])
        p.save(); p.setClipPath(path, Qt.IntersectClip); p.fillRect(r, col.darker(140)); k = c["kind"]
        if k in ("video", "image", "gif", "bone2d"):
            th = int(r.height() - (16 if k == "video" else 0))
            if th > 8:
                first = self.app.thumbs.thumb(c["path"], k, c["inp"] if k == "video" else 0, th)
                tw = max(8.0, float(first.width()) if first else th * 16 / 9)
                x0 = max(r.left(), self.HEAD); i = int((x0 - r.left()) // tw); xx = r.left() + i * tw
                while xx < min(r.right(), W):
                    tt = 0.0
                    if k == "video": tt = min(src_time(c, i * tw / self.pps), max(0, c["src_dur"] - 0.05))
                    img = self.app.thumbs.thumb(c["path"], k, tt, th)
                    if img: p.drawImage(QPointF(xx, r.top()), img)
                    xx += tw; i += 1
        if k in ("video", "audio", "compound"):
            band = QRectF(r.left(), r.bottom() - 16, r.width(), 16) if k in ("video", "compound") else QRectF(r.left(), r.top() + 16, r.width(), r.height() - 16)
            p.fillRect(band, QColor(0, 0, 0, 90))
            self.draw_compound_wave(p, c, band, W) if k == "compound" else self.draw_wave(p, c, band, W)
        if k == "fxbox":
            from ..render.effects import FX
            p.setPen(QColor("#ffe3f0")); p.drawText(r.adjusted(8, 14, -4, 0), Qt.AlignVCenter | Qt.AlignLeft, "FX  " + ", ".join(str((FX.get(e.get("type")) or {}).get("title", e.get("type"))) for e in (c.get("effects") or ())))
        if k == "text":
            p.setPen(QColor("#e9ddff")); p.drawText(r.adjusted(8, 14, -4, 0), Qt.AlignVCenter | Qt.AlignLeft, "T  " + c["text"].replace("\n", " "))
        p.fillRect(QRectF(r.left(), r.top(), r.width(), 15), QColor(0, 0, 0, 120))
        p.setPen(QColor("#e6eeff")); fm = p.fontMetrics()
        p.drawText(r.adjusted(6, 0, -4, 0).toRect().adjusted(0, 0, 0, -int(r.height() - 15)), Qt.AlignVCenter,
                   fm.elidedText(f"{c['name']}  ·  {c['dur']:.2f}s", Qt.ElideRight, max(0, int(r.width() - 10))))
        p.restore()
        p.setBrush(Qt.NoBrush); p.setPen(QPen(QColor(UI["tl_select"]) if sel else col.lighter(130), 2 if sel else 1)); p.drawRoundedRect(r, UI["tl_radius"], UI["tl_radius"])
        ca = getattr(self.app, "cursor_aura", None)
        copied_lit = (c["id"] in getattr(self.app, "_copied_ids", ())) and bool(ca and ca.is_aura_active())
        multi = getattr(self.app, "multi", ())
        if not sel and len(multi) > 1 and c["id"] in multi:      # plain multi selection: a selection border, no glow
            p.setBrush(Qt.NoBrush); p.setPen(QPen(QColor(UI["tl_select"]), 2)); p.drawRoundedRect(r, UI["tl_radius"], UI["tl_radius"])
        if copied_lit:
            yc = QColor(UI.get("tl_fx_copy_color", "#facc15"))
            p.save(); p.setBrush(Qt.NoBrush)
            for gw, ga in ((7.0, 50), (4.0, 110), (2.0, 235)):
                yc.setAlpha(ga); p.setPen(QPen(yc, gw)); p.drawRoundedRect(r, UI["tl_radius"], UI["tl_radius"])
            p.restore()
        if sel:
            hw = float(UI["tl_handle_w"]); p.setPen(Qt.NoPen); p.setBrush(QColor(UI["tl_select"]))
            p.drawRoundedRect(QRectF(r.left() + 1, r.center().y() - 9, hw, 18), 2, 2); p.drawRoundedRect(QRectF(r.right() - hw - 1, r.center().y() - 9, hw, 18), 2, 2)
        self.draw_keys(p, c, r, sel, W)
    @staticmethod
    def key_times(c):
        """Timeline markers include native clip-property keys and effect-parameter keys."""
        times = {round(float(kf.get("t", 0)), 3)
                 for pr in c.get("props", {}).values() for kf in pr.get("k", [])}
        for fx in c.get("effects", []):
            for track in (fx.get("keys") or {}).values():
                times.update(round(float(kf.get("t", 0)), 3) for kf in track)
        return sorted(times)
    def draw_keys(self, p, c, r, sel, W):
        times = self.key_times(c)
        if not times: return
        ks = float(UI["key_size"]); cy = r.center().y()
        picked = self.app.sel_keys if (sel and getattr(self.app, "sel_keys_clip", None) == c["id"]) else ()
        layers = time_layers(c); pk = QColor(UI["key_picked"]); only = getattr(self.app, "sel_layer", None)
        p.save()
        if picked: self.draw_key_links(p, c, r, picked, only, layers, ks)          # under the diamonds
        for t in times:
            kx = r.left() + t * self.pps
            if kx < self.HEAD - ks or kx > W + ks: continue
            ls = layers.get(t, []); off = stack_offsets(len(ls), r.height(), ks)
            for i in range(len(ls) - 1, -1, -1):          # back to front
                tid, col = ls[i]; on = t in picked and (only is None or only == tid); y = cy + off[i]; sz = ks * (1.2 if on else 1.0)
                p.setPen(QPen(pk if on else QColor(0, 0, 0, 215), 2.4 if on else 1.4)); p.setBrush(QColor(col))
                p.drawPolygon(QPolygonF([QPointF(kx, y - sz), QPointF(kx + sz, y), QPointF(kx, y + sz), QPointF(kx - sz, y)]))
        p.restore()
    def draw_key_links(self, p, c, r, picked, only, layers, ks):
        """Dashed lines from a picked keyframe to its neighbours on the same track. The line bends like the segment's curve."""
        def pos(t, tid):          # centre of this track's diamond at time t (same stacking as draw_keys)
            ls = layers.get(t, []); off = stack_offsets(len(ls), r.height(), ks)
            i = next((i for i, (x, _) in enumerate(ls) if x == tid), 0)
            return QPointF(r.left() + t * self.pps, r.center().y() + (off[i] if off else 0.0))
        amp = r.height() * 0.6
        p.setBrush(Qt.NoBrush)
        for tid, _lab, keys, col in tracks(c):
            if only is not None and tid != only: continue
            keys = sorted(keys, key=lambda k: k["t"])
            for a, b in zip(keys, keys[1:]):
                ta, tb = round(float(a["t"]), 3), round(float(b["t"]), 3)
                if ta not in picked and tb not in picked: continue
                A, B = pos(ta, tid), pos(tb, tid); e = a.get("e", [0, 0, 1, 1]); path = QPainterPath(A)
                for i in range(1, 33):
                    u = i / 32; y = A.y() + (B.y() - A.y()) * u - (bezier_ease(e, u) - u) * amp
                    path.lineTo(A.x() + (B.x() - A.x()) * u, max(r.top() + 1, min(r.bottom() - 1, y)))
                p.setPen(QPen(QColor(0, 0, 0, 200), 3.6)); p.drawPath(path)          # dark edge: readable on thumbnails
                p.setPen(QPen(QColor(col), 1.8, Qt.DashLine)); p.drawPath(path)
    def layer_at(self, c, t, x, y):
        """(track id, how many keys are stacked) for the diamond under the mouse."""
        L = self.sel_lane(); ls = time_layers(c).get(t, [])
        if not L or not ls: return None, 0
        _c, ty, h = L; ks = float(UI["key_size"]); dx = abs(x - self.t2x(c["start"] + t))
        ys = [ty + h / 2 + o for o in stack_offsets(len(ls), h - 4, ks)]
        i = next((i for i, ky in enumerate(ys) if dx + abs(y - ky) <= ks + 1), None)          # front first
        if i is None: i = min(range(len(ys)), key=lambda i: abs(y - ys[i]))
        return ls[i][0], len(ls)
    # ---- keyframe / box selection helpers ----
    def sel_lane(self):
        c = self.app.sel_clip()
        if not c: return None
        has_effect_keys = any(
            any(track for track in (fx.get("keys") or {}).values())
            for fx in c.get("effects", [])
        )
        if not c.get("props") and not has_effect_keys: return None
        for tr, y, h in self.lanes():
            if tr["id"] == c["track"]: return c, y, h
        return None
    def overlap_candidates(self, x, y):
        """Ordered list of overlapping targets at (x, y): keyframes first, then clip trim handles."""
        cands = []
        L = self.sel_lane()
        if L:
            c, ty, h = L; ks = float(UI["key_size"]) + 2; cy = ty + h / 2
            if abs(y - cy) <= h / 2:
                cx0 = self.t2x(c["start"])
                hits = []
                for t in self.key_times(c):
                    kx = cx0 + t * self.pps
                    dd = abs(x - kx)
                    if dd <= ks: hits.append((dd, -t, t))
                hits.sort()
                for _, _, t in hits: cands.append(("key", c, t))
        hit = self.hit_clip(x, y)
        if hit and hit[1] in ("trim_l", "trim_r"):
            cands.append(("trim", hit[0], hit[1]))
        return cands
    def key_hit(self, x, y):
        cands = self.overlap_candidates(x, y)
        if not cands: return None
        chosen = cands[0]
        if self._cyc and math.hypot(x - self._cyc["x"], y - self._cyc["y"]) <= 6 and self._cyc["sig"] == [(k[0], k[1]["id"], k[2]) for k in cands]:
            chosen = cands[self._cyc["idx"] % len(cands)]
        return (chosen[1], chosen[2]) if chosen[0] == "key" else None
    def start_marquee(self, x, y, keys, add):
        self.app.sel_layer = None
        app = self.app; base = set(); kbase = set()
        if add and not keys: base = set(getattr(app, "multi", set()) or ()) | ({app.sel} if app.sel else set())
        if add and keys: kbase = set(getattr(app, "sel_keys", set()))
        self.drag = {"mode": "marquee", "x0": x, "y0": y, "x": x, "y": y, "keys": keys, "base": base, "kbase": kbase, "moved": False}
    def start_keymove(self, kh, x, mods, y):
        app = self.app; c, t = kh; tr = app.proj.track(c["track"])
        cur = set(getattr(app, "sel_keys", set())) if getattr(app, "sel_keys_clip", None) == c["id"] else set()
        tid, n = self.layer_at(c, t, x, y)
        app.sel_layer = tid if n > 1 and not mods & Qt.ShiftModifier else None          # a stack: only the clicked key
        if mods & Qt.ShiftModifier:
            cur.discard(t) if t in cur else cur.add(t)
        elif t not in cur or app.sel_layer: cur = {t}
        app.sel_keys = cur; app.sel_keys_clip = c["id"]; app.multi = set(); app.refresh_ui(); self.update()
        if (tr and tr["locked"]) or not cur: return
        # Moving a visible timeline key moves all property/effect keys at that time,
        # matching the existing clip-keyframe behavior.
        orig = [(kf, kf["t"]) for pr in c.get("props", {}).values()
                for kf in pr.get("k", []) if round(float(kf.get("t", 0)), 3) in cur]
        for fx in c.get("effects", []):
            for track in (fx.get("keys") or {}).values():
                orig.extend((kf, kf["t"]) for kf in track
                            if round(float(kf.get("t", 0)), 3) in cur)
        self.drag = {"mode": "keymove", "clip": c, "t0": self.x2t(x), "orig": [o for o in orig if app.sel_layer is None or any(o[0] is k for k in layer_keys(c, app.sel_layer))], "before": app.begin(), "moved": False}
    def marquee_move(self, x, y):
        d = self.drag; app = self.app; d["x"], d["y"] = x, y
        if not d["moved"] and abs(x - d["x0"]) + abs(y - d["y0"]) > 4: d["moved"] = True
        if not d["moved"]: return
        rect = QRectF(QPointF(d["x0"], d["y0"]), QPointF(x, y)).normalized()
        if d["keys"]:
            L = self.sel_lane()
            if L:
                c, ly, lh = L; ks = float(UI["key_size"]); cx0 = self.t2x(c["start"])
                hit = {t for t in self.key_times(c) if rect.intersects(QRectF(cx0 + t * self.pps - ks, ly + lh / 2 - ks, 2 * ks, 2 * ks))}
                app.sel_keys = hit | d["kbase"]; app.sel_keys_clip = c["id"]
        else:
            ids = set()
            for tr, ty, h in self.lanes():
                if tr["locked"]: continue
                for c in app.proj.clips:
                    if c["track"] == tr["id"] and rect.intersects(QRectF(self.t2x(c["start"]), ty, c["dur"] * self.pps, h)): ids.add(c["id"])
            app.set_multi(with_groups(app, ids) | d["base"])
        self.update()
    def keymove(self, x):
        d = self.drag; c = d["clip"]; fps = self.app.proj.fps; dt = self.x2t(x) - d["t0"]
        if not d["moved"] and abs(dt) * self.pps < 3: return
        d["moved"] = True; dt = round(dt * fps) / fps; ts = [t for _, t in d["orig"]]
        if "fixed" not in d:                                   # Patch 42: the keys that stay where they are are snap targets
            mv = {id(kf) for kf, _ in d["orig"]}; fx = set()
            for pr in c.get("props", {}).values(): fx |= {round(k["t"], 3) for k in pr.get("k", []) if id(k) not in mv}
            for e_ in c.get("effects", []):
                for tk in (e_.get("keys") or {}).values(): fx |= {round(k["t"], 3) for k in tk if id(k) not in mv}
            d["fixed"] = fx
        if ts:
            tg = [self.app.t - c["start"]] + [m_ - c["start"] for m_ in getattr(self.app.proj, "markers", ())] + list(d["fixed"]); best = None
            for t0 in ts:
                st, _ln = self.snap(t0 + dt + c["start"], [g + c["start"] for g in tg])
                if _ln is not None and (best is None or abs(st - (t0 + dt + c["start"])) < abs(best[0])): best = (st - (t0 + dt + c["start"]), _ln)
            self.snap_line = best[1] if best else None
            if best: dt += best[0]
        if ts: dt = max(-min(ts), min(c["dur"] - max(ts), dt))
        for kf, t0 in d["orig"]: kf["t"] = t0 + dt
        for pr in c.get("props", {}).values():
            pr.get("k", []).sort(key=lambda k: k["t"])
        for fx in c.get("effects", []):
            for track in (fx.get("keys") or {}).values():
                track.sort(key=lambda k: k["t"])
        self.app.sel_keys = {round(t0 + dt, 3) for _, t0 in d["orig"]}
        self.app.request_render(); self.update()
    def draw_wave(self, p, c, band, W):
        peaks = self.app.thumbs.wave(c["path"])
        gain = float(self.app.settings["waveform_gain"])
        vk = c["props"]["volume"]["k"]; vconst = c["props"]["volume"]["v"] / 100
        x0, x1 = int(max(band.left(), self.HEAD)), int(min(band.right(), W))
        if peaks is not None and len(peaks):
            mid, amp = band.center().y(), band.height() / 2 - 1; lines = []
            for xi in range(x0, x1, 2):
                lt = (xi - band.left()) / self.pps; idx = int(src_time(c, lt) * 100)
                if 0 <= idx < len(peaks):
                    a = min(1.0, peaks[idx] * gain * (prop_at(c, "volume", lt) / 100 if vk else vconst)) * amp
                    lines.append(QLineF(xi, mid - a, xi, mid + a))
            p.setPen(QPen(QColor(UI["tl_wave"]), 1)); p.drawLines(lines)
        pts = []
        for xi in range(x0, x1 + 4, 4):
            v = prop_at(c, "volume", (xi - band.left()) / self.pps) if vk else vconst * 100
            pts.append(QPointF(xi, band.bottom() - min(v, 200) / 200 * band.height()))
        if len(pts) > 1: p.setPen(QPen(QColor(UI["tl_wave_vol"]), 1.2)); p.drawPolyline(QPolygonF(pts))
    def _compound_curve(self, comp, gain):
        """(curve, t0) of the sound inside a compound clip. Computed once and kept until something that shapes the sound changes
        (or until a file's waveform that was still being read is ready), so painting the timeline does not walk the clips again."""
        cache = self.__dict__.setdefault("_cwave", {}); sig = (wave_signature(comp), gain); hit = cache.get(comp["id"])
        if hit is not None and hit[0] == sig: return hit[1], hit[2]
        curve, t0, ok = compound_wave(comp, self.app.thumbs.wave, gain)
        if ok:
            cache[comp["id"]] = (sig, curve, t0)
            while len(cache) > 64: cache.pop(next(iter(cache)))
        return curve, t0
    def _compound_amp(self, comp, t_inner, gain, depth=0):
        """Loudness (0..1) of everything inside a compound clip at the compound's inner time."""
        curve, t0 = self._compound_curve(comp, gain); return wave_at(curve, t0, t_inner)
    def draw_compound_wave(self, p, c, band, W):
        """Waveform of a compound clip: the sound of all the clips inside it, with the compound's own volume, and the
        volume line like on every other clip (drag it to change the volume)."""
        gain = float(self.app.settings["waveform_gain"]); x0, x1 = int(max(band.left(), self.HEAD)), int(min(band.right(), W))
        mid, amp = band.center().y(), band.height() / 2 - 1; lines = []
        vk = c["props"]["volume"]["k"]; vconst = c["props"]["volume"]["v"] / 100
        curve, ct0 = self._compound_curve(c, gain)
        for xi in range(x0, x1, 2):
            lt = (xi - band.left()) / self.pps
            a = wave_at(curve, ct0, src_time(c, lt))          # follows the speed of the compound
            if a <= 0: continue
            a = min(1.0, a * (prop_at(c, "volume", lt) / 100 if vk else vconst)) * amp
            lines.append(QLineF(xi, mid - a, xi, mid + a))
        p.setPen(QPen(QColor(UI["tl_wave"]), 1)); p.drawLines(lines)
        pts = []
        for xi in range(x0, x1 + 4, 4):
            v = prop_at(c, "volume", (xi - band.left()) / self.pps) if vk else vconst * 100
            pts.append(QPointF(xi, band.bottom() - min(v, 200) / 200 * band.height()))
        if len(pts) > 1: p.setPen(QPen(QColor(UI["tl_wave_vol"]), 1.2)); p.drawPolyline(QPolygonF(pts))
    # ---- interaction ----
    def hit_vol(self, x, y):
        lane = {tr["id"]: (ty, h) for tr, ty, h in self.lanes()}
        for c in reversed(self.app.proj.clips):
            if c["kind"] not in ("video", "audio", "compound") or c["props"]["volume"]["k"]: continue
            if c["track"] not in lane: continue
            ty, h = lane[c["track"]]
            if not (ty <= y < ty + h): continue
            cx, cw = self.t2x(c["start"]), c["dur"] * self.pps
            if not (cx <= x <= cx + cw): continue
            top, bot = (ty + h - 18, ty + h - 4) if c["kind"] == "video" else (ty + h - 17, ty + h - 1) if c["kind"] == "compound" else (ty + 18, ty + h - 4)
            yy = vol_to_y(c["props"]["volume"]["v"], top, bot)
            if abs(y - yy) <= 5: return c, top, bot
        return None
    def hit_clip(self, x, y):
        lane = {tr["id"]: (ty, h) for tr, ty, h in self.lanes()}
        for c in reversed(self.app.proj.clips):
            if c["track"] not in lane: continue
            ty, h = lane[c["track"]]
            if not (ty <= y < ty + h): continue
            cx, cw = self.t2x(c["start"]), c["dur"] * self.pps
            if cx - 3 <= x <= cx + cw + 3:
                edge = None
                if cw >= 14: edge = "trim_l" if x - cx < 7 else "trim_r" if cx + cw - x < 7 else None
                return c, edge
        return None
    def snap_points(self, exclude):
        ex = {exclude} | set(getattr(self.app, "multi", set()) or ())      # the selected clips move with the dragged one: they are not snap targets
        pts = [0.0, self.app.t] + list(getattr(self.app.proj, "markers", ()) or ())
        for c in self.app.proj.clips:
            if c["id"] not in ex: pts += [c["start"], c["start"] + c["dur"]]
        return pts
    def key_snap_points(self):
        """Patch 42: times the playhead and moved keyframes click to: the keyframes of the selected clip (clip properties and effect
        parameters, the same ones its key lane shows) and the markers."""
        pts = list(getattr(self.app.proj, "markers", ()) or ()); c = self.app.sel_clip()
        if c: pts += [c["start"] + t for t in self.key_times(c)]
        for k in self.app.proj.clips: pts += [k["start"], k["start"] + k["dur"]]      # clip head / tail
        return pts
    def snap(self, t, pts, px=None):
        on = self.app.snap_on
        if QApplication.keyboardModifiers() & (Qt.ShiftModifier | Qt.ControlModifier): on = not on
        if not on: return t, None
        thr = (px if px is not None else 8) / self.pps; best = None
        if getattr(self.app, "proj", None) is not None: pts = list(pts) + MK.beat_snap_points(self.app.proj, t, thr * 1.5)       # Patch 44: Lock to beat
        for s in pts:
            d = abs(s - t)
            if d < thr and (best is None or d < best[0]): best = (d, s)
        return (best[1], best[1]) if best else (t, None)
    def _press_core(self, e):
        if not self.app.proj: return
        pos = e.position(); x, y = pos.x(), pos.y(); app = self.app
        if e.button() == Qt.MiddleButton: self.drag = {"mode": "pan", "x": x, "y": y, "h": self.hbar.value(), "v": self.vbar.value()}; return
        if e.button() != Qt.LeftButton: return
        if self.in_mark_zone(x, y):
            mods = e.modifiers(); hit = self.mark_hit(x)
            if hit is not None:                                            # Patch 44: drag a mark along the ruler (it locks to the beat when that is on)
                k = MK.key(hit)
                if mods & (Qt.ControlModifier | Qt.ShiftModifier):
                    self.sel_marks.discard(k) if k in self.sel_marks else self.sel_marks.add(k)
                elif k not in self.sel_marks:
                    self.sel_marks = {k}
                app.seek(hit); self.drag = {"mode": "markdrag", "cur": hit, "moved": False, "before": app.begin(), "x0": x}; self.update(); return
            base = set(self.sel_marks) if (mods & (Qt.ControlModifier | Qt.ShiftModifier)) else set()
            self.drag = {"mode": "mark_marquee", "x0": x, "y0": y, "x": x, "y": y, "base": base, "moved": False}; return
        if y < self.RULER and x >= self.HEAD:
            self.drag = {"mode": "scrub"}; t, self.snap_line = self.snap(max(0.0, self.x2t(x)), self.key_snap_points(), int(UI["tl_snap_px"])); app.seek(t); return
        if x < self.HEAD:
            for tr, ty, h in self.lanes():
                for k, rc, lab, act in self.chips(tr, ty, h):
                    if rc.contains(pos):
                        b = app.begin(); tr[k] = not tr[k]; app.commit(b); app.on_changed(); return
            hl = next((tr for tr, ty, h in self.lanes() if ty <= y < ty + h), None)       # Patch 42: drag a layer by its header to reorder
            if hl is not None: self.drag = {"mode": "trackmove", "tid": hl["id"], "y0": y, "moved": False, "before": app.begin(), "ins": None}
            return
        mods = e.modifiers(); lane = self.sel_lane(); add = bool(mods & (Qt.ControlModifier | Qt.ShiftModifier))
        in_lane = bool(lane and lane[1] <= y < lane[1] + lane[2])
        if (mods & Qt.AltModifier) and in_lane: self.start_marquee(x, y, True, add); return
        cands = self.overlap_candidates(x, y); forced_trim = None; pending_cycle = False
        if cands:
            sig = [(k[0], k[1]["id"], k[2]) for k in cands]
            same_spot = self._cyc and math.hypot(x - self._cyc["x"], y - self._cyc["y"]) <= 6 and self._cyc["sig"] == sig
            if not same_spot: self._cyc = {"x": x, "y": y, "idx": 0, "sig": sig}
            chosen = cands[self._cyc["idx"] % len(cands)]
            pending_cycle = len(cands) > 1
            if chosen[0] == "key":
                self.start_keymove((chosen[1], chosen[2]), x, mods, y)
                if self.drag and pending_cycle: self.drag["pending_cycle"] = True
                return
            forced_trim = (chosen[1], chosen[2])
        else:
            self._cyc = None
        vhit = self.hit_vol(x, y) if not forced_trim else None
        if vhit:
            c, top, bot = vhit; app.select(c["id"])
            self.drag = {"mode": "vol", "clip": c, "top": top, "bot": bot, "before": app.begin()}
            return
        hit = forced_trim or self.hit_clip(x, y)
        if hit:
            # Roll edit (drag the border of two touching clips: one grows, the other shrinks) only when NO clip was
            # selected before this press. When a clip is selected, dragging its edge changes that clip alone.
            nothing_selected = app.sel is None
            c, edge = hit; app.select(c["id"]); tr = app.proj.track(c["track"])
            if tr and tr["locked"]: return
            self.drag = {"mode": edge or "move", "clip": c, "start": c["start"], "inp": c["inp"], "dur": c["dur"], "roll": nothing_selected,
                         "keys": copy.deepcopy(c["props"]), "before": app.begin(), "off": self.x2t(x) - c["start"],
                         "x0": x, "pending_cycle": pending_cycle}
            if edge == "trim_l":
                nb = neighbor_before(app.proj.clips, c["track"], c["id"], c["start"])
                self.drag["nbr"] = nb
                if nb is not None: self.drag["nbr0"] = {"start": nb["start"], "dur": nb["dur"], "inp": nb["inp"]}
            elif edge == "trim_r":
                nb = neighbor_after(app.proj.clips, c["track"], c["id"], c["start"] + c["dur"])
                self.drag["nbr"] = nb
                if nb is not None:
                    self.drag["nbr0"] = {"start": nb["start"], "dur": nb["dur"], "inp": nb["inp"]}
                    self.drag["nbr_keys"] = copy.deepcopy(nb["props"])
        else:
            self.start_marquee(x, y, in_lane, add)
    def in_mark_zone(self, x, y): return self.mark_bar_visible() and x >= self.HEAD and y >= self.height() - self.MARK_H      # marks sit in the mark bar at the bottom
    def mark_hit(self, x):
        """The time of the mark under x on the ruler (within 7 px), or None."""
        P = self.app.proj
        if not P or not P.markers: return None
        best = min(P.markers, key=lambda v: abs(self.t2x(v) - x)); return best if abs(self.t2x(best) - x) <= 7 else None
    def _move_core(self, e):
        if not self.app.proj: return
        pos = e.position(); x, y = pos.x(), pos.y(); d = self.drag; app = self.app
        if not d and self.in_mark_zone(x, y):
            self.setCursor(Qt.SizeHorCursor if self.mark_hit(x) is not None else Qt.ArrowCursor); return
        if d and d["mode"] == "markdrag":
            if not d["moved"] and abs(x - d["x0"]) < 3: return
            d["moved"] = True; old_k = MK.key(d["cur"]); d["cur"] = MK.move_mark(app.proj, d["cur"], max(0.0, self.x2t(x)), app.proj.fps)
            if old_k in self.sel_marks: self.sel_marks.discard(old_k); self.sel_marks.add(MK.key(d["cur"]))
            self.update(); return
        if d and d["mode"] == "mark_marquee":
            d["x"], d["y"] = x, y
            if not d["moved"] and abs(x - d["x0"]) + abs(y - d["y0"]) > 4: d["moved"] = True
            if d["moved"]:
                x0, x1 = min(d["x0"], x), max(d["x0"], x)
                self.sel_marks = set(d["base"]) | {MK.key(mk) for mk in getattr(app.proj, "markers", ()) if x0 <= self.t2x(mk) <= x1}
                self.update()
            return
        if not d:
            hit = self.hit_clip(x, y) if x > self.HEAD and y > self.RULER else None
            kh = self.key_hit(x, y) if x > self.HEAD and y > self.RULER else None
            if kh: self.setCursor(Qt.PointingHandCursor)
            elif hit and hit[1]: self.setCursor(Qt.SizeHorCursor)
            else: self.unsetCursor()
            return
        m = d["mode"]
        if m == "pan": self.hbar.setValue(int(d["h"] - (x - d["x"]))); self.vbar.setValue(int(d["v"] - (y - d["y"]))); return
        if m == "scrub": t, self.snap_line = self.snap(max(0.0, self.x2t(x)), self.key_snap_points(), int(UI["tl_snap_px"])); app.seek(t); self.update(); return
        if m == "trackmove": self.trackmove(y); return
        if m == "marquee": self.marquee_move(x, y); return
        if m == "keymove": self.keymove(x); return
        c = d["clip"]; fps = app.proj.fps
        if m == "move":
            ns = max(0, self.x2t(x) - d["off"]); pts = self.snap_points(c["id"])
            edges = [0.0, c["dur"]] + [xe for o, s0 in d.get("grp", ()) for xe in (s0 - d["start"], s0 - d["start"] + o["dur"])]      # edges of every clip that moves together
            best = None
            for ed in edges:
                sn, ln = self.snap(ns + ed, pts)
                if ln is not None and (best is None or abs(sn - ns - ed) < best[0]): best = (abs(sn - ns - ed), sn - ed, ln)
            if best: ns = best[1]; self.snap_line = best[2]
            else: self.snap_line = None
            c["start"] = max(0.0, ns)
            want = "audio" if c["kind"] == "audio" else "video"; lanes = self.lanes(); self.drop_hint = None
            over = next(((tr, ty, h) for tr, ty, h in lanes if ty <= y < ty + h), None)
            if over:
                if over[0]["kind"] == want and not over[0]["locked"]: c["track"] = over[0]["id"]
            elif lanes:
                if y < lanes[0][1]: self.drop_hint = "top"
                elif y > lanes[-1][1] + lanes[-1][2]: self.drop_hint = "bottom"
        elif m == "trim_l":
            # The edge may roll the clip it touches: that one shrinks or grows by the same amount, so the two stay
            # joined with no gap and no overlap. apply_18/19's "no overlap" bug is fixed by always clamping to the
            # neighbour (rolling it when they touch, or simply not passing it when there is a gap).
            requested, self.snap_line = self.snap(self.x2t(x), self.snap_points(c["id"]))
            c0 = {"start": d["start"], "dur": d["dur"], "inp": d["inp"], "src_dur": src_limit(c), "kind": c["kind"], "props": d["keys"]}
            nb, nb0 = d.get("nbr"), d.get("nbr0")
            prev_snap = dict(nb0, src_dur=src_limit(nb), kind=nb["kind"], props=nb["props"]) if (nb is not None and nb0 is not None) else None
            roll = d.get("roll", True)
            lo, hi = trim_l_bounds(c0, prev_snap, fps, roll)
            ns = max(lo, min(requested, hi))
            delta = ns - d["start"]; c["start"] = ns; c["dur"] = d["start"] + d["dur"] - ns
            if c["kind"] not in ("image", "text"): c["inp"] = max(0.0, d["inp"] + src_delta({"kind": c["kind"], "inp": d["inp"], "props": d["keys"]}, delta))
            for name, pr in c["props"].items():
                for kf, k0 in zip(pr["k"], d["keys"][name]["k"]): kf["t"] = k0["t"] - delta
            if roll and nb is not None and nb0 is not None and touches(nb0["start"] + nb0["dur"], d["start"], fps):
                nb["dur"] = nb0["dur"] + delta
        elif m == "trim_r":
            requested, self.snap_line = self.snap(self.x2t(x), self.snap_points(c["id"]))
            c0 = {"start": d["start"], "dur": d["dur"], "inp": d["inp"], "src_dur": src_limit(c), "kind": c["kind"], "props": d["keys"]}
            nb, nb0 = d.get("nbr"), d.get("nbr0")
            next_snap = dict(nb0, src_dur=src_limit(nb), kind=nb["kind"], props=d.get("nbr_keys") or nb["props"]) if (nb is not None and nb0 is not None) else None
            roll = d.get("roll", True)
            lo, hi = trim_r_bounds(c0, next_snap, fps, roll)
            ne = max(lo, min(requested, hi))
            c["dur"] = ne - d["start"]
            old_end = d["start"] + d["dur"]
            if roll and nb is not None and nb0 is not None and touches(old_end, nb0["start"], fps):
                delta = ne - old_end; nb["start"] = nb0["start"] + delta
                if nb["kind"] not in ("image", "text"): nb["inp"] = max(0.0, nb0["inp"] + src_delta({"kind": nb["kind"], "inp": nb0["inp"], "props": d.get("nbr_keys") or nb["props"]}, delta))
                nb["dur"] = nb0["dur"] - delta
                nbk = d.get("nbr_keys")
                if nbk:
                    for name, pr in nb["props"].items():
                        for kf, k0 in zip(pr["k"], nbk[name]["k"]): kf["t"] = k0["t"] - delta
        elif m == "vol":
            c["props"]["volume"]["v"] = round(y_to_vol(y, d["top"], d["bot"]))
        app.request_render(); self.update()
    def mouseReleaseEvent(self, e):
        d = self.drag; self.drag = None; self.snap_line = None; app = self.app
        if d and d["mode"] == "markdrag":
            if d["moved"]: app.commit(d["before"]); app.seek(d["cur"])
            self.update(); return
        if d and d["mode"] == "mark_marquee":
            if not d["moved"]: self.sel_marks = set(d["base"])
            self.update(); return
        if d and d["mode"] == "scrub" and app.playing:
            app.audio.start(app.proj, app.t)
        if d and d.get("pending_cycle"):
            moved = bool(d.get("moved"))
            if d.get("mode") in ("trim_l", "trim_r"):
                c = d["clip"]
                moved = abs(c["start"] - d["start"]) > 1e-6 or abs(c["dur"] - d["dur"]) > 1e-6
            if not moved and self._cyc:
                self._cyc["idx"] = (self._cyc["idx"] + 1) % max(1, len(self._cyc["sig"]))
        if d and d["mode"] == "vol":
            app.commit(d["before"]); app.on_changed()
        if d and d["mode"] == "keymove" and d["moved"]:
            moved = {id(kf) for kf, _ in d["orig"]}
            for pr in d["clip"]["props"].values():     # a moved key replaces any key it lands on
                mt = [k["t"] for k in pr["k"] if id(k) in moved]
                pr["k"] = [k for k in pr["k"] if id(k) in moved or all(abs(k["t"] - t) > 1e-4 for t in mt)]
                pr["k"].sort(key=lambda k: k["t"])
            app.commit(d["before"]); app.on_changed()
        elif d and d["mode"] == "marquee" and not d["moved"]:     # plain click on empty space
            if d["keys"] and getattr(app, "sel_keys", None): app.sel_keys = set()
            else: app.set_multi(set()); app.seek(self.x2t(d["x0"]))
        if d and d["mode"] in ("move", "trim_l", "trim_r"):
            c = d["clip"]; want = "audio" if c["kind"] == "audio" else "video"
            if d["mode"] == "move":
                hint = self.drop_hint; self.drop_hint = None
                if hint: c["track"] = app.proj.add_track(want, 0 if hint == "top" else len(app.proj.tracks))["id"]
                elif not app.track_free(c["track"], c["start"], c["start"] + c["dur"], c["id"]):
                    idx = app.proj.track_index(c["track"])
                    c["track"] = app.proj.add_track(want, idx if want == "video" else idx + 1)["id"]
                for o, _s in d.get("grp", ()):          # the others of the selection must not cover clips that were not selected
                    if not app.track_free(o["track"], o["start"], o["start"] + o["dur"], o["id"]): app.place_free(o)
                app.prune_tracks()                      # Patch 42: the layer the clip left is removed when it is empty
            app.commit(d["before"]); app.on_changed()
        if d and d["mode"] == "trackmove":
            self.track_line = None; self.unsetCursor()
            if d["moved"] and d.get("ins") is not None and self.move_track(d["tid"], d["ins"]): app.commit(d["before"]); app.on_changed()
        self.update()
    def trackmove(self, y):
        """Dragging a layer by its header: find where it would go (among layers of its own kind) and show a line there."""
        d = self.drag; lanes = self.lanes(); me = next((l for l in lanes if l[0]["id"] == d["tid"]), None)
        if me is None: return
        if not d["moved"] and abs(y - d["y0"]) < 6: return
        d["moved"] = True; same = [l for l in lanes if l[0]["kind"] == me[0]["kind"]]; ins = None; line = same[-1][1] + same[-1][2]
        for tr, ty, h in same:
            if y < ty + h / 2.0: ins = tr["id"]; line = ty; break
        d["ins"] = ins if ins is not None else ""            # "" = at the end of its group
        self.track_line = line; self.setCursor(Qt.ClosedHandCursor); self.update()
    def move_track(self, tid, before_id):
        """Put layer `tid` in front of layer `before_id` ("" = last of its kind). The order of the layers is the stacking order."""
        pr = self.app.proj; tr = pr.track(tid)
        if tr is None or before_id == tid: return False
        old = [t["id"] for t in pr.tracks]; rest = [t for t in pr.tracks if t["id"] != tid]
        if before_id: i = next((k for k, t in enumerate(rest) if t["id"] == before_id), None)
        else:
            idx = [k for k, t in enumerate(rest) if t["kind"] == tr["kind"]]; i = (idx[-1] + 1) if idx else len(rest)
        if i is None: return False
        rest.insert(i, tr); pr.tracks = rest
        return [t["id"] for t in pr.tracks] != old
    touch_ok = True; touch_menu = True                                  # Touch: pinch = zoom time, two fingers = scroll, long press = menu
    def touch_pinch(self, f, pos): self.set_zoom(self.pps * f, (self.x2t(pos.x()), pos.x()))
    def touch_pan(self, dx, dy):
        self.hbar.setValue(int(self.hbar.value() - dx))
        if self.vbar.isVisible(): self.vbar.setValue(int(self.vbar.value() - dy))
    def wheelEvent(self, e):
        dy, dx = e.angleDelta().y(), e.angleDelta().x()
        if e.modifiers() & Qt.ControlModifier:
            mx = e.position().x(); self.set_zoom(self.pps * (1.15 if dy > 0 else 1 / 1.15), (self.x2t(mx), mx))
        elif e.modifiers() & Qt.ShiftModifier or dx:
            self._mark_manual_scroll(); self.hbar.setValue(self.hbar.value() - (dy or dx))
        elif self.vbar.isVisible():
            self._mark_manual_scroll(); self.vbar.setValue(self.vbar.value() - dy // 2)
        else:
            self._mark_manual_scroll(); self.hbar.setValue(self.hbar.value() - dy)
    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls() or e.mimeData().text().startswith("minicut-fxbox:"): e.setDropAction(Qt.CopyAction); e.accept()
    def dragMoveEvent(self, e): e.setDropAction(Qt.CopyAction); e.accept()
    def dropEvent(self, e):
        md = e.mimeData().text()
        if md.startswith("minicut-fxbox:") and not e.mimeData().hasUrls():          # an effect dragged from the gallery: becomes an effect box
            pos = e.position(); t, _ = self.snap(max(0.0, self.x2t(pos.x())), self.snap_points(None))
            over = next((tr["id"] for tr, ty, h in self.lanes() if ty <= pos.y() < ty + h), None)
            self.app.add_fxbox(md.split(":", 1)[1], t, over); e.setDropAction(Qt.CopyAction); e.accept(); return
        paths = [u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()]; pos = e.position()
        t, _ = self.snap(max(0.0, self.x2t(pos.x())), self.snap_points(None))
        over = next((tr["id"] for tr, ty, h in self.lanes() if ty <= pos.y() < ty + h), None)
        self.app.add_files(paths, t, over); e.setDropAction(Qt.CopyAction); e.accept()
    def _context_core(self, e):
        if not self.app.proj: return
        x, y = e.pos().x(), e.pos().y(); app = self.app; m = QMenu(self)
        if (y < self.RULER or self.in_mark_zone(x, y)) and x >= self.HEAD:                    # Patch 42/44: marks (same menu in Bone2D)
            MKU.build_mark_menu(m, app.proj, self.x2t(x), self.pps, app.mark_hooks()); m.exec(e.globalPos()); return
        if x < self.HEAD:
            lane = next(((tr, ty, h) for tr, ty, h in self.lanes() if ty <= y < ty + h), None)
            if lane:
                tr = lane[0]
                m.addAction("Rename track", lambda: app.rename_track(tr)); m.addAction("Delete track", lambda: app.delete_track(tr))
                m.addAction("Remove gaps in this track", lambda: app.close_gaps([tr["id"]]))
                m.addSeparator()
            m.addAction("Remove gaps in all tracks", app.close_gaps_all); m.addSeparator()
            m.addAction("Add video track", lambda: app.add_track("video")); m.addAction("Add audio track", lambda: app.add_track("audio"))
        else:
            hit = self.hit_clip(x, y)
            if not hit: return
            app.select(hit[0]["id"])
            m.addAction("Split at playhead", app.split); m.addAction("Duplicate", app.duplicate); m.addAction("Copy", app.copy_clip)
            m.addAction("Replace media…", app.replace_media)
            if hit[0].get("kind") in ("video", "compound"): m.addAction("Extract audio", app.extract_audio)
            m.addAction("Replace media…", app.replace_media) if False else None
            m.addAction("Add / remove keyframe", app.key_all)
            km = m.addMenu("Keyframes")
            km.addAction("Copy keyframes", app.copy_sel_keys)
            if getattr(app, "_key_copy", None): km.addAction("Paste keyframes at playhead", app.paste_sel_keys)
            km.addAction("Duplicate keyframes", app.duplicate_sel_keys)
            km.addAction("Reverse keyframes", app.reverse_sel_keys)
            if getattr(app, "sel_keys", None): km.addAction("Delete selected keyframes", app.delete_sel_keys)
            m.addSeparator(); m.addAction("Delete", app.delete_sel)
        m.exec(e.globalPos())
    def mousePressEvent(self, e):
        app = self.app
        if not app.proj: return
        if not hasattr(app, "multi"): app.multi = set()
        pos = e.position(); x, y = pos.x(), pos.y()
        if e.button() == Qt.LeftButton and x >= self.HEAD and (e.modifiers() & Qt.ControlModifier):
            hit = self.hit_clip(x, y)
            if hit:
                ids = _group_ids(app, hit[0])
                if hit[0]["id"] in app.multi: app.multi -= ids
                else:
                    if app.sel: app.multi |= _group_ids(app, app.sel_clip()) if app.sel_clip() else set()
                    app.multi |= ids
                app.sel = hit[0]["id"]; app.refresh_ui(); self.update(); return
        self._press_core(e)
        d = self.drag
        if app.sel is None: app.multi = set()
        if d and d.get("mode") in ("move", "trim_l", "trim_r"):
            c = d["clip"]
            if c["id"] not in app.multi: app.multi = _group_ids(app, c)
            others = [o for o in app.proj.clips if o["id"] in app.multi and o["id"] != c["id"] and not (app.proj.track(o["track"]) or {}).get("locked")]
            d["grp"] = [(o, o["start"]) for o in others] if d["mode"] == "move" else []
            if d["mode"] != "move" and others: d["gtrim"] = [self._trim_orig(o) for o in others]; d["roll"] = False      # several clips: no roll edit, they are all trimmed
    def mouseMoveEvent(self, e):
        self._move_core(e)
        d = self.drag
        if not d: return
        if d.get("mode") == "move" and d.get("grp"):
            c = d["clip"]; delta = c["start"] - d["start"]; mn = min(s for _, s in d["grp"])
            if mn + delta < 0: delta = -mn; c["start"] = d["start"] + delta
            for o, s in d["grp"]: o["start"] = s + delta
            self.app.request_render(); self.update()
        elif d.get("mode") in ("trim_l", "trim_r") and d.get("gtrim"): self._group_trim(d)
    def _trim_orig(self, o):
        """Everything needed to trim clip o from its state at the mouse press (and the clips it must not run into)."""
        clips = self.app.proj.clips
        def snap_of(nb): return None if nb is None else {"start": nb["start"], "dur": nb["dur"], "inp": nb["inp"], "src_dur": src_limit(nb), "kind": nb["kind"], "props": nb["props"]}
        return {"clip": o, "start": o["start"], "dur": o["dur"], "inp": o["inp"], "keys": copy.deepcopy(o["props"]), "src_dur": src_limit(o), "kind": o["kind"],
                "prev": snap_of(neighbor_before(clips, o["track"], o["id"], o["start"])), "next": snap_of(neighbor_after(clips, o["track"], o["id"], o["start"] + o["dur"]))}
    @staticmethod
    def _apply_trim(clip, o, left, delta):
        """Trim `clip` (state at the press: o) by delta: the left edge moves by delta, or the right edge does."""
        if left:
            ns = o["start"] + delta; clip["start"] = ns; clip["dur"] = o["start"] + o["dur"] - ns
            if clip["kind"] not in ("image", "text"): clip["inp"] = max(0.0, o["inp"] + src_delta({"kind": clip["kind"], "inp": o["inp"], "props": o["keys"]}, delta))
            for name, pr in clip["props"].items():
                for kf, k0 in zip(pr["k"], o["keys"][name]["k"]): kf["t"] = k0["t"] - delta
        else: clip["dur"] = o["dur"] + delta
    def _group_trim(self, d):
        """Several clips selected: dragging an edge trims / stretches every one of them by the same amount, as far as
        the most limited of them allows (end of its file, the clip next to it ...)."""
        c = d["clip"]; fps = self.app.proj.fps; left = d["mode"] == "trim_l"
        delta = (c["start"] - d["start"]) if left else (c["start"] + c["dur"] - d["start"] - d["dur"]); lo, hi = -1e9, 1e9
        for g in d["gtrim"]:
            o0 = {"start": g["start"], "dur": g["dur"], "inp": g["inp"], "src_dur": g["src_dur"], "kind": g["kind"], "props": g["keys"]}
            if left: a, b = trim_l_bounds(o0, g["prev"], fps, False); lo, hi = max(lo, a - g["start"]), min(hi, b - g["start"])
            else: a, b = trim_r_bounds(o0, g["next"], fps, False); e0 = g["start"] + g["dur"]; lo, hi = max(lo, a - e0), min(hi, b - e0)
        delta = max(lo, min(hi, delta))
        self._apply_trim(c, d, left, delta)
        for g in d["gtrim"]: self._apply_trim(g["clip"], g, left, delta)
        self.app.request_render(); self.update()
    def _proxy_states(self):
        """Finished proxy pieces per video file. Checked twice a second by a timer, never on every paint."""
        if not hasattr(self, "_pxy_timer"):
            self._pxy = {}; self._pxy_timer = QTimer(self); self._pxy_timer.setInterval(500)
            self._pxy_timer.timeout.connect(self._proxy_poll); self._pxy_timer.start()
        return self._pxy
    def _proxy_poll(self):
        P = self.app.proj
        if not P or not getattr(self.app.pool, "use_proxy", False):
            if self._pxy: self._pxy = {}; self.update()
            return
        self.app.pool.prepare(P.clips, self.app.t)
        new = {}
        for c, off in proxy_sources(P.clips):
            if c.get("kind") == "video" and c.get("path") and c["path"] not in new:
                new[c["path"]] = proxy_runs(c["path"])
        if new != self._pxy: self._pxy = new; self.update()
    def _draw_proxy_bars(self):
        """Under the ruler, for every clip (also inside compound clips):
        video: grey = the whole clip, yellow = the part that already has a finished proxy; image / gif: cyan = no proxy
        needed. Text and audio have no bar. Yellow parts are drawn as merged runs, not one rectangle per piece."""
        self._proxy_states(); P = self.app.proj
        if not P: return
        use = getattr(self.app.pool, "use_proxy", False)
        p = QPainter(self._dev or self); p.setPen(Qt.NoPen); W = self.width(); y = self.RULER - 5
        for c, off in proxy_sources(P.clips):
            k = c.get("kind")
            if k not in ("video", "image", "gif"): continue
            s = c["start"] + off; d = c["dur"]; inp = c.get("inp", 0.0)
            x0 = max(self.HEAD, self.t2x(s)); x1 = min(W, self.t2x(s + d))
            if x1 <= x0: continue
            if k != "video":
                p.setBrush(QColor("#2fb6ff")); p.drawRect(QRectF(x0, y, x1 - x0, 3)); continue
            if not use: continue
            p.setBrush(QColor("#3a3f4b")); p.drawRect(QRectF(x0, y, x1 - x0, 3))
            p.setBrush(QColor("#f2c94c"))
            for ks, ke in (self._pxy.get(c.get("path")) or []):
                a = max(ks, inp); b = min(ke, src_time(c, d))
                if b <= a: continue
                px0 = max(self.HEAD, self.t2x(s + local_of_src(c, a - inp))); px1 = min(W, self.t2x(s + local_of_src(c, b - inp)))
                if px1 > px0: p.drawRect(QRectF(px0, y, px1 - px0, 3))
        p.end()
    _dev = None; _hide_ph = False; _pc = None; _pc_sig = None
    def _draw_playhead(self, p, H):
        if self.app.proj:
            p.fillRect(QRect(0, 0, self.HEAD, self.RULER), QColor(UI["tl_ruler_bg"]))
            p.setPen(QColor("#5aa2ff")); p.drawText(QRect(10, 0, self.HEAD, self.RULER), Qt.AlignVCenter, fmt_time(self.app.t, self.app.proj.fps))
        x = self.t2x(self.app.t)
        if x >= self.HEAD:
            p.setPen(QPen(QColor(UI["tl_playhead"]), float(UI["tl_playhead_w"]))); p.drawLine(QPointF(x, self.RULER - 4), QPointF(x, H))
            p.setPen(Qt.NoPen); p.setBrush(QColor(UI["tl_playhead_head"]))
            p.drawPolygon(QPolygonF([QPointF(x - 6, 4), QPointF(x + 6, 4), QPointF(x + 6, 16), QPointF(x, 24), QPointF(x - 6, 16)]))
    def _static_sig(self):
        a = self.app; P = a.proj
        return (self.width(), self.height(), round(self.pps, 5), self.xoff, self.yoff, a.sel, id(P), len(P.clips), len(P.tracks),
                round(sum(c["start"] * 1.7 + c["dur"] * 1.3 + c["inp"] for c in P.clips), 4),
                sum(len(self.key_times(c)) for c in P.clips),
                len(getattr(a, "multi", ())), tuple(sorted(getattr(a, "multi", ()))), tuple(sorted(getattr(a, "_copied_ids", ()))), len(getattr(a.thumbs, "cache", ())),
                tuple(sorted(getattr(a, "sel_keys", ()))), getattr(a, "sel_keys_clip", None), getattr(a, "sel_layer", None), str([tracks(c) for c in P.clips if c["id"] == getattr(a, "sel_keys_clip", None)]),
                tuple(getattr(P, "markers", ())), tuple(sorted(self.sel_marks)), bool(P.beat_grid.get("show")), self.mark_bar_visible(),
                UI["key_color_tf"], UI["key_color_audio"], UI["key_color_speed"], UI["key_picked"], UI["marquee"], UI["key_marquee"],
                UI["tl_mark"], UI["tl_mark_bg"], UI["tl_mark_marquee"],
                tuple(sorted(getattr(getattr(a, "renderer", None), "bake", None) and a.renderer.bake.status().items() or ())))
    def paintEvent(self, e):
        # Patch 38: while the preview plays, everything except the playhead is drawn once and then only copied.
        a = self.app
        if a.proj and a.playing and not self.drag and not getattr(self, "_hide_ph", False):
            try:
                sig = self._static_sig()
                if getattr(self, "_pc", None) is None or self._pc_sig != sig:
                    dpr = self.devicePixelRatioF(); pm = QPixmap(int(self.width() * dpr), int(self.height() * dpr)); pm.setDevicePixelRatio(dpr)
                    self._hide_ph = True; self._dev = pm
                    try: self._paint_full(e)
                    finally: self._hide_ph = False; self._dev = None
                    self._pc = pm; self._pc_sig = sig
                p = QPainter(self); p.drawPixmap(0, 0, self._pc); p.setRenderHint(QPainter.Antialiasing); self._draw_playhead(p, self.height()); p.end()
                return
            except Exception:
                self._pc = None; self._hide_ph = False; self._dev = None
        else: self._pc = None
        self._paint_full(e)
    def _paint_full(self, e):
        self._paint_core(e)
        app = self.app
        if not app.proj: return
        self._draw_proxy_bars()
        p = QPainter(self._dev or self); p.setRenderHint(QPainter.Antialiasing)
        p.setClipRect(QRectF(self.HEAD, self.RULER, self.width() - self.HEAD, self.height() - self.RULER))
        lane = {tr["id"]: (ty, h) for tr, ty, h in self.lanes()}; multi = getattr(app, "multi", set())
        ca = getattr(app, "cursor_aura", None); copied_ids = getattr(app, "_copied_ids", set()) if (ca and ca.is_aura_active()) else set()
        yc = QColor(UI.get("tl_fx_copy_color", "#facc15"))
        for c in app.proj.clips:
            if c["track"] not in lane: continue
            if any(d.get("reverse") and d.get("cid") == c["id"] for d in self._fx_del): continue
            ty, h = lane[c["track"]]; r = QRectF(self.t2x(c["start"]), ty + 2, max(3.0, c["dur"] * self.pps), h - 4)
            if c.get("group"): p.fillRect(QRectF(r.left() + 3, r.bottom() - 4, max(0, r.width() - 6), 3), QColor("#f5a524"))
            if c["id"] in copied_ids:
                p.setBrush(Qt.NoBrush)
                for gw, ga in ((7.0, 50), (4.0, 110), (2.0, 235)):
                    yc.setAlpha(ga); p.setPen(QPen(yc, gw)); p.drawRoundedRect(r, float(UI["tl_radius"]), float(UI["tl_radius"]))
        p.end()
    def draw_clip(self, p, c, y, h, W):
        if c.get("kind") != "compound": return self._draw_clip_core(p, c, y, h, W)
        if any(d.get("reverse") and d.get("cid") == c["id"] for d in self._fx_del): return
        r = QRectF(self.t2x(c["start"]), y, max(2, c["dur"] * self.pps), h)
        if r.right() < self.HEAD or r.left() > W: return
        path = QPainterPath(); path.addRoundedRect(r.adjusted(.5, .5, -.5, -.5), 6, 6); p.fillPath(path, QColor("#1d4a52"))
        p.save(); p.setClipPath(path)
        subs = c.get("subtracks", []); n = max(1, len(subs)); off = c["start"] - c["inp"]
        wave_h = 16 if h >= 48 else 0
        for ch in c.get("children", []):
            i = next((k for k, st in enumerate(subs) if st["id"] == ch["track"]), 0)
            cx = self.t2x(ch["start"] + off); bh = (h - 20 - wave_h) / n
            p.fillRect(QRectF(cx, y + 18 + i * bh, ch["dur"] * self.pps, max(2, bh - 2)),
                       QColor("#2f7f8a") if ch["kind"] != "audio" else QColor("#2f6b4f"))
        if wave_h:
            band = QRectF(r.left(), r.bottom() - wave_h - 1, r.width(), wave_h); p.fillRect(band, QColor(0, 0, 0, 110)); self.draw_compound_wave(p, c, band, W)
        p.restore()
        p.setPen(QColor("#e8fbff")); f = QFont("Segoe UI"); f.setPixelSize(11); f.setBold(True); p.setFont(f)
        p.drawText(r.adjusted(8, 2, -4, 0), Qt.AlignLeft | Qt.AlignTop, c.get("name", "Compound clip"))
        sel = self.app.sel == c["id"]
        if sel: p.setPen(QPen(QColor("#ffffff"), 2)); p.setBrush(Qt.NoBrush); p.drawPath(path)
        self.draw_keys(p, c, r, sel, W)
    def contextMenuEvent(self, e):
        if not self.app.proj: return
        x, y = e.pos().x(), e.pos().y()
        if x < self.HEAD or y < self.RULER or self.in_mark_zone(x, y): return self._context_core(e)
        hit = self.hit_clip(x, y)
        if not hit:
            # empty part of a track: offer to close the gaps there (this track, or every track)
            lane = next(((tr, ty, h) for tr, ty, h in self.lanes() if ty <= y < ty + h), None)
            if not lane or y < self.RULER: return
            mm = QMenu(self)
            mm.addAction("Remove gaps in this track", lambda: self.app.close_gaps([lane[0]["id"]]))
            mm.addAction("Remove gaps in all tracks", self.app.close_gaps_all)
            mm.exec(e.globalPos()); return
        app = self.app; c = hit[0]
        if c["id"] not in getattr(app, "multi", set()): app.multi = _group_ids(app, c)
        app.sel = c["id"]; app.refresh_ui(); self.update()
        open_wheel(self, e.globalPos(), c)


class TimelinePanel(QFrame):
    """Bottom area: tabs Timeline | Nodes, and for the timeline a toolbar whose buttons say what they do."""
    def __init__(self, app):
        super().__init__(); self.setObjectName("Panel"); self.setMinimumSize(1, 1); self.app = app
        lay = QVBoxLayout(self); lay.setContentsMargins(8, 6, 8, 6); lay.setSpacing(4)
        head = QHBoxLayout(); head.setSpacing(8)
        self.tabs = Segmented([("Timeline", "t"), ("Nodes", "n"), ("Bone2D", "b")], "t"); self.tabs.setFixedSize(285, 30); self.tabs.changed.connect(self._mode); head.addWidget(self.tabs)
        # Patch 50: FX Library button
        from ..shared.widgets import tool
        _fx_lib_btn = tool("", "FX Library — manage & create custom effects", app.open_fx_library, icon="effects", isize=20)
        head.addWidget(_fx_lib_btn)
        self.tools = QWidget(); bar = QHBoxLayout(self.tools); bar.setContentsMargins(0, 0, 0, 0); bar.setSpacing(2)
        A = lambda n: getattr(app, n, None)   # a missing method just disables its button
        def add(txt, ic, tip, cb, kind="ghost", checkable=False, prio=0):
            b = Btn(txt, ic, kind, tip, cb, checkable, h=30); b.prio = prio       # prio: which buttons lose their word first when the window is narrow
            if cb is None and not checkable: b.setEnabled(False)
            bar.addWidget(b); return b
        def sep():
            f = QFrame(); f.setFixedSize(1, 20); f.setStyleSheet("background:#34343c;"); bar.addSpacing(5); bar.addWidget(f); bar.addSpacing(5)
        add("", "undo", "Undo (Ctrl+Z)", app.do_undo); add("", "redo", "Redo (Ctrl+Y)", app.do_redo); sep()
        add("Split", "split", "Cut the clip at the playhead (Ctrl+B)", app.split)
        add("", "trim_left", "Delete everything left of the playhead (Q)", A("trim_left")); add("", "trim_right", "Delete everything right of the playhead (W)", A("trim_right"))
        add("Duplicate", "duplicate", "Copy the clip right after itself", app.duplicate, prio=3); add("Delete", "delete", "Delete the clip (Del)", app.delete_sel, prio=3); sep()
        add("Text", "text", "Add a text clip at the playhead", app.add_text); self.rec_btn = add("Record", "mic", "Record your voice: click to start, click again to stop", app.toggle_record)
        add("Keyframe", "keyframe", "Add a keyframe at the playhead", app.key_all, prio=2)
        add("", "chevron_left", "Previous marker (Alt+Left)", lambda: app.goto_marker(-1)); add("Marker", "flag", "Add or remove a marker at the playhead (M)", app.add_marker, prio=2); add("", "chevron_right", "Next marker (Alt+Right)", lambda: app.goto_marker(1))
        self.mark_bar_btn = add("", "chevron_down", "Show or hide the mark bar", lambda: (app.timeline.toggle_mark_bar(), self.mark_bar_btn.setChecked(app.timeline.mark_bar_visible())), checkable=True, prio=2)
        sep()
        add("Tools", "browse", "Tool wheel: group, compound, sound, subtitle, marks and more", lambda: open_wheel(app.timeline, QCursor.pos(), app.sel_clip()), prio=2)
        self.track_btn = add("Track", "track_add", "Add a video or an audio track", self._track_menu, prio=1)
        bar.addStretch(); head.addWidget(self.tools); head.addStretch(1); self.tool_btns = self.tools.findChildren(Btn)
        # Enable toolbar mode: labels hidden unless hovered or active
        for b in self.tool_btns:
            b.bubble = True                      # hover = a small bubble with the name, pointing at the button
            if b.label and b.ic: b.setToolbarMode(True)
        self.snap_btn = Btn("Snap", "snap", "soft", "Clips click to the playhead and to each other", app.toggle_snap, True, 30); self.snap_btn.setChecked(app.snap_on); head.addWidget(self.snap_btn)
        self.zoomw = QWidget(); zl = QHBoxLayout(self.zoomw); zl.setContentsMargins(0, 0, 0, 0); zl.setSpacing(2)
        zl.addWidget(tool("", "Zoom out", lambda: app.timeline.set_zoom(app.timeline.pps / 1.25), icon="zoom_out", isize=20))
        self.zoom = Slider(0, 1000, 500, 500, 0, False); self.zoom.setFixedWidth(110); self.zoom.changed.connect(lambda v: app.timeline.set_zoom(2 * (1000 ** (v / 1000))) if not getattr(self, "_lock", False) else None); zl.addWidget(self.zoom)
        zl.addWidget(tool("", "Zoom in", lambda: app.timeline.set_zoom(app.timeline.pps * 1.25), icon="zoom_in", isize=20)); zl.addWidget(Btn("Fit", "zoom_fit", "ghost", "Show the whole project", lambda: app.timeline.zoom_fit(), h=30)); head.addWidget(self.zoomw)
        lay.addLayout(head)
        self.stack = FadeStack(); lay.addWidget(self.stack, 1); page = QWidget(); pl = QVBoxLayout(page); pl.setContentsMargins(0, 0, 0, 0)
        app.timeline = Timeline(app); g = QGridLayout(); g.setSpacing(0)
        g.addWidget(app.timeline, 0, 0); g.addWidget(app.timeline.vbar, 0, 1); g.addWidget(app.timeline.hbar, 1, 0)
        pl.addLayout(g, 1); self.stack.addWidget(page)
        from .node_editor import NodeDock
        app.nodes_page = NodeDock(app); self.stack.addWidget(app.nodes_page)
        # Patch 50: FX Node Editor overlay (opened on demand, not pre-created)
        app._fx_node_editor = None
    def _mode(self, v):
        if v == "b": self.tabs.setValue("n" if self.stack.currentIndex() == 1 else "t"); self.app.bone2d_menu(); return      # Bone2D is a page of its own, the tab only opens it
        self.show_nodes(v == "n")
    def _track_menu(self):
        m = QMenu(self); m.addAction("Add video track", lambda: self.app.add_track("video")); m.addAction("Add audio track", lambda: self.app.add_track("audio")); m.exec(self.track_btn.mapToGlobal(QPoint(0, self.track_btn.height())))
    def resizeEvent(self, e):
        # Toolbar-mode buttons already collapse to icon-only by default;
        # compact mode is only needed for buttons that don't have toolbar mode.
        super().resizeEvent(e)
        if not hasattr(self, "tool_btns"): return
        for b in self.tool_btns: b.setCompact(False)
    def show_nodes(self, on):
        """Switch the bottom area between the timeline and the node editor (the preview above stays visible)."""
        self.stack.setCurrentIndex(1 if on else 0); self.tools.setVisible(not on); self.zoomw.setVisible(not on); self.snap_btn.setVisible(not on); self.tabs.setValue("n" if on else "t")
        if on:
            sp = self.parentWidget()
            if isinstance(sp, QSplitter):
                sz = sp.sizes()
                if len(sz) == 2 and sz[1] < 340: tot = sum(sz); sp.setSizes([tot - 380, 380])
            self.app.nodes_page.setFocus()
