"""OpenGL effect engine (Patch 35).

What it does
------------
A run of consecutive effects on one clip is executed as ONE GPU job:
    upload the picture once  ->  one fragment-shader pass per step (ping-pong render targets)  ->  read back once.
The old Patch 33 helpers (gpu_fx.py) uploaded and read back the picture for *every* effect, which on most PCs cost more than the CPU
version of the effect. Here the picture stays on the GPU between effects, and a run-time chooser (Chooser) times GPU against CPU for
every effect combination and keeps the faster one, so this module can only make things faster, never slower.

Safety rules (a video editor must never crash because of a driver)
  * moderngl missing, OpenGL < 3.3, software GL (llvmpipe / GDI generic) -> the module stays off, the CPU effects run as before.
  * A "probing" note is written before the first context is made; if the program died there, GL stays off until reset().
  * Only threads that call enable_current_thread() (the preview render thread) may use it. Export threads never do: export stays
    pure CPU, exactly as before.
  * Any GL error -> fail(): GL is off for the rest of the session and the CPU effect runs for that same frame.

Picture layout
--------------
Pictures are uploaded as they are (BGR / BGRA, "storage order"), so no channel swizzle is done on the CPU. Inside the shaders .rgb is
therefore (B, G, R). Row 0 of the numpy array is v = 0 of the texture, so there is no vertical flip anywhere: v_uv is image coordinates.

The effect library (shaders + parameter mapping) is in glfx_lib.py; this file knows nothing about single effects.
"""
import json
import os
import threading
import time

import numpy as np

from . import rprof as _rp            # Patch 47: frame stage profiler (not named P: glfx.run() uses P for a pass)

try:
    import moderngl
except Exception:                                    # not installed: GL effects are simply off
    moderngl = None

try:
    from ..shared.core import APP_DIR
except Exception:
    APP_DIR = os.path.join(os.path.expanduser("~"), ".minicut")

STATE_FILE = os.path.join(APP_DIR, "glfx_state.json")
ENGINE = 35

_VERT = """#version 330
in vec2 a_pos; out vec2 v_uv;
void main() { v_uv = a_pos * 0.5 + 0.5; gl_Position = vec4(a_pos, 0.0, 1.0); }
"""


class Pass:
    """One fragment-shader pass (or instanced geometry pass when `geo` is set).
    frag : complete fragment shader source (compiled once, cached by its text)
    u    : {uniform name: value}
    tex  : {sampler uniform name: target name}; "in" = picture at the start of this effect, "main" = current result, any other = temp
    out  : "main" (becomes the current result) or the name of a temp target
    size : (w, h) of the output target, None = full size
    geo  : optional dict for instanced/custom geometry draw
    """
    __slots__ = ("frag", "u", "tex", "out", "size", "dt", "geo")

    def __init__(self, frag, u=None, tex=None, out="main", size=None, dt="f1", geo=None):
        self.frag = frag; self.u = u or {}; self.tex = tex or {"u_in": "main"}; self.out = out; self.size = size
        self.dt = dt                      # Patch 36: "f1" = 8 bit (default), "f2" = 16 bit float, "f4" = 32 bit float
        self.geo = geo


class Built:
    """What an effect builder returns: its passes and whether it writes the alpha plane."""
    __slots__ = ("passes", "alpha", "extra")

    def __init__(self, passes, alpha=False, extra=None):
        self.passes = passes; self.alpha = alpha; self.extra = extra


# ───────────────────────── state / crash guard ─────────────────────────
_ST = {"disabled": False, "status": "not started", "tried": False, "gen": 0, "lock": threading.Lock()}
_TLS = threading.local()


def _read():
    try:
        with open(STATE_FILE, encoding="utf-8") as f:
            d = json.load(f)
        return d if d.get("engine") == ENGINE else {}
    except Exception:
        return {}


def _write(d):
    try:
        os.makedirs(os.path.dirname(STATE_FILE), exist_ok=True)
        with open(STATE_FILE, "w", encoding="utf-8") as f:
            json.dump(dict(d, engine=ENGINE) if d else {}, f)
    except Exception:
        pass


def status():
    return _ST["status"]


def reset():
    """Forget an earlier failure / crash note and allow GL again (called by the Test GPU button)."""
    _write({})
    try: from . import gpupolicy; gpupolicy.clear()
    except Exception: pass
    with _ST["lock"]:
        _ST["disabled"] = False; _ST["tried"] = False; _ST["gen"] += 1; _ST["status"] = "not started"


def fail(why, persist=False):
    try: from . import gpupolicy; gpupolicy.critical("effect engine: %s" % (why,))
    except Exception: pass
    _ST["disabled"] = True; _ST["status"] = "off: " + str(why)
    if persist:
        _write({"status": "failed", "reason": str(why)})
    try:
        from .debug_trace import trace_event
        trace_event("glfx_off", reason=str(why))
    except Exception:
        pass


def enabled_by_user():
    if os.environ.get("MINICUT_NO_GLFX"):
        return False
    try:
        from .gpu import GPU
        return GPU.mode != "off"                       # the existing "GPU compositing" setting also switches these off
    except Exception:
        return True


def enable_current_thread():
    """Call once on the thread that renders the preview. Only such threads may create the GL context."""
    _TLS.allowed = True


def set_export_mode(on=True):
    """Patch 36: this thread is an export thread. Its GL chains always run on the GPU (no timing against the CPU: an export is not
    time-critical per frame and the GPU is the faster one for the whole job), and the engine is closed by close_thread()."""
    _TLS.export = bool(on)


def is_export():
    return bool(getattr(_TLS, "export", False))


def close_thread():
    """Release this thread's GL context (the export thread calls it when it is done)."""
    eng = getattr(_TLS, "engine", None)
    _TLS.engine = None; _TLS.tried = False; _TLS.allowed = False; _TLS.export = False
    if eng is not None:
        try: eng.close()
        except Exception: pass


def active():
    """True when GL effects may be used on this thread right now."""
    if moderngl is None or _ST["disabled"] or not getattr(_TLS, "allowed", False) or not enabled_by_user():
        return False
    if getattr(_TLS, "gen", 0) != _ST["gen"]:
        old = getattr(_TLS, "engine", None); _TLS.engine = None; _TLS.tried = False; _TLS.gen = _ST["gen"]
        if old is not None:
            try: old.close()
            except Exception: pass
    eng = getattr(_TLS, "engine", None)
    if eng is not None:
        return True
    if getattr(_TLS, "tried", False):
        return False
    _TLS.tried = True
    return _start_engine()


def _start_engine():
    st = _read()
    if st.get("status") == "probing":
        fail("the program stopped while the GL effects were tested last time (Test GPU tries again)", persist=True)
        return False
    if st.get("status") == "failed" and not os.environ.get("MINICUT_GLFX_FORCE"):
        if str(st.get("reason", "")).startswith("drawing failed:"):
            _write({})
        else:
            try: from . import gpupolicy; gpupolicy.critical("effect engine was off since the last run: %s" % (st.get("reason", "failed before"),))
            except Exception: pass
            _ST["disabled"] = True; _ST["status"] = "off: %s (Test GPU tries again)" % st.get("reason", "failed before")
            return False
    _write({"status": "probing"})
    try:
        eng = _Engine()
        ok, why = eng.self_test()
        if not ok:
            try: from . import gpupolicy; gpupolicy.critical("effect engine self-test failed: %s" % (why,))
            except Exception: pass
            eng.close(); _write({"status": "failed", "reason": why}); _ST["disabled"] = True; _ST["status"] = "off: " + why
            return False
    except Exception as ex:
        fail("start-up error: %s" % (ex,), persist=True); return False
    _TLS.engine = eng
    _ST["status"] = "active: %s" % eng.name
    _write({"status": "ok", "name": eng.name})
    return True


# ───────────────────────── the engine (one per render thread) ─────────────────────────
def _keep_current(cls):
    from .meshgl import keep_current
    return keep_current(cls)


class _Tex:
    __slots__ = ("tex", "fbo", "w", "h", "c", "dt")

    def __init__(self, tex, w, h, c, dt="f1"):
        self.tex = tex; self.fbo = None; self.w = w; self.h = h; self.c = c; self.dt = dt

    def release(self):
        try:
            if self.fbo is not None: self.fbo.release()
        except Exception:
            pass
        try: self.tex.release()
        except Exception: pass


@_keep_current
class _Engine:
    POOL_MAX = 40

    def __init__(self):
        from . import meshgl as _mg
        self.ctx = _mg.acquire_context()            # Patch 46: one context per thread, shared with the mesh GPU renderer (reference counted)
        self._shared = True
        info = self.ctx.info
        self.name = str(info.get("GL_RENDERER", "OpenGL"))
        low = self.name.lower()
        try:
            if self.ctx.version_code < 330:
                raise RuntimeError("OpenGL %.1f is too old (3.3 needed)" % (self.ctx.version_code / 100.0))
            if any(w in low for w in ("gdi generic", "llvmpipe", "software", "swrast", "softpipe")) and not os.environ.get("MINICUT_GLFX_SOFT"):
                raise RuntimeError("only software OpenGL is available (%s): the CPU effects are faster" % self.name)
            with self.ctx:
                self.max_tex = int(info.get("GL_MAX_TEXTURE_SIZE", 8192) or 8192)
                self.vbo = self.ctx.buffer(np.array([-1, -1, 1, -1, -1, 1, 1, 1], np.float32).tobytes())
        except Exception:
            _mg.release_context(); raise
        self.progs = {}                  # fragment source -> (program, vao)
        self.pool = {}                   # (w, h, comps) -> [free _Tex]
        self.n_pool = 0
        self.vs = _VERT

    # -- programs
    def program(self, frag, vert=None):
        key = frag if vert is None else (vert, frag)
        ent = self.progs.get(key)
        if ent is None:
            prog = self.ctx.program(vertex_shader=vert or self.vs, fragment_shader=frag)
            vao = self.ctx.vertex_array(prog, [(self.vbo, "2f", "a_pos")]) if vert is None else None
            ent = self.progs[key] = (prog, vao)
        return ent

    @staticmethod
    def _tex_alive(t):
        return t is not None and type(getattr(t, "mglo", None)).__name__ != "InvalidObject"

    # -- textures
    def tex(self, w, h, c=4, dt="f1"):
        w = max(1, int(w)); h = max(1, int(h))
        if max(w, h) > getattr(self, "max_tex", 16384):
            raise RuntimeError("texture size %dx%d exceeds GPU max %d" % (w, h, self.max_tex))
        lst = self.pool.get((w, h, c, dt))
        while lst:
            self.n_pool -= 1
            cand = lst.pop()
            if self._tex_alive(cand.tex):
                return cand
        t = self.ctx.texture((w, h), c, alignment=1, dtype=dt)
        t.filter = (moderngl.NEAREST, moderngl.NEAREST) if dt == "f4" else (moderngl.LINEAR, moderngl.LINEAR)
        t.repeat_x = False; t.repeat_y = False
        return _Tex(t, w, h, c, dt)

    def free(self, t):
        if t is None or not self._tex_alive(t.tex): return
        self.pool.setdefault((t.w, t.h, t.c, t.dt), []).append(t); self.n_pool += 1
        if self.n_pool > self.POOL_MAX:                 # sizes change (resize of the preview): drop the oldest unused
            for key in list(self.pool):
                lst = self.pool[key]
                while lst and self.n_pool > self.POOL_MAX // 2:
                    lst.pop(0).release(); self.n_pool -= 1
                if not lst: del self.pool[key]

    def fbo(self, t):
        if not self._tex_alive(t.tex):
            raise RuntimeError("texture attachment became invalid")
        if t.fbo is not None and not self._tex_alive(t.fbo):
            t.fbo = None
        if t.fbo is None:
            t.fbo = self.ctx.framebuffer(color_attachments=[t.tex])
        return t.fbo

    # -- one pass
    def draw(self, P, targets, out):
        geo = P.geo
        prog, vao = self.program(P.frag, geo["vert"] if geo else None)
        fbo = self.fbo(out); fbo.use(); self.ctx.viewport = (0, 0, out.w, out.h)
        if "u_size" in prog: prog["u_size"].value = (float(out.w), float(out.h))
        unit = 0
        for name, tgt in P.tex.items():
            t = targets[tgt]
            if name in prog:
                t.tex.use(unit); prog[name].value = unit
                sz = name + "_sz"
                if sz in prog: prog[sz].value = (float(t.w), float(t.h))
            unit += 1
        for name, val in P.u.items():
            if name in prog: prog[name].value = val
        if geo is None:
            vao.render(moderngl.TRIANGLE_STRIP)
            return
        if geo.get("clear") is not None:
            fbo.clear(*geo["clear"])
        bufs = []
        try:
            v_arr = geo.get("vbo")
            if v_arr is not None:
                vb = self.ctx.buffer(v_arr); bufs.append(vb)
                vfmt = geo["vfmt"]
                vlist = [(vb, vfmt[0], *vfmt[1])]
            else:
                vb = self.vbo
                vlist = [(vb, "2f", "a_pos")]
            i_arr = geo.get("ibo")
            if i_arr is not None:
                ib = self.ctx.buffer(i_arr); bufs.append(ib)
                ifmt = geo["ifmt"]
                vlist.append((ib, ifmt[0] + "/i", *ifmt[1]))
            gvao = self.ctx.vertex_array(prog, vlist)
            bm = geo.get("blend")
            if bm == "add":
                self.ctx.enable(moderngl.BLEND); self.ctx.blend_func = (moderngl.ONE, moderngl.ONE)
            elif bm == "over":
                self.ctx.enable(moderngl.BLEND); self.ctx.blend_func = (moderngl.ONE, moderngl.ONE_MINUS_SRC_ALPHA)
            mode = getattr(moderngl, geo.get("mode", "TRIANGLES"))
            if i_arr is not None:
                gvao.render(mode, instances=int(geo["count"]))
            else:
                gvao.render(mode, vertices=int(geo["count"]))
            gvao.release()
        finally:
            self.ctx.disable(moderngl.BLEND)
            for b in bufs:
                try: b.release()
                except Exception: pass

    # -- a whole chain
    def run(self, img, groups, out_comps, extra=None):
        h, w = img.shape[:2]; c = img.shape[2]
        src = self.tex(w, h, c); _t = _rp.t0(); src.tex.write(np.ascontiguousarray(img), alignment=1); _rp.end("upload:glfx", _t, img.nbytes); _td = _rp.t0()
        ex_tex = {}
        if extra:
            for k, arr in extra.items():
                eh, ew = arr.shape[:2]; ec = 1 if arr.ndim == 2 else arr.shape[2]
                et = self.tex(ew, eh, ec); et.tex.write(np.ascontiguousarray(arr), alignment=1); ex_tex[k] = et
        main = src
        for passes in groups:
            targets = {"in": main, "main": main, "orig": src}; mine = {}
            if ex_tex: targets.update(ex_tex)
            last_use = {}
            for pi, P in enumerate(passes):
                for tgt in P.tex.values(): last_use[tgt] = pi
            for pi, P in enumerate(passes):
                ow, oh = P.size if P.size else (w, h)
                o = mine.get(P.out) if (getattr(P, "geo", None) and P.geo.get("clear") is None) else None      # a shape pass without "clear" draws on top of what is there
                if o is None: o = self.tex(ow, oh, 4, P.dt)
                self.draw(P, targets, o)
                old = mine.get(P.out)
                if old is not None and old is not o:
                    self.free(old)
                targets[P.out] = o; mine[P.out] = o
                for tname, t in list(mine.items()):
                    if tname != "main" and t is not targets["main"] and last_use.get(tname, -1) <= pi:
                        self.free(t); del mine[tname]; targets.pop(tname, None)
            nxt = targets["main"]
            for t in mine.values():
                if t is not nxt: self.free(t)
            if main is not src and main is not nxt: self.free(main)
            main = nxt
        _rp.end("draw:glfx", _td); _rp.count("glfx_runs")
        res = np.empty((h, w, out_comps), np.uint8)
        _t = _rp.t0(); self.fbo(main).read_into(res, components=out_comps, alignment=1); _rp.end("readback:glfx", _t, res.nbytes)
        for et in ex_tex.values(): self.free(et)
        if main is not src: self.free(main)
        self.free(src)
        return res

    def run_tex(self, src, groups, extra=None, group_times=None):
        """The passes of `groups` on a picture that is already a texture (src: a _Tex that the caller owns; it is never pooled or freed here).
        Returns the result as a _Tex taken from the pool: nothing is uploaded or read back. The caller frees it with free() when it has drawn it."""
        w, h = src.w, src.h; main = src
        for passes in groups:
            _gt0 = now_ms() if group_times is not None else 0.0
            targets = {"in": main, "main": main, "orig": src}; mine = {}
            if extra: targets.update(extra)                       # textures the caller owns (a mask), by name; never pooled or freed here
            last_use = {}
            for pi, P in enumerate(passes):
                for tgt in P.tex.values(): last_use[tgt] = pi
            for pi, P in enumerate(passes):
                ow, oh = P.size if P.size else (w, h)
                o = mine.get(P.out) if (getattr(P, "geo", None) and P.geo.get("clear") is None) else None      # a shape pass without "clear" draws on top of what is there
                if o is None: o = self.tex(ow, oh, 4, P.dt)
                self.draw(P, targets, o)
                old = mine.get(P.out)
                if old is not None and old is not o:
                    self.free(old)
                targets[P.out] = o; mine[P.out] = o
                for tname, t in list(mine.items()):
                    if tname != "main" and t is not targets["main"] and last_use.get(tname, -1) <= pi:
                        self.free(t); del mine[tname]; targets.pop(tname, None)
            nxt = targets["main"]
            for t in mine.values():
                if t is not nxt: self.free(t)
            if main is not src and main is not nxt: self.free(main)
            main = nxt
            if group_times is not None: group_times.append(max(0.0, now_ms() - _gt0))
        _rp.count("glfx_gpu_runs")
        return main

    # -- start-up check: the GPU result must equal a known answer, otherwise GL stays off
    def self_test(self):
        frag = ("#version 330\nin vec2 v_uv; out vec4 o; uniform sampler2D u_in;\n"
                "void main() { vec4 c = texture(u_in, v_uv); o = vec4(1.0 - c.rgb, c.a); }\n")
        rng = np.random.default_rng(7)
        a = rng.integers(0, 256, (37, 53, 4), dtype=np.uint8); a[..., 3] = 255
        a[:12, :20] = (255, 0, 0, 255); a[-9:, -15:] = (0, 0, 255, 255)
        for comps in (3, 4):
            im = np.ascontiguousarray(a[..., :comps])
            out = self.run(im, [[Pass(frag)]], comps)
            exp = 255 - im if comps == 3 else np.dstack([255 - im[..., :3], im[..., 3]])
            if int(np.abs(out.astype(np.int16) - exp.astype(np.int16)).max()) > 2:
                return False, "the GPU picture does not match the expected picture (%d channels)" % comps
        return True, "ok"

    def close(self):
        try:
            from . import meshgl as _mg
            _mg.release_context()
        except Exception: pass


# ───────────────────────── GPU or CPU: measure, then keep the faster ─────────────────────────
class Chooser:
    """Times the GL path and the CPU path of every effect combination (per picture size) and keeps the faster one.
    The first GL call of a combination includes the shader compile and is not counted. Every RECHECK calls it measures again, so a
    change of load (a game running, a slower GPU clock) is followed."""
    WARM, SAMPLES, RECHECK, MARGIN = 1, 3, 400, 0.85

    def __init__(self):
        self.s = {}

    def pick(self, key):
        st = self.s.get(key)
        if st is None:
            st = self.s[key] = {"gl": [], "cpu": [], "n": 0, "win": None, "warm": 0}
            if len(self.s) > 256: self.s.pop(next(iter(self.s)))
        st["n"] += 1
        if st["win"] is not None:
            if st["n"] % self.RECHECK == 0: st["gl"].clear(); st["cpu"].clear(); st["win"] = None; st["warm"] = self.WARM
            else: return st["win"]
        if st["warm"] < self.WARM: return "gl"
        if len(st["gl"]) < self.SAMPLES: return "gl"
        if len(st["cpu"]) < self.SAMPLES: return "cpu"
        g = sorted(st["gl"])[len(st["gl"]) // 2]; c = sorted(st["cpu"])[len(st["cpu"]) // 2]
        st["win"] = "gl" if g < c * self.MARGIN else "cpu"
        return st["win"]

    def report(self, key, path, ms):
        st = self.s.get(key)
        if st is None: return
        if path == "gl" and st["warm"] < self.WARM: st["warm"] += 1; return
        lst = st[path]
        if len(lst) < self.SAMPLES: lst.append(ms)

    def note(self, key):
        st = self.s.get(key)
        return None if st is None else (st["win"], list(st["gl"]), list(st["cpu"]))


CHOOSER = Chooser()


# ───────────────────────── public: run a chain ─────────────────────────
class Plan:
    """The passes of the first `n` effects of a run (the leading effects the library can do for this picture and these parameters)."""
    __slots__ = ("groups", "n", "out_c", "extra")

    def __init__(self, groups, n, out_c, extra=None):
        self.groups = groups; self.n = n; self.out_c = out_c; self.extra = extra


def build_chain(img, items, ctx, extra=None):
    """items: [(effect type, cleaned params)]. Returns a Plan for the leading items the library supports, or None when the first one is
    not supported (then the CPU does it). Needs no GL call: it only builds shader passes, so it is cheap."""
    h, w = img.shape[:2]; c = img.shape[2]
    return build_chain_shape(w, h, c, c == 3 or _alpha_opaque(img), items, ctx, extra=extra)


def build_chain_shape(w, h, c, opaque, items, ctx, extra=None):
    """build_chain for a picture that is only described (size, channels, opaque or not): a picture that lives on the GPU (render core, step 3)."""
    from . import glfx_lib
    glfx_lib.load_fx()
    groups = []; alpha = False; extra_out = {}
    for typ, p in items:
        b = glfx_lib.GL_FX.get(typ)
        built = b(p, ctx, w, h, opaque) if b is not None else None
        if built is None: break
        if not opaque and typ in glfx_lib.LIGHT_TYPES: built = glfx_lib.light_wrap(built)          # a glow on a see-through picture
        groups.append(built.passes)
        if built.alpha: alpha = True; opaque = False
        if getattr(built, "extra", None): extra_out.update(built.extra)
    if not groups: return None
    ex = dict(extra) if extra else {}
    if extra_out: ex.update(extra_out)
    used_tgts = {tgt for ps in groups for P in ps for tgt in P.tex.values()}
    if "am" in used_tgts and "am" not in ex:
        from .effects import _area_mask
        m = _area_mask({}, {}, w, h)
        ex["am"] = np.ascontiguousarray((m * 255.0 + 0.5).astype(np.uint8).reshape(h, w, 1)) if m is not None else np.full((1, 1, 1), 255, np.uint8)
    if "bg" in used_tgts and "bg" not in ex:
        ex["bg"] = np.zeros((1, 1, 3), np.uint8)
    return Plan(groups, len(groups), 4 if (c == 4 or alpha) else 3, extra=ex or None)


def execute(img, plan):
    """Run a Plan on this thread's engine: one upload, the passes, one read-back. Raises on any GL error (caller -> fail())."""
    return _TLS.engine.run(img, plan.groups, plan.out_c, plan.extra)


def _alpha_opaque(img):
    import cv2
    return cv2.minMaxLoc(cv2.extractChannel(img, 3))[0] >= 255


def supported(typ):
    from . import glfx_lib
    glfx_lib.load_fx()
    return typ in glfx_lib.GL_FX


def now_ms():
    return time.perf_counter() * 1000.0
