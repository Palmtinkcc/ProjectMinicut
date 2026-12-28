"""MiniCut main window and application entry point."""
from .shared.deps import *
from .shared.theme import *
from .shared.core import *
from .shared.appearance import *
from .render.media import *
from .render.audio import *
from .render.renderer import *
from .render.preview import *
from .render.export import *
from .render.recorder import *
from .workspace.progress_ring import install_progress
from .render.perf import apply_perf
from .render.gpu import install_surface as install_gpu_surface
from .shared.dialogs import *
from .project.create import *
from .workspace.node_editor import *
from .workspace.actions import *
from .project.autosave import *
from .workspace.media_preview import *
from .workspace.record_live import *
from .workspace.bone2d_ui import Bone2DMixin


class MainWindow(Bone2DMixin, AutosaveMixin, MediaPreviewMixin, RecordMixin, ProjectMixin, WorkspaceMixin, PlaybackMixin, NodesMixin, QMainWindow):
    """Main window: owns the project, the renderer and the pages (home / workspace / node editor)."""
    def _init_gl(self):
        try:
            from .render import bone2d_gl
            bone2d_gl.init()
        except Exception: pass
    def __init__(self):
        super().__init__(); self.setWindowTitle('MiniCut'); self.resize(1440,900); self.setMinimumSize(900,600)
        self.settings=Settings(); CFG['frame_cache']=self.settings['frame_cache']; CFG['hw_decode']=self.settings['hw_decode']; CFG['bake']=self.settings['bake']; CFG['fx_adapt']=self.settings['fx_adapt']; CFG['export_preset']=self.settings['export_preset']; CFG['show_build_preview']=self.settings['show_build_preview']; CFG['render_threads']=int(self.settings['render_threads']); CFG['bake_max_gb']=self.settings['bake_max_gb']; CFG['encode_hw']=self.settings['encode_hw']; CFG['proxy_height']=self.settings['proxy_height']; CFG['proxy_quality']=self.settings['proxy_quality']; CFG['proxy_budget_gb']=self.settings['proxy_budget_gb']; self.proj=None; self.t=0.0; self.sel=None; self.snap_on=self.settings['snap']; self.playing=False; self._mprev=None; self._undo=[]; self._redo=[]; self._last_state=None; self._clip_copy=None
        self.cursor_aura = None
        try:
            from .shared.bibata_cursor import CursorAuraOverlay, install_bibata_cursor
            if QApplication.instance(): install_bibata_cursor(QApplication.instance())
            self.cursor_aura = CursorAuraOverlay()
        except Exception: pass
        self.thumbs=ThumbStore(); self.pool=MediaPool(use_proxy=self.settings['proxy_preview']); self.renderer=Renderer(self.pool); self.audio=AudioPlayer(); self.timer=QTimer(self); self.timer.setInterval(self.frame_ms()); self.timer.timeout.connect(self.tick); self._last_tick=time.monotonic(); self.audio_seek_timer=QTimer(self); self.audio_seek_timer.setSingleShot(True); self.audio_seek_timer.setInterval(60); self.audio_seek_timer.timeout.connect(self._restart_audio_after_seek); QTimer.singleShot(400, self._init_gl)
        EXPORTS.max_parallel=int(self.settings['export_parallel']); EXPORTS.job_finished.connect(self._on_export_finished)
        from .shared.ui import FadeStack; self.stack=FadeStack(); self.setCentralWidget(self.stack); self.home=QWidget(); self.stack.addWidget(self.home); self._build_home(); self.home_toast=Toast(self.home); self.toast=self.home_toast; self.editor=QWidget(); self.stack.addWidget(self.editor); self.apply_shortcuts(); self.show_home(); self.autosave_apply()
    @staticmethod
    def _screen_hz():
        """Return the primary monitor's refresh rate (Hz), clamped 30–360."""
        try:
            hz = QApplication.primaryScreen().refreshRate()
            if hz and hz > 0: return max(30, min(360, int(hz)))
        except Exception: pass
        return 60

    def frame_ms(self):
        fps = int(self.settings['preview_fps'])
        # Cap the preview tick to the monitor's refresh rate so we never
        # schedule more repaints than the display can show.
        fps = min(fps, self._screen_hz())
        return max(1, int(round(1000 / max(1, fps))))
    def apply_preview_fps(self): self.timer.setInterval(self.frame_ms())
    def open_settings(self):
        d=SettingsDialog(self); before=(self.settings['proxy_preview'], self.settings['proxy_height'], self.settings['proxy_quality'])
        if d.exec():
            self.apply_preview_fps(); apply_perf(self.settings, self.renderer); self.autosave_apply()
            now = (self.settings['proxy_preview'], self.settings['proxy_height'], self.settings['proxy_quality'])
            CFG['proxy_height'] = self.settings['proxy_height']; CFG['proxy_quality'] = self.settings['proxy_quality']
            if now != before or self.pool.use_proxy != self.settings['proxy_preview']:
                with self.renderer._src_lock: self.pool.use_proxy = self.settings['proxy_preview']; self.pool.reset()
                self.renderer.clear_preview_cache()
            if self.proj:self.request_render()
    def open_shortcuts(self): ShortcutDialog(self).exec()
    def export_dialog(self):
        if self.proj:ExportDialog(self).exec()
    def show_tasks(self):
        """The tasks window: every export (cancel each one on its own), proxies and other background work."""
        from .workspace.progress_ring import TasksDialog
        d = getattr(self, "_tasks_dlg", None)
        try: alive = d is not None and d.isVisible()
        except RuntimeError: alive = False
        if alive: d.raise_(); d.activateWindow(); return
        d = TasksDialog(self); self._tasks_dlg = d; d.show()
    def _on_export_finished(self, w):
        name = os.path.basename(w.out)
        if w.state == "done": self.toast.show_msg("Exported: " + name, 3000) if hasattr(self, "toast") else None
        elif w.state == "cancelled": self.toast.show_msg("Export cancelled: " + name, 2200) if hasattr(self, "toast") else None
        else: QMessageBox.warning(self, "Export failed", name + "\n\n" + w.msg)
    def apply_shortcuts(self):
        if not hasattr(self,'editor'):return
        for a in getattr(self,'_actions',[]):self.removeAction(a)
        self._actions=[]
        mapping={'play':self.toggle_play,'split':self.sc_guard(self.split),'delete':self.sc_guard(self.delete_sel),'undo':self.do_undo,'redo':self.do_redo,'copy':self.copy_clip,'paste':self.paste_clip,'duplicate':self.sc_guard(self.duplicate),'save':self.save_project,'export':self.export_dialog,'import':self.import_dialog,'add_text':self.add_text,'keyframe':self.sc_guard(self.key_all),'prev_frame':lambda:self.step(-1),'next_frame':lambda:self.step(1),'go_start':lambda:self.sc_go(False),'go_end':lambda:self.sc_go(True),'zoom_in':lambda:self.timeline.set_zoom(self.timeline.pps*1.25) if hasattr(self,'timeline') else None,'zoom_out':lambda:self.timeline.set_zoom(self.timeline.pps/1.25) if hasattr(self,'timeline') else None,'zoom_fit':lambda:self.timeline.zoom_fit() if hasattr(self,'timeline') else None,'snap':self.toggle_snap,'home':self.show_home,'add_marker':self.add_marker,'prev_marker':lambda:self.goto_marker(-1),'next_marker':lambda:self.goto_marker(1)}
        for key,fn in mapping.items():
            seq=self.settings['shortcuts'].get(key,DEFAULT_SHORTCUTS.get(key,''))
            if seq:
                act=QAction(self); act.setShortcut(QKeySequence(seq)); act.setShortcutContext(Qt.ApplicationShortcut); act.triggered.connect(fn); self.addAction(act); self._actions.append(act)
    def save_layout(self):
        """Remember the window size and the position of every splitter in the editor, so the layout is kept."""
        try:
            if not getattr(self, "editor", None) or not self.proj: return
            from PySide6.QtWidgets import QSplitter
            sps = self.editor.findChildren(QSplitter)
            if not sps: return
            self.settings["layout"] = {"geo": bytes(self.saveGeometry()).hex(), "splitters": [list(s.sizes()) for s in sps]}
            self.settings.save()
        except Exception as ex: print("layout save failed", ex)
    def restore_layout(self):
        lay = self.settings["layout"]
        if not lay: return
        try:
            if lay.get("geo") and not self.isVisible(): self.restoreGeometry(bytes.fromhex(lay["geo"]))
            if getattr(self, "editor", None) and self.proj:
                from PySide6.QtWidgets import QSplitter
                sps = self.editor.findChildren(QSplitter); saved = lay.get("splitters", [])
                if len(sps) == len(saved):
                    for s, sizes in zip(sps, saved):
                        if len(sizes) == s.count(): s.setSizes([int(x) for x in sizes])
        except Exception as ex: print("layout restore failed", ex)
    def closeEvent(self,e):
        self.finish_record(); self.exit_media_preview()
        self.stop_play()
        headless = bool(os.environ.get("MINICUT_NO_CLOSE_PROMPT")) or QApplication.platformName() == "offscreen"
        if EXPORTS.active():
            if not headless:
                ans=QMessageBox.question(self,'MiniCut','Exports are still running. Cancel them and close?',QMessageBox.Yes|QMessageBox.No)
                if ans!=QMessageBox.Yes:e.ignore();return
            EXPORTS.shutdown()
        if not headless and self.proj and self.stack.currentWidget()==self.editor:
            ans=QMessageBox.question(self,'MiniCut','Save this project before exiting?',QMessageBox.Save|QMessageBox.Discard|QMessageBox.Cancel)
            if ans==QMessageBox.Cancel:e.ignore();return
            if ans==QMessageBox.Save:self.save_project()
        try:
            if getattr(self, "cursor_aura", None): self.cursor_aura.close()
        except Exception: pass
        self._retire_renderer()
        self.save_layout()
        e.accept()


def app_icon():
    """The program icon (assets/icon.svg), drawn at several sizes so the title bar, taskbar and Alt+Tab each get a sharp one."""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "icon.svg"); ic = QIcon()
    try:
        from PySide6.QtSvg import QSvgRenderer
        r = QSvgRenderer(path)
        if not r.isValid(): return ic
        for n in (16, 24, 32, 48, 64, 128, 256):
            pm = QPixmap(n, n); pm.fill(Qt.transparent); p = QPainter(pm); p.setRenderHint(QPainter.Antialiasing); r.render(p, QRectF(0, 0, n, n)); p.end(); ic.addPixmap(pm)
    except Exception as ex: print("icon load failed", ex)
    return ic


def ui_scale_for(width, height):
    """How much to shrink the interface so it keeps its proportions on a screen smaller than it was drawn for."""
    return round(max(0.65, min(1.0, width / 1440.0, height / 860.0)), 2)


def fit_ui_scale():
    """Windows: set Qt's scale factor from the free screen area (must run before QApplication exists)."""
    if os.name != "nt" or "QT_SCALE_FACTOR" in os.environ: return
    try:
        import ctypes
        from ctypes import wintypes
        r = wintypes.RECT(); u = ctypes.windll.user32
        if not u.SystemParametersInfoW(0x0030, 0, ctypes.byref(r), 0): return          # work area (without the taskbar)
        dpi = getattr(u, "GetDpiForSystem", lambda: 96)() or 96
        f = ui_scale_for((r.right - r.left) * 96 / dpi, (r.bottom - r.top) * 96 / dpi)
        if f < 1.0: os.environ["QT_SCALE_FACTOR"] = str(f)
    except Exception as ex: print("ui scale:", ex)


def main():
    try:
        from . import crashlog; crashlog.install_qt()          # Patch 36: Qt's warnings / fatal messages also go to ~/.minicut/crash.log
    except Exception: pass
    if os.name == "nt":
        try:
            import ctypes; ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("MiniCut.Editor")      # so the taskbar shows our icon, not python's
        except Exception: pass
    fit_ui_scale()
    app=QApplication(sys.argv); app.setApplicationName('MiniCut'); app.setStyle('Fusion'); app.setStyleSheet(build_qss(QSS))
    try:
        from .shared.ui import TipManager; TipManager.install(app)          # rounded tooltips with a TIP badge
    except Exception as ex: print('tips init failed', ex)
    ico = app_icon(); app.setWindowIcon(ico)
    win=MainWindow(); win.setWindowIcon(ico); apply_ui(win); win.restore_layout(); install_progress(win); install_gpu_surface()
    try:                                                   # Patch 57: every error goes through one hub: crash.log, a pop-up, a circuit breaker
        from . import errors as _errors, crashlog as _cl
        from .shared import error_popup as _ep
        _errors.install_hooks(); _errors.HUB.add_sink(_cl.log_error_event); _ep.install(win)
        from .shared import degrade_qt as _dq; _dq.install(win)                 # Patch 58: the ladder (low preview -> CPU) when video memory keeps running out
    except Exception as ex: print("error pop-up init failed", ex)
    # apply_perf applies the saved compositing mode using the Settings mapping API.
    # Do not call Settings.get(): this Settings class supports __getitem__, not dict.get.
    apply_perf(win.settings, win.renderer)
    if not win.settings["migrated_v21"]:   # one-time: the halve-resolution-while-playing setting is usually not needed any more
        win.settings["migrated_v21"] = True
        if win.settings["play_reduce"]: win.settings["play_reduce"] = False
        win.settings.save()
    try:
        from . import paintguard; paintguard.install()
    except Exception: pass
    try:
        from . import touch; touch.install(app)       # touch screen: pinch zoom, two-finger pan, long press = menu
    except Exception as ex: print("touch init failed", ex)
    win.show(); sys.exit(app.exec())


if __name__ == '__main__':
    main()
