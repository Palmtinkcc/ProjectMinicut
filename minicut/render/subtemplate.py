"""Subtitle templates: text style + effects + enter / loop / leave animation, written as ordinary clip keyframes.
A template is one .mcsub file (JSON) that carries the custom effects it uses, so it can be given to somebody else."""
import copy, hashlib, json, math, os, re
from ..shared.core import APP_DIR, new_id

TEMPLATE_DIR = os.path.join(APP_DIR, "subtitle_templates")
EXT = ".mcsub"
ANIM_PROPS = ("x", "y", "sx", "sy", "rot", "opacity")
LINEAR, EASE = [0, 0, 1, 1], [0.42, 0, 0.58, 1]
IN_OUT = [("none", "ไม่มี"), ("fade", "เฟด"), ("pop", "เด้งขยาย"), ("slide_up", "เลื่อนจากล่าง"), ("slide_side", "เลื่อนจากข้าง"), ("spin", "หมุนเข้า")]
LOOPS = [("none", "ไม่มี"), ("wiggle", "ดุ๊กดิ๊ก"), ("float", "ลอยขึ้นลง"), ("pulse", "เต้นตุบ"), ("shake", "สั่น")]


def _tpl(name, tcolor="#ffffff", scolor="#000000", stroke=6, size=64, **anim):
    a = {"in": "none", "in_dur": 0.25, "out": "none", "out_dur": 0.2, "loop": "none", "period": 0.8, "amount": 1.0}; a.update(anim)
    return {"type": "minicut-subtemplate", "version": 1, "name": name,
            "style": {"font": "Segoe UI", "fsize_r": size / 1080, "bold": True, "tcolor": tcolor, "stroke_r": stroke / 1080, "scolor": scolor, "blend": "normal"},
            "base": {"x": 0.0, "y": 0.33, "sx": 100.0, "sy": 100.0, "rot": 0.0, "opacity": 100.0},
            "anim": a, "keys": {}, "effects": [], "custom_fx": {}}


BUILTIN = [_tpl("มาตรฐาน"), _tpl("เฟดนุ่ม", **{"in": "fade", "out": "fade"}),
           _tpl("เด้งเหลือง", tcolor="#ffe14a", stroke=8, size=72, **{"in": "pop", "out": "fade"}),
           _tpl("ดุ๊กดิ๊ก", tcolor="#ffffff", scolor="#ff3d7f", stroke=8, size=72, **{"in": "pop", "loop": "wiggle"}),
           _tpl("เลื่อนขึ้น", **{"in": "slide_up", "out": "fade"})]


def _k(t, v, e=EASE): return {"t": float(t), "v": float(v), "e": list(e)}


def _enter(kind, b, w, h):
    """-> {prop: [(u, value)]} with u 0..1 over the enter time, ending on the base value."""
    if kind == "fade": return {"opacity": [(0, 0), (1, b["opacity"])]}
    if kind == "pop": return {"sx": [(0, b["sx"] * .4), (.7, b["sx"] * 1.15), (1, b["sx"])], "sy": [(0, b["sy"] * .4), (.7, b["sy"] * 1.15), (1, b["sy"])],
                              "opacity": [(0, 0), (.4, b["opacity"]), (1, b["opacity"])]}
    if kind == "slide_up": return {"y": [(0, b["y"] + h * .08), (1, b["y"])], "opacity": [(0, 0), (1, b["opacity"])]}
    if kind == "slide_side": return {"x": [(0, b["x"] - w * .25), (1, b["x"])], "opacity": [(0, 0), (1, b["opacity"])]}
    if kind == "spin": return {"rot": [(0, b["rot"] - 180), (1, b["rot"])], "sx": [(0, 0), (1, b["sx"])], "sy": [(0, 0), (1, b["sy"])]}
    return {}


def _loop(kind, b, h, amount):
    """One period: {prop: [(u, value)]}, starting and ending on the base value."""
    wave = lambda base, a: [(0, base), (.25, base + a), (.75, base - a), (1, base)]
    if kind == "wiggle": return {"rot": wave(b["rot"], 4 * amount)}
    if kind == "float": return {"y": wave(b["y"], h * .012 * amount)}
    if kind == "pulse": return {p: [(0, b[p]), (.5, b[p] * (1 + .08 * amount)), (1, b[p])] for p in ("sx", "sy")}
    if kind == "shake": return {"x": wave(b["x"], h * .006 * amount)}
    return {}


def animation_keys(anim, base, dur, w, h):
    """Preset animation for a clip of `dur` seconds -> {prop: keys}."""
    tin = anim.get("in_dur", .25) if anim.get("in", "none") != "none" else 0.0
    tout = anim.get("out_dur", .2) if anim.get("out", "none") != "none" else 0.0
    if tin + tout > dur > 0: k = dur / (tin + tout); tin *= k; tout *= k
    keys = {}

    def put(prop, t, v):
        ks = keys.setdefault(prop, [])
        if ks and abs(ks[-1]["t"] - t) < 1e-4: ks[-1]["v"] = float(v)
        else: ks.append(_k(t, v))

    if tin:
        for p, pts in _enter(anim["in"], base, w, h).items():
            for u, v in pts: put(p, u * tin, v)
    one = _loop(anim.get("loop", "none"), base, h, anim.get("amount", 1.0))
    span = dur - tin - tout
    if one and span > 0.05:
        n = max(1, min(400, int(round(span / max(.1, anim.get("period", .8))))))      # whole periods: it ends where it began
        for p, pts in one.items():
            for i in range(n):
                for u, v in pts: put(p, tin + (i + u) * span / n, v)
    if tout:
        for p, pts in _enter(anim["out"], base, w, h).items():                        # leaving = entering, backwards
            for u, v in reversed(pts): put(p, dur - u * tout, v)
    return keys


# ── keyframes taken from a clip: each remembers whether it belongs to the start or to the end ──
def _anchor(keys, dur):
    return [dict(copy.deepcopy(k), t=k["t"] if k["t"] <= dur / 2 else dur - k["t"], end=k["t"] > dur / 2) for k in keys]


def _place(keys, dur, scale):
    out = [dict({a: copy.deepcopy(b) for a, b in k.items() if a != "end"},
                t=dur - k["t"] * scale if k.get("end") else k["t"] * scale) for k in keys]
    return sorted(out, key=lambda k: k["t"])


def _fit_scale(tracks, dur):
    """A clip shorter than the recorded animation plays it faster."""
    head = max([k["t"] for ks in tracks for k in ks if not k.get("end")], default=0.0)
    tail = max([k["t"] for ks in tracks for k in ks if k.get("end")], default=0.0)
    return min(1.0, dur / (head + tail)) if head + tail > 0 else 1.0


def _ratio(prop, w, h): return w if prop == "x" else h if prop == "y" else 1.0


def capture(clip, name, anim, w, h, use_keys=True):
    """Template from a text clip the user has styled (and maybe keyframed) with the normal tools."""
    short = min(w, h); dur = clip["dur"]
    t = _tpl(name)
    t["anim"].update(anim)
    t["style"] = {"font": clip["font"], "fsize_r": clip["fsize"] / short, "bold": clip["bold"], "tcolor": clip["tcolor"],
                  "stroke_r": clip["stroke"] / short, "scolor": clip["scolor"], "blend": clip.get("blend", "normal")}
    for p in ANIM_PROPS:
        pr = clip["props"][p]
        ks = pr["k"] if use_keys else []
        v = pr["k"][0]["v"] if (pr["k"] and not use_keys) else pr["v"]
        t["base"][p] = v / _ratio(p, w, h)
        if ks: t["keys"][p] = [dict(k, v=k["v"] / _ratio(p, w, h)) for k in _anchor(ks, dur)]
    for e in clip.get("effects", []):
        e = copy.deepcopy(e); e.pop("id", None)
        e["keys"] = {key: _anchor(ks, dur) for key, ks in (e.get("keys") or {}).items() if ks} if use_keys else {}
        t["effects"].append(e)
    t["custom_fx"] = _bundle(t["effects"])
    return t


def apply(clip, tpl, w, h):
    """Restyle a text clip: style, effects and keyframes are replaced, the words and the timing stay."""
    short = min(w, h); s = tpl["style"]; dur = clip["dur"]
    clip.update(font=s["font"], fsize=max(1, int(round(s["fsize_r"] * short))), bold=bool(s["bold"]), tcolor=s["tcolor"],
                stroke=int(round(s["stroke_r"] * short)), scolor=s["scolor"], blend=s.get("blend", "normal"))
    base = {p: float(tpl["base"].get(p, 100.0 if p in ("sx", "sy", "opacity") else 0.0)) * _ratio(p, w, h) for p in ANIM_PROPS}
    preset = animation_keys(tpl.get("anim", {}), base, dur, w, h)
    own = tpl.get("keys", {}); effects = tpl.get("effects", [])
    scale = _fit_scale(list(own.values()) + [ks for e in effects for ks in (e.get("keys") or {}).values()], dur)
    for p in ANIM_PROPS:
        if own.get(p): keys = [dict(k, v=k["v"] * _ratio(p, w, h)) for k in _place(own[p], dur, scale)]     # recorded keys win over a preset
        else: keys = preset.get(p, [])
        clip["props"][p] = {"v": base[p], "k": keys}
    clip["effects"] = []
    for e in effects:
        e = copy.deepcopy(e); e["id"] = new_id()
        e["keys"] = {key: _place(ks, dur, scale) for key, ks in (e.get("keys") or {}).items() if ks}
        clip["effects"].append(e)


# ── custom effects travel inside the template ──
def _bundle(effects):
    from .fxpack.custom import _mcfx_path
    out = {}
    for e in effects:
        kind = e.get("type", "")
        if kind.startswith("custom:"):
            with open(_mcfx_path(kind[7:]), encoding="utf-8") as f: out[kind[7:]] = json.load(f)
    return out


def install_custom_fx(tpl):
    """Puts the carried effects into this computer's library. One of the same name that differs is kept, the new one is
    stored under another id. Every effect is compiled first, so a broken file installs nothing."""
    from .fxpack import custom as C
    todo = []
    for eid, data in (tpl.get("custom_fx") or {}).items():
        C.compile_effect(data.get("graph", {}), data.get("params", []))
        safe = re.sub(r"[^a-z0-9_]", "_", eid.lower()); new = safe
        if os.path.isfile(C._mcfx_path(safe)):
            with open(C._mcfx_path(safe), encoding="utf-8") as f: old = json.load(f)
            if (old.get("graph"), old.get("params")) != (data.get("graph"), data.get("params")):
                new = safe + "_" + hashlib.sha1(json.dumps(data, sort_keys=True).encode()).hexdigest()[:6]
        todo.append((eid, new, data))
    for eid, new, data in todo:
        if not os.path.isfile(C._mcfx_path(new)):
            C.save_effect(dict(data["meta"], id=new), data.get("params", []), data.get("graph", {}))
        if new != eid:
            for e in tpl["effects"]:
                if e.get("type") == "custom:" + eid: e["type"] = "custom:" + new
    if todo:
        C.load_all(); tpl["custom_fx"] = _bundle(tpl["effects"])
    return tpl


# ── files ──
def _file(name):
    safe = re.sub(r'[\\/:*?"<>|]', "_", name).strip(" .") or "template"
    return os.path.join(TEMPLATE_DIR, safe + EXT)


def save(tpl):
    os.makedirs(TEMPLATE_DIR, exist_ok=True); path = _file(tpl["name"]); tmp = path + ".part"
    with open(tmp, "w", encoding="utf-8") as f: json.dump(tpl, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)
    return path


def read(path):
    if os.path.getsize(path) > 5_000_000: raise ValueError("ไฟล์ใหญ่เกินกว่าจะเป็นเทมเพลต")
    with open(path, encoding="utf-8") as f: t = json.load(f)
    if not isinstance(t, dict) or t.get("type") != "minicut-subtemplate": raise ValueError("ไม่ใช่ไฟล์เทมเพลตซับของ MiniCut")
    probe = {"dur": 2.0, "props": {}}
    apply(probe, t, 1920, 1080)                       # refuse a file with missing parts
    return t


def import_file(path):
    t = install_custom_fx(read(path)); name = t["name"]; n = 2
    while os.path.exists(_file(t["name"])) or any(b["name"] == t["name"] for b in BUILTIN): t["name"] = "%s %d" % (name, n); n += 1
    save(t)
    return t


def delete(name):
    try: os.remove(_file(name))
    except OSError: pass


def all_templates():
    """[(template, built_in)]"""
    out = [(t, True) for t in BUILTIN]
    if os.path.isdir(TEMPLATE_DIR):
        for f in sorted(os.listdir(TEMPLATE_DIR)):
            if f.endswith(EXT):
                try: out.append((read(os.path.join(TEMPLATE_DIR, f)), False))
                except Exception as ex: print("[subtitles] template skipped:", f, ex)
    return out
