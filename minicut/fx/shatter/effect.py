"""Shatter: Voronoi glass fragments blasted outward as instanced rotated quads."""
import math
import numpy as np
from ..pool.gl import Pass, Built, prog, shaders

ID = "shatter"
SH = shaders(__file__)

_VERT = """#version 330
in vec2 a_pos;       // 0..1 unit corner
in vec4 a_box;       // x0, y0, x1, y1 (source pixel bounds)
in vec4 a_m0;        // M row 0 (a, b, tx), w_pad
in vec4 a_m1;        // M row 1 (c, d, ty), piece_id
in vec4 a_inv0;      // inv(M) row 0, alpha
in vec4 a_inv1;      // inv(M) row 1, pad
uniform vec2 u_size;
out vec3 v_inv0, v_inv1; out float v_id, v_al;
void main() {
  vec2 sp = mix(a_box.xy, a_box.zw, a_pos);
  vec2 dp = vec2(dot(a_m0.xyz, vec3(sp, 1.0)), dot(a_m1.xyz, vec3(sp, 1.0)));
  v_inv0 = a_inv0.xyz;
  v_inv1 = a_inv1.xyz;
  v_id = a_m1.w;
  v_al = a_inv0.w;
  gl_Position = vec4((dp + 0.5) / u_size * 2.0 - 1.0, 0.0, 1.0);
}
"""


def build(p, c, w, h, opaque):
    pr = prog(p, c)
    if pr <= 0.0:
        return Built([])
    n = int(p["pieces"])
    r = np.random.default_rng(int(p["seed"]))
    sites = np.stack([r.random(n) * w, r.random(n) * h], 1).astype(np.float32)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    dx = xx[..., None] - sites[None, None, :, 0]
    dy = yy[..., None] - sites[None, None, :, 1]
    lab = np.argmin(dx * dx + dy * dy, axis=2)
    cx0, cy0 = w * float(p["x"]) / 100.0, h * float(p["y"]) / 100.0
    diag = math.hypot(w, h)
    items = []
    for i in range(n):
        m = lab == i
        cr = m.sum(1)
        if not cr.any():
            continue
        cc = m.sum(0)
        cnt = int(cr.sum())
        rows = np.flatnonzero(cr)
        cols = np.flatnonzero(cc)
        cx = float((cc * np.arange(w)).sum() / cnt)
        cy = float((cr * np.arange(h)).sum() / cnt)
        dd = math.hypot(cx - cx0, cy - cy0) / diag
        lp = max(0.0, min(1.0, (pr * 1.6 - dd * 0.9 - float(r.random()) * 0.2) / 0.7))
        items.append((lp, i, cx, cy, (int(cols[0]), int(rows[0]), int(cols[-1]) + 1, int(rows[-1]) + 1)))
    inst = []
    for lp, i, cx, cy, (x0, y0, x1, y1) in sorted(items, key=lambda o: -o[0]):
        if lp >= 1.0:
            continue
        if lp <= 0.0:
            M = np.array([[1.0, 0.0, 0.0], [0.0, 1.0, 0.0]], np.float64)
            al = 1.0
        else:
            ang_out = math.atan2(cy - cy0, cx - cx0)
            rot = math.radians(-float(r.normal(0, 90)) * lp)
            sc = 1.0 - lp * 0.5
            a = sc * math.cos(rot)
            b = sc * math.sin(rot)
            tx = (1.0 - a) * cx - b * cy + math.cos(ang_out) * lp * w * float(p["power"]) / 100.0 * 0.5
            ty = b * cx + (1.0 - a) * cy + math.sin(ang_out) * lp * h * float(p["power"]) / 100.0 * 0.5 + lp * lp * h * float(p["fall"]) / 100.0
            M = np.array([[a, b, tx], [-b, a, ty]], np.float64)
            al = 1.0 - lp
        det = M[0, 0] * M[1, 1] - M[0, 1] * M[1, 0]
        if abs(det) < 1e-9:
            continue
        r0 = [M[1, 1] / det, -M[0, 1] / det, (M[0, 1] * M[1, 2] - M[1, 1] * M[0, 2]) / det]
        r1 = [-M[1, 0] / det, M[0, 0] / det, (M[1, 0] * M[0, 2] - M[0, 0] * M[1, 2]) / det]
        inst.append([
            float(x0 - 1), float(y0 - 1), float(x1 + 1), float(y1 + 1),
            M[0, 0], M[0, 1], M[0, 2], 0.0,
            M[1, 0], M[1, 1], M[1, 2], float(i),
            r0[0], r0[1], r0[2], al,
            r1[0], r1[1], r1[2], 0.0,
        ])
    if not inst:
        return Built([Pass(SH["clear"], {}, {}, "main")], alpha=True)
    vbo = np.array([0, 0, 1, 0, 0, 1, 1, 1], np.float32).tobytes()
    arr = np.array(inst, np.float32)
    sx_pad = tuple(sites[:, 0].tolist()) + (0.0,) * (60 - n)
    sy_pad = tuple(sites[:, 1].tolist()) + (0.0,) * (60 - n)
    draw = Pass(SH["piece"], {"u_n": n, "u_sx": sx_pad, "u_sy": sy_pad}, {"u_in": "in"}, "shpm", dt="f2", geo={
        "vert": _VERT, "mode": "TRIANGLE_STRIP",
        "vbo": vbo, "vfmt": ("2f", ("a_pos",)),
        "ibo": arr.tobytes(), "ifmt": ("4f 4f 4f 4f 4f", ("a_box", "a_m0", "a_m1", "a_inv0", "a_inv1")),
        "count": len(inst), "clear": (0.0, 0.0, 0.0, 0.0), "blend": "over",
    })
    from ...render.glfx_lib import _UNPREM
    return Built([draw, Pass(_UNPREM, {}, {"u_in": "shpm"}, "main")], alpha=True)
