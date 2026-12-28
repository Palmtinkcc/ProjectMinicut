"""Compile effect shaders and rasterise text atlases BEFORE a clip is first shown, one small step while the preview thread is idle.
Only the preview render thread calls this. Any error here is ignored: the normal draw path still handles it (and falls back to the CPU)."""
import collections, json

from . import glfx

_todo = collections.deque()
_seen = set()


def scan(proj, q):
    """Queue work for every clip with effects / text whose look has not been prepared yet (no GL call, cheap)."""
    try:
        from .media import proxy_sources
        for c, _off in proxy_sources(proj.clips):
            text = c.get("kind") == "text"
            if not text and not c.get("effects"): continue
            key = json.dumps([c.get(k) for k in ("effects", "tfx", "text", "font", "fsize", "bold", "stroke")] + [round(q, 3)], sort_keys=True, default=str)
            if key in _seen: continue
            if len(_seen) > 2000: _seen.clear()
            _seen.add(key); _todo.append((c, proj.w, proj.h, q, text))
    except Exception:
        pass


def pending():
    return bool(_todo)


def step():
    """Do one unit: build the passes of one clip, or compile one shader."""
    if not _todo: return
    item = _todo.popleft()
    try:
        if not glfx.active():
            _todo.clear(); _seen.clear(); return
        if item[0] == "compile":
            glfx._TLS.engine.program(item[1], item[2]); return
        c, pw, ph, q, text = item
        passes = []
        if text:
            from . import textgl
            built = textgl.build_text_passes(c, q)          # also fills the glyph atlas cache
            if built: passes += built[0]
        from . import effects as E
        w, h = max(2, int(pw * q)), max(2, int(ph * q))
        for e in c.get("effects") or []:
            spec = E.FX.get(e.get("type"))
            if not e.get("on", True) or spec is None or not glfx.supported(e["type"]): continue
            try:
                lt = float(c.get("dur", 0.0)) * 0.5
                plan = glfx.build_chain_shape(w, h, 4, False, [(e["type"], E._effect_params(e, spec, 0.0))], E._Ctx(q, lt, False))
                if plan:
                    for g in plan.groups: passes += g
            except Exception:
                pass
        for P in passes:                                     # compiles go to the front, one per step
            _todo.appendleft(("compile", P.frag, P.geo["vert"] if P.geo else None))
    except Exception:
        pass
