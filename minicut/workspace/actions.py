"""Editing workspace: undo / redo, selection, add / split / delete / group / compound / trim and the editor layout."""
from . import groupmod
from ..shared.deps import *
from ..shared.icons import *
from ..shared.core import *
from ..shared.core import _sel_clips
from ..render.fxkeys import cut_keys
from ..shared.compound import *
from ..shared.ui import *
from ..shared.widgets import *
from ..shared import marks as MK
from ..render.audio import mix_audio
from ..render.nodegraph import clone_clip_nodes, extract_clip_nodes, instantiate_clip_nodes
from .timeline import *
from .panels import *


def _toast(msg): QToolTip.showText(QCursor.pos(), msg)


def editor_only(fn):
    """Editor shortcuts do nothing while the node page is open."""
    def wrapper(self, *a, **k):
        if self.in_nodes(): return
        return fn(self, *a, **k)
    wrapper.__name__ = fn.__name__; return wrapper


from .timeline_ops import close_gaps as close_gaps_in


class WorkspaceMixin:
    """Editing workspace: layout, undo / redo, selection and clip editing commands."""
    def _build_editor(self):
        self._saved_sig = self._proj_sig() if self.proj else None      # auto save: the project as it was opened / created
        QTimer.singleShot(0, self.restore_layout)   # the splitters exist once the editor is built
        old=self.editor.layout()
        if old: QWidget().setLayout(old)
        root=QVBoxLayout(self.editor); root.setContentsMargins(10,8,10,10); root.setSpacing(8)
        top=QHBoxLayout(); top.setSpacing(2); logo=QLabel('MiniCut'); logo.setObjectName('Logo'); top.addWidget(logo); top.addSpacing(8); self.projlabel=QLabel(self.proj.name); self.projlabel.setObjectName('ProjTitle'); top.addWidget(self.projlabel); top.addStretch()
        icon_map = [("Projects", "Back to the project list", self.show_home, "home"), ("Save", "Save the project (Ctrl+S)", self.save_project, "save"),
                    ("Tasks", "Exports and other work in the background", self.show_tasks, "tasks"), ("Shortcuts", "Keyboard shortcuts", self.open_shortcuts, "keyboard"), ("Settings", "Settings", self.open_settings, "settings")]
        for label,tip,cb,ico in icon_map: top.addWidget(Btn(label, ico, "ghost", tip, cb, h=32))
        gm = Btn("Group modify", "group_modify", "soft", "Auto-on when >1 clip selected: changes apply to all selected clips", None, True, h=32); gm.setChecked(getattr(self, "group_on", False)); gm.toggled.connect(self.toggle_group_modify); top.addWidget(gm); self.gm_btn = gm
        top.addSpacing(8); top.addWidget(Btn("Export", "export", "accent", "Save the video to a file (Ctrl+E)", self.export_dialog, h=32))
        root.addLayout(top)
        # CapCut-inspired workspace: media / player / inspector above, timeline spans the full width below.
        workspace=SmoothSplitter(Qt.Horizontal); workspace.setChildrenCollapsible(False)
        self.media=MediaPanel(self); self.preview=PreviewPanel(self); self.inspector=Inspector(self)
        workspace.addWidget(self.media); workspace.addWidget(self.preview); workspace.addWidget(self.inspector)
        workspace.setSizes([300, 800, 350]); workspace.setStretchFactor(0, 0); workspace.setStretchFactor(1, 1); workspace.setStretchFactor(2, 0)
        self.timeline_panel=TimelinePanel(self)
        vertical=SmoothSplitter(Qt.Vertical); vertical.setChildrenCollapsible(False)
        vertical.addWidget(workspace); vertical.addWidget(self.timeline_panel)
        vertical.setSizes([560, 300]); vertical.setStretchFactor(0, 1); vertical.setStretchFactor(1, 0)
        root.addWidget(vertical,1)
        self.multi=set(); self.toast=Toast(self.editor); self.refresh_ui()
        try: self.preview.time.setStyleSheet("color:#22d3ee; font-family:Consolas; font-size:12px;")
        except Exception: pass
        if not getattr(self, "_extra_actions", False):      # extra editing shortcuts (group / compound / trim)
            self._extra_actions = True
            for seq, fn in (("Ctrl+G", self.group_sel), ("Ctrl+Shift+G", self.ungroup_sel), ("Alt+G", self.make_compound),
                            ("Alt+Shift+G", self.uncompound), ("Ctrl+X", self.cut_clip), ("Q", self.trim_left), ("W", self.trim_right)):
                act = QAction(self); act.setShortcut(QKeySequence(seq)); act.setShortcutContext(Qt.WindowShortcut); act.triggered.connect(fn); self.addAction(act)
        if hasattr(self, "nodes_page"): self.nodes_page.reload()
    def toggle_group_modify(self, on):
        self.group_on = bool(on); self._gm_base = None; groupmod.sync(self)
    def begin(self):
        auto_gm = len(getattr(self, "multi", set())) > 1 and self.sel in getattr(self, "multi", set())
        if getattr(self, "_auto_gm_last", None) != auto_gm:
            self._auto_gm_last = auto_gm
            self.group_on = auto_gm
            if getattr(self, "gm_btn", None) is not None:
                self.gm_btn.blockSignals(True); self.gm_btn.setChecked(auto_gm); self.gm_btn.blockSignals(False)
        groupmod.sync(self); return copy.deepcopy(self.proj.to_dict()) if self.proj else None
    def checkpoint(self,*args):
        if self.proj:
            state=self.begin()
            if not self._undo or self._undo[-1]!=state:self._undo.append(state)
            self._undo=self._undo[-100:]; self._redo.clear()
    def commit(self,before):
        auto_gm = len(getattr(self, "multi", set())) > 1 and self.sel in getattr(self, "multi", set())
        if getattr(self, "_auto_gm_last", None) != auto_gm:
            self._auto_gm_last = auto_gm
            self.group_on = auto_gm
            if getattr(self, "gm_btn", None) is not None:
                self.gm_btn.blockSignals(True); self.gm_btn.setChecked(auto_gm); self.gm_btn.blockSignals(False)
        groupmod.sync(self)
        if before is not None and self.proj and before!=self.proj.to_dict():
            self._undo.append(before); self._undo=self._undo[-100:]; self._redo.clear()
    def do_undo(self):
        if not self._undo or not self.proj:return
        before_ids = {c["id"] for c in self.proj.clips}
        self._redo.append(self.begin()); d=self._undo.pop(); self.proj=Project.from_dict(d); self.sel=None
        restored = [c for c in self.proj.clips if c["id"] not in before_ids]
        if restored and hasattr(self, "timeline") and hasattr(self.timeline, "fx_undo_rise"):
            self.timeline.fx_undo_rise(restored)
        self.on_changed()
    def do_redo(self):
        if not self._redo or not self.proj:return
        self._undo.append(self.begin()); d=self._redo.pop(); self.proj=Project.from_dict(d); self.sel=None; self.on_changed()
    def sel_clip(self):return next((c for c in self.proj.clips if c['id']==self.sel),None) if self.proj else None
    def select(self,cid):
        if cid and self._mprev is not None: self.exit_media_preview(clear_selection=True)
        if cid != self.sel: self.sel_keys = set()
        self.sel=cid; self.refresh_ui()
    def set_multi(self, ids, primary=None):
        """Select several clips at once (box selection). primary = clip shown in the inspector."""
        ids = set(ids); self.sel_keys = set()
        if not ids: self.sel = None; self.multi = set()
        else:
            if primary not in ids: primary = next((c["id"] for c in reversed(self.proj.clips) if c["id"] in ids), None)
            self.sel = primary; self.multi = ids
        self.refresh_ui()
    def delete_sel_keys(self):
        c = self.sel_clip(); keys = getattr(self, "sel_keys", set())
        if not (c and keys and getattr(self, "sel_keys_clip", None) == c["id"]): return False
        self.checkpoint()
        only = getattr(self, "sel_layer", None)          # one key picked out of a stack
        for name, pr in c["props"].items():
            if only and only != ("p", name): continue
            for k in [k for k in pr["k"] if round(k["t"], 3) in keys]: remove_key(c, name, k)
        for e in c.get("effects", []):
            for key, ks in list((e.get("keys") or {}).items()):
                if only and only != ("fx", e["id"], key): continue
                gone = [k for k in ks if round(k["t"], 3) in keys]
                if not gone: continue
                ks[:] = [k for k in ks if k not in gone]
                if not ks: e["p"][key] = gone[-1]["v"]; e["keys"].pop(key)
        self.sel_layer = None
        self.sel_keys = set(); self.on_changed(); return True
    def on_changed(self,insp=True):
        if not self.proj:return
        if hasattr(self,'nodes_page') and self.nodes_page._pid!=id(self.proj): self.nodes_page.reload()   # undo / redo / load replaced the project
        auto_gm = len(getattr(self, "multi", set())) > 1 and self.sel in getattr(self, "multi", set())
        if getattr(self, "_auto_gm_last", None) != auto_gm:
            self._auto_gm_last = auto_gm
            self.group_on = auto_gm
            if getattr(self, "gm_btn", None) is not None:
                self.gm_btn.blockSignals(True); self.gm_btn.setChecked(auto_gm); self.gm_btn.blockSignals(False)
        groupmod.sync(self); self.renderer.clear_preview_cache()
        if hasattr(self,'projlabel'):self.projlabel.setText(self.proj.name)
        if hasattr(self,'timeline'):self.timeline.update();self.timeline.update_scroll()
        if hasattr(self,'media'):self.media.reload()
        if insp and hasattr(self,'inspector'):self.inspector.refresh(full=True)
        self.request_render(); self.refresh_ui()
    def refresh_ui(self):
        if not self.proj: return
        auto_gm = len(getattr(self, "multi", set())) > 1 and self.sel in getattr(self, "multi", set())
        if getattr(self, "_auto_gm_last", None) != auto_gm:
            self._auto_gm_last = auto_gm
            self.group_on = auto_gm
            if getattr(self, "gm_btn", None) is not None:
                self.gm_btn.blockSignals(True); self.gm_btn.setChecked(auto_gm); self.gm_btn.blockSignals(False)
        groupmod.sync(self)
        if getattr(getattr(self, "inspector", None), "mask_panel", None) is not None: self.inspector.mask_panel.follow(self.t)
        if hasattr(self, "timeline"): self.timeline.update(); self.timeline.update_scroll()
        if hasattr(self, "preview"):
            mp = getattr(self, "_mprev", None)
            if mp is not None: self.preview.time.setText(fmt_time(mp["t"], mp["fps"]) + " / " + fmt_time(mp["dur"], mp["fps"]))
            else: self.preview.time.setText(fmt_time(self.t, self.proj.fps) + " / " + fmt_time(self.proj.duration(), self.proj.fps))
            want = "pause" if ((mp["playing"] if mp is not None else self.playing)) else "play"
            if getattr(self, "_play_icon", None) != want: self.preview.play_btn.setIcon(app_icon(want)); self._play_icon = want
        now = time.monotonic(); busy = self.playing or bool(getattr(getattr(self, "timeline", None), "drag", None))
        if hasattr(self, "inspector") and (not busy or now - getattr(self, "_insp_t", 0) > .12):
            self._insp_t = now; self.inspector.refresh()
        if hasattr(self, "timeline_panel"):
            tp = self.timeline_panel; tp.snap_btn.setChecked(self.snap_on); tp._lock = True
            if getattr(tp, "beat_btn", None) is not None and self.proj: tp.beat_btn.setChecked(bool(self.proj.beat_grid.get("on")))
            tp.zoom.setValue(max(0, min(1000, int(math.log(max(1, self.timeline.pps / 2), 1000) * 1000)))); tp._lock = False
    def sync_zoom_slider(self):self.refresh_ui()
    def toggle_snap(self):self.snap_on=not self.snap_on; self.settings['snap']=self.snap_on; self.settings.save(); self.refresh_ui()
    def import_dialog(self):
        paths,_=QFileDialog.getOpenFileNames(self,'Import media',self.settings['asset_folder'],'Media files (*'+ ' *'.join(sorted(VIDEO_EXT|IMAGE_EXT|GIF_EXT|AUDIO_EXT|BONE_EXT))+');;All files (*)')
        if paths:self.import_files(paths)
    def import_files(self,paths):self.add_files(paths,self.t,None,only_import=True)
    def add_files(self,paths,start=None,track=None,only_import=False):
        if not self.proj:return
        if not only_import and self._mprev is not None: self.exit_media_preview(clear_selection=True)
        self.checkpoint(); start=self.t if start is None else max(0,float(start)); added=[]
        for path in paths:
            path=os.path.abspath(path); k=kind_of(path)
            if not k or not os.path.isfile(path):continue
            kind,dur=probe(path)
            if not kind:continue
            if path not in self.proj.media:self.proj.media.append(path)
            if only_import:continue
            want='audio' if kind=='audio' else 'video'; tr=self.proj.track(track) if track else None
            if not tr or tr['kind']!=want or tr.get('locked'):
                tr=next((x for x in self.proj.tracks if x['kind']==want and not x.get('locked') and self.track_free(x['id'],start,start+dur)),None)
            # Never put a newly inserted clip over another clip on the same lane.
            if tr and not self.track_free(tr['id'],start,start+dur): tr=None
            if not tr:
                insert_at = self.proj.track_index(track) if track and self.proj.track(track) else None
                tr=self.proj.add_track(want, insert_at)
            c=make_clip(kind,path,tr['id'],start,dur,dur); self.proj.clips.append(c); added.append(c)
        if added:self.sel=added[-1]['id']
        if hasattr(self,'media'):self.media.reload()
        self.on_changed()
    def add_fxbox(self, typ, start=None, track=None):
        """An effect box: a clip on a video track with no picture; its effects change everything drawn on the tracks below it."""
        from ..render.effects import FX, new_effect
        if not self.proj or typ not in FX: return None
        self.checkpoint(); start = self.t if start is None else max(0.0, float(start))
        tr = self.proj.track(track) if track else None
        if not tr or tr['kind'] != 'video' or tr.get('locked'): tr = next((x for x in self.proj.tracks if x['kind'] == 'video' and not x.get('locked')), None) or self.proj.add_track('video')
        c = make_clip('fxbox', '', tr['id'], start, 5.0, 0.0, FX[typ]['title']); c['effects'] = [new_effect(typ)]
        self.place_free(c, tr['id']); self.proj.clips.append(c); self.sel = c['id']; self.multi = set(); self.on_changed(); return c
    @editor_only
    def add_text(self):
        if not self.proj:return
        self.checkpoint(); tr=next((x for x in self.proj.tracks if x['kind']=='video' and not x['locked']),None)
        if not tr:tr=self.proj.add_track('video')
        c=make_clip('text','',tr['id'],self.t,5); c['name']='Text'; self.place_free(c, tr['id']); self.proj.clips.append(c); self.sel=c['id']; self.on_changed()      # Patch 42: not on top of other clips
    def add_track(self,kind):self.checkpoint(); tr=self.proj.add_track(kind); self.on_changed(); return tr
    def track_free(self,tid,a,b,exclude=None):
        return not any(c['track']==tid and c['id']!=exclude and c['start']<b and c['start']+c['dur']>a for c in self.proj.clips)
    @editor_only
    def split(self):
        c=self.sel_clip()
        if not c or not c['start']+1e-4<self.t<c['start']+c['dur']-1e-4:return
        self.checkpoint(); cut=self.t-c['start']; right=copy.deepcopy(c); right['id']=new_id(); right['start']=self.t; right['inp']+=src_delta(c,cut); right['dur']-=cut; c['dur']=cut
        cut_keys(c, 0.0, cut); cut_keys(right, cut, cut + right['dur'])      # all keyframes follow the cut, nothing jumps
        right.pop('group',None)      # the new piece is its own clip: clicking or deleting it must never take the other piece along
        self.proj.clips.append(right); clone_clip_nodes(self.proj, c['id'], right['id']); self.multi=set()          # the new piece gets its own copy of the clip's nodes (nothing shared); a stale multi-selection (the old clip) was what made Delete remove both pieces
        self.sel = c['id'] if self.settings['after_split']=='original' else right['id']; self.on_changed()
    def delete_sel(self):
        if self.in_nodes(): self.nodes_page.delete_selected(); return
        if self.delete_sel_keys(): return
        if hasattr(self, "timeline") and getattr(self.timeline, "sel_marks", None):
            self.delete_sel_marks(); return
        cs = _sel_clips(self)
        if len(cs) > 1:      # several clips selected (Ctrl+click or box selection)
            if hasattr(self, "timeline") and hasattr(self.timeline, "fx_delete_split"): self.timeline.fx_delete_split(cs)
            ids = {c["id"] for c in cs}; self.checkpoint()
            self.proj.clips = [x for x in self.proj.clips if x["id"] not in ids]; self.sel = None; self.multi = set(); self.prune_tracks(); self.on_changed(); return
        c=self.sel_clip()
        if c:
            if hasattr(self, "timeline") and hasattr(self.timeline, "fx_delete_split"): self.timeline.fx_delete_split([c])
            self.checkpoint(); self.proj.clips=[x for x in self.proj.clips if x['id']!=c['id']]; self.sel=None; self.prune_tracks(); self.on_changed()
    def prune_tracks(self):
        """Patch 42: a layer that has no clip any more is removed, except the starting layers (the lowest video layer and the first
        audio layer) and locked ones. Called when you move or delete clips, so a layer you add yourself stays until you use it."""
        if not self.proj: return False
        tr = self.proj.tracks; used = {c["track"] for c in self.proj.clips}
        vids = [t for t in tr if t["kind"] == "video"]; auds = [t for t in tr if t["kind"] == "audio"]
        keep = {vids[-1]["id"]} if vids else set()
        if auds: keep.add(auds[0]["id"])
        gone = {t["id"] for t in tr if t["id"] not in used and t["id"] not in keep and not t.get("locked")}
        if gone: self.proj.tracks = [t for t in tr if t["id"] not in gone]
        return bool(gone)
    @editor_only
    def add_marker(self):
        """Put a mark on the ruler at the playhead (again at the same place: remove it). With 'Lock to beat' on, the mark lands on the beat."""
        if not self.proj: return
        self.checkpoint(); MK.toggle_mark(self.proj, self.t, self.proj.fps)
        if hasattr(self, "timeline"): self.timeline.update()
    def remove_marker(self, t):
        self.checkpoint(); MK.remove_mark(self.proj, t); self.timeline.update()
    def rename_marker(self, t):
        """Patch 44: give a mark a name (shown next to it on the ruler); an empty name removes it."""
        key = "%.3f" % t; txt, ok = QInputDialog.getText(self, "Mark", "Name of this mark:", text=self.proj.marker_names.get(key, ""))
        if not ok: return
        self.checkpoint()
        if txt.strip(): self.proj.marker_names[key] = txt.strip()
        else: self.proj.marker_names.pop(key, None)
        self.timeline.update()
    def clear_markers(self):
        if self.proj and self.proj.markers: self.checkpoint(); MK.clear_marks(self.proj); self.timeline.update()
    def goto_marker(self, direction):
        """Jump the playhead to the previous (-1) or next (+1) mark."""
        if not self.proj or not self.proj.markers: return
        target = MK.neighbour(self.proj, self.t, direction, 0.5 / max(1, self.proj.fps))
        if target is not None: self.seek(target)
    def toggle_beat_lock(self):
        """Patch 44: 'Lock to beat' - new and moved marks snap to the beat grid (set up by Auto mark, or the tempo in its dialog)."""
        if not self.proj: return
        self.checkpoint(); g = self.proj.beat_grid; self.proj.beat_grid = dict(g, on=not g["on"])
        if hasattr(self, "toast"): self.toast.show_msg("Lock to beat: %s  (%.1f BPM)" % ("ON" if self.proj.beat_grid["on"] else "off", g["bpm"]))
        self.refresh_ui()
        if hasattr(self, "timeline"): self.timeline.update()
    def mark_sources(self):
        """Sounds Auto mark can listen to: the selected clip, the whole timeline mix."""
        P = self.proj; out = []
        def mix(clips):
            def fn():
                p2 = copy.copy(P); p2.clips = list(clips); t1 = max([c["start"] + c["dur"] for c in clips] + [0.1]); t0 = min([c["start"] for c in clips] + [t1])
                return mix_audio(p2, t0, t1, SR, True), SR, t0
            return fn
        c = self.sel_clip()
        if c is not None and c["kind"] in ("video", "audio", "compound"): out.append(("Selected clip: " + c["name"], mix([c])))
        aud = [x for x in P.clips if x["kind"] in ("video", "audio", "compound")]
        if aud: out.append(("Whole timeline (all sound)", mix(aud)))
        return out
    @editor_only
    def auto_mark(self):
        """Patch 44: Auto mark - the marks come from the sound (beats or hits), coloured by the sound, optionally locked to the beat."""
        if not self.proj: return
        src = self.mark_sources()
        if not src: self.toast.show_msg("Put a video or an audio clip on the timeline first"); return
        from ..shared.marks_ui import AutoMarkDialog
        d = AutoMarkDialog(self, self.proj, src, self.proj.fps)
        if not d.exec() or not d.result_found: return
        self.checkpoint(); MK.apply_found(self.proj, d.result_found, d.replace); self.proj.beat_grid = d.result_grid
        self.toast.show_msg("%d marks added" % len(d.result_found)); self.timeline.update()
    def delete_sel_marks(self):
        if not self.proj or not hasattr(self, "timeline") or not self.timeline.sel_marks: return
        self.checkpoint()
        for mk in list(self.timeline.sel_marks): MK.remove_mark(self.proj, mk)
        self.timeline.sel_marks.clear(); self.timeline.update()
    def mark_hooks(self):
        tl = getattr(self, "timeline", None)
        return {"checkpoint": self.checkpoint, "changed": lambda: self.timeline.update(), "add": self.add_marker, "rename": self.rename_marker, "auto": self.auto_mark, "grid_toggle": self.toggle_beat_lock,
                "sel_marks": getattr(tl, "sel_marks", set()), "delete_sel_marks": self.delete_sel_marks,
                "mark_bar_visible": tl.mark_bar_visible if tl else (lambda: False),
                "toggle_mark_bar": tl.toggle_mark_bar if tl else None}
    def place_free(self, c, want_track=None):
        """Put clip c on a track where it does not cover another clip: its own track when that is free at that time,
        else the nearest free track of the same kind, else a NEW track (above a video track, below an audio track)."""
        kind = "audio" if c["kind"] == "audio" else "video"; a, b = c["start"], c["start"] + c["dur"]
        tid = want_track or c["track"]; tr = self.proj.track(tid)
        if tr is not None and (tr["kind"] != kind or tr.get("locked")): tr = None
        if tr is not None and self.track_free(tr["id"], a, b, c.get("id")): c["track"] = tr["id"]; return c
        ref = self.proj.track_index(tid) if self.proj.track(tid) else 0
        free = [x for x in self.proj.tracks if x["kind"] == kind and not x.get("locked") and self.track_free(x["id"], a, b, c.get("id"))]
        if free: c["track"] = min(free, key=lambda x: abs(self.proj.track_index(x["id"]) - ref))["id"]; return c
        idx = self.proj.track_index(tid) if self.proj.track(tid) else None
        new = self.proj.add_track(kind, idx if kind == "video" else (idx + 1 if idx is not None else None)); c["track"] = new["id"]; return c
    def duplicate(self):
        if self.in_nodes(): self.nodes_page.scene.duplicate_selected(); return
        if getattr(self, "sel_keys", None) and getattr(self, "sel_keys_clip", None) == self.sel:
            if self.duplicate_sel_keys(): return
        c=self.sel_clip()
        if c:
            self.checkpoint(); n=copy.deepcopy(c); n['id']=new_id(); n['start']+=n['dur']; n.pop('group',None); self.place_free(n, c['track']); self.proj.clips.append(n); clone_clip_nodes(self.proj, c['id'], n['id']); self.sel=n['id']; self.multi=set(); self.on_changed()
    def _fx_orb_copy(self, clips=None):
        try:
            from ..shared.theme import UI
            if not UI.get("tl_fx_on", True) or not getattr(self, "cursor_aura", None): return
            cs = clips if isinstance(clips, (list, tuple)) else ([clips] if clips else [])
            pts, rects = [], []
            for c in cs:
                pts.append(self.timeline.clip_global_center(c) if (c and hasattr(self, "timeline") and hasattr(self.timeline, "clip_global_center")) else QCursor.pos())
                rects.append(self.timeline.clip_global_rect(c) if (c and hasattr(self, "timeline") and hasattr(self.timeline, "clip_global_rect")) else None)
            if not pts: pts = [QCursor.pos()]; rects = [None]
            def _clr():
                self._copied_ids = set()
                if hasattr(self, "timeline"): self.timeline.update()
            self.cursor_aura.start_copy_cut(pts, UI.get("tl_fx_copy_color", "#facc15"), UI.get("tl_fx_style", "glow"), min(0.45, float(UI.get("tl_fx_dur", 0.35))), 10.0, src_rects=rects, on_expire=_clr)
        except Exception: pass
    def _fx_orb_paste(self, clips=None):
        try:
            from ..shared.theme import UI
            self._copied_ids = set()
            if hasattr(self, "timeline"): self.timeline.update()
            if not getattr(self, "cursor_aura", None): return
            if not UI.get("tl_fx_on", True): self.cursor_aura.clear_aura(); return
            cs = clips if isinstance(clips, (list, tuple)) else ([clips] if clips else [])
            pts = [self.timeline.clip_global_center(c) if (c and hasattr(self, "timeline") and hasattr(self.timeline, "clip_global_center")) else QCursor.pos() for c in cs]
            if not pts: pts = [QCursor.pos()]
            self.cursor_aura.trigger_paste(pts, UI.get("tl_fx_copy_color", "#facc15"), UI.get("tl_fx_style", "glow"), min(0.4, float(UI.get("tl_fx_dur", 0.35))))
        except Exception: pass
    def copy_clip(self):
        if self.in_nodes(): self.nodes_page.scene.copy_selected(); return          # Ctrl+C inside the node editor copies the selected nodes
        if getattr(self, "sel_keys", None) and getattr(self, "sel_keys_clip", None) == self.sel:
            if self.copy_sel_keys(): self._fx_orb_copy(self.sel_clip()); return
        cs = _sel_clips(self)
        if not cs:
            c = self.sel_clip()
            if c: cs = [c]
        if cs:
            self._clip_copy = copy.deepcopy(cs[0])
            self._clip_copies = [copy.deepcopy(x) for x in cs]
            self._clip_copy_nodes = extract_clip_nodes(self.proj.graph, cs[0]['id']) if self.proj else None
            self._clip_copy_nodes_list = [extract_clip_nodes(self.proj.graph, x['id']) if self.proj else None for x in cs]
            self._copied_ids = {x['id'] for x in cs}
            self._last_copy_kind = "clip"
            self._fx_orb_copy(cs)
            if hasattr(self, "timeline"): self.timeline.update()
    def cut_clip(self):
        if self.in_nodes(): self.nodes_page.scene.copy_selected(); self.nodes_page.delete_selected(); return
        cs = _sel_clips(self)
        if not cs and self.sel_clip(): cs = [self.sel_clip()]
        if not cs: return
        self.copy_clip()
        self.delete_sel()
    def paste_clip(self):
        if self.in_nodes(): self.nodes_page.paste_nodes(); return                  # Ctrl+V inside the node editor pastes nodes
        if getattr(self, "_last_copy_kind", None) == "keys" and getattr(self, "_key_copy", None) and self.sel_clip():
            if self.paste_sel_keys(): self._fx_orb_paste(self.sel_clip()); return
        copies = getattr(self, "_clip_copies", None) or ([self._clip_copy] if self._clip_copy else [])
        nodes_list = getattr(self, "_clip_copy_nodes_list", None) or [getattr(self, "_clip_copy_nodes", None)] * len(copies)
        if copies and self.proj:
            self.checkpoint()
            t0 = min(x["start"] for x in copies)
            pasted = []
            for idx, src in enumerate(copies):
                c = copy.deepcopy(src); c['id'] = new_id(); c['start'] = self.t + (src['start'] - t0); c.pop('group', None)
                nd = nodes_list[idx] if idx < len(nodes_list) else None
                instantiate_clip_nodes(self.proj.graph, nd, c['id'])      # its own nodes, not shared with the source clip
                self.place_free(c, src.get('track')); self.proj.clips.append(c); pasted.append(c)
            self.sel = pasted[-1]['id']; self.multi = {x['id'] for x in pasted} if len(pasted) > 1 else set()
            self.on_changed(); self._fx_orb_paste(pasted)
    def copy_sel_keys(self):
        c = self.sel_clip()
        if not c: return False
        keys = getattr(self, "sel_keys", set()) if getattr(self, "sel_keys_clip", None) == c["id"] else set()
        only = getattr(self, "sel_layer", None) if keys else None
        props = {}; fxs = []; ts = []
        for name, pr in c["props"].items():
            if only and only != ("p", name): continue
            sel = [copy.deepcopy(k) for k in pr["k"] if (not keys or round(k["t"], 3) in keys)]
            if sel:
                props[name] = sel; ts.extend(k["t"] for k in sel)
        for e in c.get("effects", []):
            for key, ks in (e.get("keys") or {}).items():
                if only and only != ("fx", e["id"], key): continue
                sel = [copy.deepcopy(k) for k in ks if (not keys or round(k["t"], 3) in keys)]
                if sel:
                    fxs.append((e["type"], key, sel)); ts.extend(k["t"] for k in sel)
        if not ts: return False
        self._key_copy = {"t0": min(ts), "t1": max(ts), "props": props, "fx": fxs}
        self._last_copy_kind = "keys"
        return True
    def paste_sel_keys(self, at_t=None):
        c = self.sel_clip(); kc = getattr(self, "_key_copy", None)
        if not c or not kc: return False
        self.checkpoint()
        lt = max(0.0, (self.t if at_t is None else at_t) - c["start"])
        dt = lt - kc["t0"]
        pasted_ts = set()
        for name, sel in kc.get("props", {}).items():
            if name not in c["props"]: continue
            pr = c["props"][name]
            for k in sel:
                nk = copy.deepcopy(k); nk["t"] = max(0.0, round(k["t"] + dt, 4))
                ex = key_at(c, name, nk["t"])
                if ex: ex["v"] = nk["v"]; ex["e"] = nk["e"]
                else: pr["k"].append(nk)
                pasted_ts.add(round(nk["t"], 3))
            pr["k"].sort(key=lambda x: x["t"])
        for fx_type, key, sel in kc.get("fx", []):
            tgt_fx = next((e for e in c.get("effects", []) if e.get("type") == fx_type), None)
            if tgt_fx is None: continue
            ks = tgt_fx.setdefault("keys", {}).setdefault(key, [])
            for k in sel:
                nk = copy.deepcopy(k); nk["t"] = max(0.0, round(k["t"] + dt, 4))
                ex = next((x for x in ks if abs(x["t"] - nk["t"]) < 1 / 60), None)
                if ex: ex["v"] = nk["v"]; ex["e"] = nk["e"]
                else: ks.append(nk)
                pasted_ts.add(round(nk["t"], 3))
            ks.sort(key=lambda x: x["t"])
        if pasted_ts:
            self.sel_keys = pasted_ts; self.sel_keys_clip = c["id"]
        self.on_changed(); return bool(pasted_ts)
    def duplicate_sel_keys(self):
        if not self.copy_sel_keys(): return False
        kc = self._key_copy; c = self.sel_clip()
        span = max(0.25, (kc["t1"] - kc["t0"]) + 1.0 / max(1, self.proj.fps))
        return self.paste_sel_keys(at_t=c["start"] + kc["t0"] + span)
    def reverse_sel_keys(self):
        c = self.sel_clip()
        if not c: return False
        keys = getattr(self, "sel_keys", set()) if getattr(self, "sel_keys_clip", None) == c["id"] else set()
        only = getattr(self, "sel_layer", None) if keys else None
        changed = False
        def _rev_list(lst):
            nonlocal changed
            sub = [k for k in lst if (not keys or round(k["t"], 3) in keys)]
            if len(sub) < 2: return
            if not changed: self.checkpoint(); changed = True
            vals = [k["v"] for k in sub][::-1]
            eases = [reverse_curve(k.get("e", [0, 0, 1, 1])) for k in sub[:-1]][::-1]
            for idx, k in enumerate(sub):
                k["v"] = vals[idx]
                if idx < len(eases): k["e"] = eases[idx]
        for name, pr in c["props"].items():
            if only and only != ("p", name): continue
            _rev_list(pr["k"])
        for e in c.get("effects", []):
            for key, ks in (e.get("keys") or {}).items():
                if only and only != ("fx", e["id"], key): continue
                _rev_list(ks)
        if changed: self.on_changed()
        return changed
    def replace_media(self):
        c=self.sel_clip()
        if not c or c.get("kind") == "text": return
        filters='Media files ('+' '.join('*'+e for e in sorted(VIDEO_EXT|IMAGE_EXT|GIF_EXT|AUDIO_EXT))+')'
        path,_=QFileDialog.getOpenFileName(self,'Replace media',os.path.dirname(c.get('path','')) or self.settings['asset_folder'],filters+';;All files (*)')
        if not path:return
        k,dur=probe(path)
        if not k:return
        if (k=='audio') != (c.get('kind')=='audio'):
            QMessageBox.information(self,'Replace media','Please choose media of the same track type (visual or audio).'); return
        self.checkpoint(); old_path=c.get('path',''); c['path']=os.path.abspath(path); c['name']=os.path.basename(path); c['src_dur']=dur
        if k in ('video','audio') and c.get('inp',0)+c.get('dur',0)>dur: c['dur']=max(1/max(1,self.proj.fps),dur-c.get('inp',0))
        if path not in self.proj.media:self.proj.media.append(os.path.abspath(path))
        self.pool.src.pop(old_path,None); self.renderer.clear_preview_cache(); self.on_changed()
    def _extract_compound_audio(self, c):
        """Mix everything inside a compound clip (nested compounds, muted sub-tracks and volumes included) to one wav
        file and put it on an audio track under the compound, like extracting the audio of a video."""
        from ..shared.tasks import TASKS
        from ..render.audio import mix_audio
        folder=os.path.join(APP_DIR,'extracted_audio'); os.makedirs(folder,exist_ok=True)
        out=os.path.join(folder, safe_name(c.get('name') or 'Compound')+'_'+c['id']+'_audio.wav')
        shim=copy.copy(self.proj); shim.clips=[copy.deepcopy(c)]; t0=c['start']; t1=c['start']+c['dur']; step=10.0
        task=TASKS.start('audio','Extract audio  '+(c.get('name') or 'Compound')); task.total=max(1,int(math.ceil((t1-t0)/step))); task.cancel_fn=lambda: None
        QApplication.setOverrideCursor(Qt.WaitCursor); peak=0.0; ok=False
        try:
            with wave.open(out,'wb') as wf:
                wf.setnchannels(2); wf.setsampwidth(2); wf.setframerate(SR); t=t0
                while t<t1-1e-9:
                    if getattr(task,'cancelled',False): raise RuntimeError('cancelled')
                    e=min(t1,t+step); d=mix_audio(shim,t,e,wait=True)
                    if d.size: peak=max(peak,float(np.abs(d).max()))
                    wf.writeframes((np.clip(d,-1,1)*32767).astype('<i2').tobytes()); t=e; task.done+=1; QApplication.processEvents()
            ok=True
        except Exception as ex:
            if str(ex)!='cancelled': QMessageBox.warning(self,'Extract audio failed',str(ex))
        finally:
            QApplication.restoreOverrideCursor(); task.finish()
        if not ok or getattr(task,'cancelled',False):
            try: os.remove(out)
            except OSError: pass
            return
        if peak<=1e-4:
            try: os.remove(out)
            except OSError: pass
            _toast('ไม่มีเสียงใน Compound clip นี้'); return
        dur=ffprobe_dur(out) or c['dur']
        self.checkpoint(); tr=next((x for x in self.proj.tracks if x['kind']=='audio' and not x.get('locked') and self.track_free(x['id'],c['start'],c['start']+c['dur'])),None)
        if not tr:tr=self.proj.add_track('audio')
        ac=make_clip('audio',out,tr['id'],c['start'],min(c['dur'],dur),dur); ac['name']=os.path.basename(out)
        self.proj.clips.append(ac); self.proj.media.append(out) if out not in self.proj.media else None
        self.sel=ac['id']; self.multi=set(); self.on_changed()
    def extract_audio(self):
        c=self.sel_clip()
        if c and c.get('kind')=='compound': return self._extract_compound_audio(c)
        if not c or c.get('kind')!='video' or not c.get('path'):return
        folder=os.path.join(APP_DIR,'extracted_audio'); os.makedirs(folder,exist_ok=True)
        out=os.path.join(folder, safe_name(os.path.splitext(os.path.basename(c['path']))[0]+'_audio')+'.wav')
        if not os.path.isfile(out):
            try:
                proc=subprocess.run([FFMPEG,'-y','-v','error','-i',c['path'],'-vn','-ac','2','-ar',str(SR),out],capture_output=True,creationflags=NOWIN)
                if proc.returncode!=0: raise RuntimeError(proc.stderr.decode('utf-8','ignore') if isinstance(proc.stderr,bytes) else str(proc.stderr))
            except Exception as ex:
                QMessageBox.warning(self,'Extract audio failed',str(ex)); return
        self.checkpoint(); tr=next((x for x in self.proj.tracks if x['kind']=='audio' and not x.get('locked') and self.track_free(x['id'],c['start'],c['start']+c['dur'])),None)
        if not tr:tr=self.proj.add_track('audio')
        ac=make_clip('audio',out,tr['id'],c['start'],min(c['dur'],ffprobe_dur(out) or c['dur']),ffprobe_dur(out) or c['dur'])
        ac['inp']=c.get('inp',0); ac['name']=os.path.basename(out); self.proj.clips.append(ac); self.proj.media.append(out) if out not in self.proj.media else None
        self.sel=ac['id']; self.on_changed()
    @editor_only
    def auto_dead_air(self):
        """Cut the parts of the selected clip where nobody is speaking (preview window first)."""
        c = self.sel_clip()
        if not c or c.get("kind") not in ("video", "audio") or not c.get("path"): _toast("เลือกคลิปวิดีโอหรือเสียงก่อน"); return
        if (self.proj.track(c["track"]) or {}).get("locked"): _toast("แทร็กนี้ถูกล็อกอยู่"); return
        from .deadair_dialog import DeadAirDialog
        from ..render import deadair
        if self.playing: self.toggle_play()
        d = DeadAirDialog(self, c)
        if not d.exec(): return
        keep = deadair.local_keep(c, d.segments, self.proj.fps); before = self.begin()
        ids = deadair.cut_clip(self.proj, c["id"], keep)
        if not ids: _toast("ไม่มีช่วงให้ตัด"); return
        self.commit(before); self.sel = ids[0]; self.multi = set(); self.on_changed()
    @editor_only
    def auto_subtitle(self):
        """Speech to text on the selected clip; the checked lines become text clips on their own new track."""
        c = self.sel_clip()
        if not c or c.get("kind") not in ("video", "audio") or not c.get("path"): _toast("เลือกคลิปวิดีโอหรือเสียงก่อน"); return
        from .subtitle_dialog import SubtitleDialog
        from ..render import subtemplate
        if self.playing: self.toggle_play()
        d = SubtitleDialog(self, c)
        if not d.exec(): return
        fps = self.proj.fps; before = self.begin(); tr = self.proj.add_track("video"); tr["name"] = "Subtitles"; made = []
        for a, b, text in d.rows():
            start = round((c["start"] + a) * fps) / fps; end = round((c["start"] + b) * fps) / fps
            if end - start < 1.0 / fps - 1e-6: continue
            t = make_clip("text", "", tr["id"], start, end - start); t["text"] = text; t["name"] = text[:24]
            subtemplate.apply(t, d.template, self.proj.w, self.proj.h); made.append(t)
        if not made: self.proj.tracks.remove(tr); return
        self.proj.clips.extend(made); self.commit(before); self.sel = made[0]["id"]; self.multi = set(); self.on_changed()
    @editor_only
    def subtitle_templates(self):
        from .subtitle_dialog import TemplateDialog
        if self.playing: self.toggle_play()
        TemplateDialog(self).exec()
    def key_all(self):
        c=self.sel_clip()
        if not c:return
        self.checkpoint(); lt=self.t-c['start']
        for k in ('x','y','sx','sy','rot','opacity','volume'):add_key(c,k,lt)
        self.on_changed()
    def rename_track(self,tr):
        name,ok=QInputDialog.getText(self,'Rename track','Track name:',text=tr['name'])
        if ok and name.strip():self.checkpoint();tr['name']=name.strip();self.on_changed()
    def delete_track(self,tr):
        if len([x for x in self.proj.tracks if x['kind']==tr['kind']])<=1:QMessageBox.information(self,'Track','Keep at least one track of each type.');return
        self.checkpoint();self.proj.tracks=[x for x in self.proj.tracks if x['id']!=tr['id']];self.proj.clips=[c for c in self.proj.clips if c['track']!=tr['id']];self.on_changed()
    def trim_left(self):
        c = self.sel_clip()
        if not c or not c["start"] + 1e-4 < self.t < c["start"] + c["dur"] - 1e-4: return
        self.checkpoint(); cut = self.t - c["start"]; c["start"] = self.t; c["dur"] -= cut
        if c["kind"] not in ("image", "text"): c["inp"] += src_delta(c, cut)
        cut_keys(c, cut, cut + c["dur"]); self.on_changed()
    def trim_right(self):
        c = self.sel_clip()
        if not c or not c["start"] + 1e-4 < self.t < c["start"] + c["dur"] - 1e-4: return
        self.checkpoint(); cut = self.t - c["start"]; c["dur"] = cut
        cut_keys(c, 0.0, cut); self.on_changed()
    def group_sel(self):
        cs = _sel_clips(self)
        if len(cs) < 2: _toast("Ctrl+คลิกเลือกอย่างน้อย 2 คลิปก่อน"); return
        self.checkpoint(); g = new_id()
        for c in cs: c["group"] = g
        self.on_changed()
    def ungroup_sel(self):
        gids = {c.get("group") for c in _sel_clips(self) if c.get("group")}
        if not gids: return
        self.checkpoint()
        for c in self.proj.clips:
            if c.get("group") in gids: c.pop("group", None)
        self.on_changed()
    def close_gaps(self, track_ids):
        """Remove the empty space between the clips of the given tracks (each track on its own). The first clip of a
        track stays where it is; the others move left to follow the clip before them. Locked tracks are skipped."""
        if not self.proj: return
        ids = [t for t in track_ids if not (self.proj.track(t) or {}).get("locked")]
        if not ids: return
        before = self.begin(); moved = close_gaps_in(self.proj.clips, ids, self.proj.fps)
        if not moved: return
        self.commit(before); self.on_changed()
    def close_gaps_all(self):
        """Remove the gaps in every (unlocked) track at once."""
        if self.proj: self.close_gaps([t["id"] for t in self.proj.tracks])
    def make_compound(self):
        cs = _sel_clips(self)
        if len(cs) < 2: _toast("Ctrl+คลิกเลือกอย่างน้อย 2 คลิปก่อน"); return
        used = [tr for tr in self.proj.tracks if any(c["track"] == tr["id"] for c in cs)]
        vts = [tr for tr in used if tr["kind"] == "video"]
        if not vts: _toast("ต้องมีคลิปภาพ/วิดีโออย่างน้อย 1 คลิป"); return
        self.checkpoint()
        t0 = min(c["start"] for c in cs); t1 = max(c["start"] + c["dur"] for c in cs)
        children = []
        for c in cs:
            ch = copy.deepcopy(c); ch["start"] -= t0; ch.pop("group", None); children.append(ch)
        ids = {c["id"] for c in cs}; self.proj.clips = [c for c in self.proj.clips if c["id"] not in ids]
        host = vts[0]
        if not self.track_free(host["id"], t0, t1):
            host = self.proj.add_track("video", self.proj.track_index(host["id"]))
        comp = make_clip("compound", "compound://" + new_id(), host["id"], t0, t1 - t0, src_dur=0.0, name="Compound clip")
        comp.update(children=children, subtracks=copy.deepcopy(used), cw=self.proj.w, chh=self.proj.h, cfps=self.proj.fps)
        self.proj.clips.append(comp); self.sel = comp["id"]; self.multi = set(); self.on_changed()
    def uncompound(self):
        c = self.sel_clip()
        if not c or c.get("kind") != "compound": return
        self.checkpoint(); idx = self.proj.track_index(c["track"]); tmap = {}
        for i, st in enumerate(c.get("subtracks", [])):
            nt = self.proj.add_track(st["kind"], idx + i if st["kind"] == "video" else None)
            nt["name"] = st["name"]; tmap[st["id"]] = nt["id"]
        a, b = c["start"], c["start"] + c["dur"]; off = c["start"] - c["inp"]
        for ch in c.get("children", []):
            ch = compound_view(c, ch)          # Patch 53: with a speed on the compound the clips come out already faster / slower
            s = ch["start"] + off; e = s + ch["dur"]; s2, e2 = max(s, a), min(e, b)
            if e2 <= s2: continue
            n = copy.deepcopy(ch); n["id"] = new_id(); n["track"] = tmap.get(ch["track"], c["track"])
            n["start"] = s2; n["dur"] = e2 - s2
            if n["kind"] not in ("image", "text"): n["inp"] = ch["inp"] + src_delta(ch, s2 - s)
            if s2 > s or e2 < e - 1e-9: cut_keys(n, s2 - s, e2 - s)
            self.proj.clips.append(n)
        self.proj.clips = [x for x in self.proj.clips if x["id"] != c["id"]]; self.sel = None; self.on_changed()
    def _sel_clips(self): return _sel_clips(self)
