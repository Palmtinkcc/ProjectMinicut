"""Keyframes when a clip is cut: each piece keeps the animation it showed before the cut."""
from ..shared.core import prop_at
from .effects import _effect_param_value


def _lerp(a, b, t): return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)


def _part(ease, u0, u1):
    """The easing curve of the part u0..u1 (time fractions) of an eased segment, scaled back to 0..1."""
    if u0 <= 0 and u1 >= 1: return list(ease)
    x1, y1, x2, y2 = ease
    pts = [(0.0, 0.0), (x1, y1), (x2, y2), (1.0, 1.0)]

    def param(u):                                  # curve parameter whose x is u (x only grows)
        lo, hi = 0.0, 1.0
        for _ in range(50):
            m = (lo + hi) / 2; n = 1 - m
            if 3 * n * n * m * x1 + 3 * n * m * m * x2 + m ** 3 < u: lo = m
            else: hi = m
        return (lo + hi) / 2

    def split(p, t):                               # de Casteljau
        a, b, c = _lerp(p[0], p[1], t), _lerp(p[1], p[2], t), _lerp(p[2], p[3], t)
        d, e = _lerp(a, b, t), _lerp(b, c, t); m = _lerp(d, e, t)
        return [p[0], a, d, m], [m, e, c, p[3]]

    t1 = param(u1) if u1 < 1 else 1.0
    if t1 < 1: pts = split(pts, t1)[0]
    if u0 > 0: pts = split(pts, (param(u0) / t1) if t1 > 0 else 0.0)[1]
    (ax, ay), (bx, by) = pts[0], pts[3]
    w, h = bx - ax, by - ay
    if w < 1e-9 or abs(h) < 1e-6: return [0, 0, 1, 1]      # flat part: nothing to scale
    return [(pts[1][0] - ax) / w, (pts[1][1] - ay) / h, (pts[2][0] - ax) / w, (pts[2][1] - ay) / h]


def _slice(ks, val, a, b):
    """Keys of the part a..b of one track (val(t) = its value at t); time a becomes 0."""
    ks = sorted(ks, key=lambda k: float(k.get("t", 0)))
    if b <= ks[0]["t"] or a >= ks[-1]["t"]:        # the value does not change here: one key holds it
        return [dict(ks[0] if b <= ks[0]["t"] else ks[-1], t=0.0)]
    times = sorted({a, b} & {k["t"] for k in ks} | {k["t"] for k in ks if a < k["t"] < b}
                   | {t for t in (a, b) if ks[0]["t"] < t < ks[-1]["t"]})
    out = []
    for i, t in enumerate(times):
        src = next((k for k in reversed(ks) if k["t"] <= t), ks[0])
        k = dict(src, t=t - a, v=val(t))
        j = next((j for j in range(len(ks) - 1) if ks[j]["t"] <= t < ks[j + 1]["t"]), None)
        if j is not None and i + 1 < len(times):
            p, q = ks[j], ks[j + 1]; span = q["t"] - p["t"]
            k["e"] = _part(p.get("e", [0, 0, 1, 1]), (t - p["t"]) / span, (times[i + 1] - p["t"]) / span)
        out.append(k)
    return out


def cut_effect_keys(clip, a, b):
    """Keep the part a..b (clip-local seconds) of every effect keyframe track of `clip`; time a becomes 0."""
    for e in clip.get("effects", []):
        tracks = e.get("keys") or {}
        for key, ks in list(tracks.items()):
            if ks: tracks[key] = _slice(ks, lambda t, e=e, key=key: _effect_param_value(e, key, t, None), a, b)


def cut_prop_keys(clip, a, b):
    """The same for the clip's own properties (position, volume, speed ...)."""
    for name, pr in clip["props"].items():
        if pr["k"]:
            src = {"props": {name: dict(pr)}}          # reads the uncut track while pr is replaced
            pr["k"] = _slice(src["props"][name]["k"], lambda t: prop_at(src, name, t), a, b)


def cut_keys(clip, a, b):
    """Every keyframe track of the clip: keep the part a..b (clip-local seconds before the cut); time a becomes 0."""
    cut_prop_keys(clip, a, b); cut_effect_keys(clip, a, b)

