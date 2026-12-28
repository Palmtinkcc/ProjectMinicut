"""Every keyframed value of a clip (clip properties and effect parameters) as one list of "tracks", and their colours."""
import zlib
from ..shared.deps import *
from ..shared.core import *
from ..shared.theme import UI
from ..render.effects import FX


def prop_color(name):
    return UI[{"volume": "key_color_audio", "speed": "key_color_speed"}.get(name, "key_color_tf")]


def fx_colors(c):
    """{effect id: colour}: looks random, stays the same, and no two effects of one clip share a colour (up to 16 effects)."""
    pal = ["#34d399", "#a78bfa", "#fb923c", "#f87171", "#a3e635", "#e879f9", "#2dd4bf", "#c08457",
           "#f5f5f5", "#818cf8", "#15803d", "#9f1239", "#a8a29e", "#6d28d9", "#0f766e", "#b45309"]      # clearly different from each other and from the three kind colours
    out, used = {}, set()
    for e in c.get("effects", []):
        i = zlib.crc32(str(e["id"]).encode()) % len(pal)
        if len(used) >= len(pal): used = set()
        while i in used: i = (i + 1) % len(pal)
        used.add(i); out[e["id"]] = pal[i]
    return out


def _can_ease(v):
    return (isinstance(v, (int, float)) and not isinstance(v, bool)) or (isinstance(v, str) and QColor(v).isValid())


def tracks(c):
    """[(id, label, keys, colour)] of everything on the clip that has keyframes and can follow a curve."""
    out = []
    for name, lab in KEY_PROPS:
        ks = c.get("props", {}).get(name, {}).get("k")
        if ks: out.append((("p", name), lab, ks, prop_color(name)))
    cols = fx_colors(c)
    for e in c.get("effects", []):
        spec = FX.get(e.get("type")) or {}
        labels = {p[0]: p[1] for p in spec.get("params", [])}
        for key, ks in (e.get("keys") or {}).items():
            if ks and _can_ease(ks[0]["v"]):
                ks.sort(key=lambda k: k["t"])
                out.append((("fx", e["id"], key), f"{spec.get('title', e.get('type'))}: {labels.get(key, key)}", ks, cols[e["id"]]))
    return out


def segment(keys, lt):
    """Index of the segment at local time lt; before / after the keys: the first / last one. None with under 2 keys."""
    if len(keys) < 2: return None
    return max(0, min(len(keys) - 2, sum(1 for k in keys if k["t"] <= lt + 1e-6) - 1))


def time_colors(c):
    """{rounded key time: [colours at that time]} for the timeline diamonds."""
    out = {}
    def add(ks, col):
        for k in ks:
            cs = out.setdefault(round(float(k.get("t", 0)), 3), [])
            if col not in cs: cs.append(col)
    for name, pr in c.get("props", {}).items(): add(pr.get("k", []), prop_color(name))
    cols = fx_colors(c)
    for e in c.get("effects", []):
        for ks in (e.get("keys") or {}).values(): add(ks, cols[e["id"]])
    return out


def time_layers(c):
    """{rounded key time: [(track id, colour)]}: every keyframe that sits at that moment, front one first."""
    out = {}
    def add(tid, ks, col):
        for k in ks: out.setdefault(round(float(k.get("t", 0)), 3), []).append((tid, col))
    for name, pr in c.get("props", {}).items(): add(("p", name), pr.get("k", []), prop_color(name))
    cols = fx_colors(c)
    for e in c.get("effects", []):
        for key, ks in (e.get("keys") or {}).items(): add(("fx", e["id"], key), ks, cols[e["id"]])
    return out


def stack_offsets(n, height, size):
    """Vertical offsets of n stacked diamonds (front = lowest). Each one behind peeks out above; many keys peek less."""
    step = min(6.0, max(1.0, height - 2 * size) / max(1, n - 1))
    return [step * ((n - 1) / 2 - i) for i in range(n)]


def layer_keys(c, tid):
    if tid[0] == "p": return c["props"][tid[1]]["k"]
    return next(((e.get("keys") or {}).get(tid[2], []) for e in c.get("effects", []) if e["id"] == tid[1]), [])
