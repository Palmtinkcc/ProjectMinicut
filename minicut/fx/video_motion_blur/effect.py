"""Video Motion Blur: blurs moving video parts along Farneback optical flow on GPU."""
import math
import cv2
import numpy as np
from ..pool.gl import Pass, Built, shaders
from ...render import effects as _E
from ...render.fxpack.motion import _flow

ID = "video_motion_blur"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    s = float(p["strength"]) / 100.0
    if s <= 0.01:
        return Built([])
    nb = getattr(_E._NB, "fn", None)
    if nb is None:
        return Built([])
    step = getattr(_E._NB, "step", 1.0 / 30.0)
    try:
        a = nb(-step)
        b = nb(step)
    except Exception:
        return Built([])
    if a is None or b is None or a.shape[:2] != b.shape[:2]:
        return Built([])
    ah, aw = a.shape[:2]
    sc = min(1.0, 320.0 / max(ah, aw))
    sw, sh = max(8, int(aw * sc)), max(8, int(ah * sc))
    flow = _flow(a, b, (getattr(_E._NB, "key", None), sw, sh), sw, sh)
    if float(p["smooth"]) > 0.0:
        flow = cv2.GaussianBlur(flow, (0, 0), float(p["smooth"]) / 100.0 * 3.0 + 0.01)
    # Flow in full-res pixels per frame (half of two-frame delta)
    fx = flow[..., 0] * (float(w) / float(sw)) * 0.5
    fy = flow[..., 1] * (float(h) / float(sh)) * 0.5
    mag = np.hypot(fx, fy) * s
    mx_ = float(mag.max())
    if mx_ < 0.4:
        return Built([])
    n = int(min(max(3, int(p["quality"])), max(3, math.ceil(mx_) + 1)))
    if getattr(c, "fast", False):
        n = min(n, 5)
    max_v = max(1.0, float(max(np.max(np.abs(fx)), np.max(np.abs(fy)))))
    # Pack normalized flow into (sh, sw, 3) uint8 texture (B=fx, G=fy, R=0)
    enc = np.empty((sh, sw, 3), np.uint8)
    enc[..., 0] = np.clip((fx / max_v * 0.5 + 0.5) * 255.0 + 0.5, 0, 255).astype(np.uint8)
    enc[..., 1] = np.clip((fy / max_v * 0.5 + 0.5) * 255.0 + 0.5, 0, 255).astype(np.uint8)
    enc[..., 2] = 0
    return Built([Pass(SH["main"], {
        "u_s": s,
        "u_max_v": max_v,
        "u_n": n,
    }, {"u_in": "in", "u_flow": "vmb_flow"}, "main")], alpha=False, extra={"vmb_flow": enc})
