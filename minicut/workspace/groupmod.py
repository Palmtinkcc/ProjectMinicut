"""Group modify: auto-activates when >1 clip is selected and a property is changed.
Supports Offset (+/-) and Replace modes, and triggers timeline ripple animations."""
import copy
from ..shared.core import is_visual, prop_at, set_prop
from ..render.effects import _effect_param_value

VISUAL_PROPS = ("x", "y", "sx", "sy", "rot", "opacity")          # not "speed": it changes the length of a clip
VISUAL_FIELDS = ("blend",)
TEXT_FIELDS = ("font", "fsize", "tcolor", "bold", "stroke", "scolor")          # not the words themselves


def active(app):
    multi = getattr(app, "multi", set())
    return bool(app.proj and len(multi) > 1 and app.sel in multi and getattr(app, "group_on", True))


def mode_of(app):
    return getattr(app, "group_mode", "offset")


def apply_label(app, normal):
    return "Apply to All" if active(app) else normal


def _local(app, c): return max(0.0, min(float(app.t - c.get("start", 0.0)), float(c.get("dur", 0.0))))


def _nth(effects):
    """{(type, how many of that type came before): effect}"""
    seen, out = {}, {}
    for e in effects or []:
        t = e.get("type"); out[(t, seen.get(t, 0))] = e; seen[t] = seen.get(t, 0) + 1
    return out


def _clamp_prop(name, val):
    if name == "opacity": return max(0.0, min(100.0, float(val)))
    if name == "volume": return max(0.0, min(1000.0, float(val)))
    return float(val)


def sync(app):
    """Call before and after edits. Compares the shown clip with how it looked last time and passes on what changed."""
    if not active(app): app._gm_base = None; return
    c = app.sel_clip()
    if c is None: app._gm_base = None; return
    base = getattr(app, "_gm_base", None)
    dragging = any(getattr(getattr(app, n, None), "drag", None) for n in ("viewport", "timeline"))   # dragging moves clips by itself
    if base is None or base[0] is not app.proj or base[1]["id"] != c["id"] or dragging:
        app._gm_base = (app.proj, copy.deepcopy(c)); return
    old = base[1]
    if old == c: return
    others = [o for o in app.proj.clips if o["id"] in app.multi and o["id"] != c["id"] and not (app.proj.track(o["track"]) or {}).get("locked")]
    lt = _local(app, c); changed = False; touched_ids = []
    offset_mode = (mode_of(app) == "offset")

    for name in VISUAL_PROPS + ("volume",):
        if old["props"].get(name) == c["props"].get(name): continue
        v = prop_at(c, name, lt); v0 = prop_at(old, name, lt)
        if v0 == v: continue                # only a keyframe was added or removed
        dv = v - v0
        for o in others:
            fits = o["kind"] in ("video", "audio", "compound") if name == "volume" else is_visual(o["kind"])
            if fits and name in o["props"]:
                lo = _local(app, o)
                nv = _clamp_prop(name, prop_at(o, name, lo) + dv) if offset_mode else v
                set_prop(o, name, lo, nv); changed = True; touched_ids.append(o["id"])

    for field in VISUAL_FIELDS + TEXT_FIELDS:
        if old.get(field) == c.get(field): continue
        for o in others:
            if (o["kind"] == "text") if field in TEXT_FIELDS else is_visual(o["kind"]):
                if offset_mode and field == "fsize":
                    dv = int(c.get(field, 40)) - int(old.get(field, 40))
                    o[field] = max(4, min(1000, int(o.get(field, 40)) + dv))
                elif offset_mode and field == "stroke":
                    dv = int(c.get(field, 0)) - int(old.get(field, 0))
                    o[field] = max(0, min(80, int(o.get(field, 0)) + dv))
                else:
                    o[field] = copy.deepcopy(c.get(field))
                changed = True; touched_ids.append(o["id"])

    before = _nth(old.get("effects")); now = _nth(c.get("effects"))
    for slot, e in now.items():
        was = before.get(slot)
        if was is None or was == e or was.get("id") != e.get("id"): continue          # added / reordered effects are not passed on
        targets = [(o, _nth(o.get("effects")).get(slot)) for o in others]
        targets = [(o, t) for o, t in targets if t is not None]
        if was.get("on", True) != e.get("on", True):
            for o, t in targets: t["on"] = e.get("on", True); changed = True; touched_ids.append(o["id"])
        for key in e.get("p", {}):
            v = _effect_param_value(e, key, lt, None); v0 = _effect_param_value(was, key, lt, None)
            if v is None or v0 == v: continue
            is_num = isinstance(v, (int, float)) and not isinstance(v, bool) and isinstance(v0, (int, float)) and not isinstance(v0, bool)
            dv = (v - v0) if (offset_mode and is_num) else None
            for o, t in targets:
                keys = (t.get("keys") or {}).get(key)
                if keys:
                    at = _local(app, o); kf = next((k for k in keys if abs(k["t"] - at) < 1 / 60), None)
                    cur_v = _effect_param_value(t, key, at, t.get("p", {}).get(key, v))
                    nv = (type(cur_v)(cur_v + dv) if isinstance(cur_v, int) else (cur_v + dv)) if (dv is not None and isinstance(cur_v, (int, float))) else copy.deepcopy(v)
                    if kf: kf["v"] = nv
                    else: keys.append({"t": at, "v": nv, "e": [0, 0, 1, 1]}); keys.sort(key=lambda k: k["t"])
                else:
                    cur_v = t.get("p", {}).get(key, v)
                    nv = (type(cur_v)(cur_v + dv) if isinstance(cur_v, int) else (cur_v + dv)) if (dv is not None and isinstance(cur_v, (int, float))) else copy.deepcopy(v)
                    t.setdefault("p", {})[key] = nv
                changed = True; touched_ids.append(o["id"])

    app._gm_base = (app.proj, copy.deepcopy(c))
    if changed:
        app.renderer.clear_preview_cache()
        tl = getattr(app, "timeline", None)
        if tl is not None and hasattr(tl, "fx_group_ripple"):
            tl.fx_group_ripple([c["id"]] + touched_ids, app.t)
