"""Square break 3D: picture breaks into squares that turn, shrink and fall away."""
import math
import numpy as np
from ..pool.gl import Pass, Built, prog, shaders

ID = "squarebreak"
SH = shaders(__file__)

_VERT = """#version 330
in vec2 a_pos;       // 0..1 unit corner
in vec4 a_box;       // x0, y0, x1, y1
in vec4 a_m0;        // M row 0 (a, b, tx), pad
in vec4 a_m1;        // M row 1 (c, d, ty), pad
in vec4 a_inv0;      // inv(M) row 0, alpha
in vec4 a_inv1;      // inv(M) row 1, pad
uniform vec2 u_size;
out vec3 v_inv0, v_inv1; out vec4 v_box; out float v_al;
void main() {
  vec2 sp = mix(a_box.xy, a_box.zw, a_pos);
  vec2 dp = vec2(dot(a_m0.xyz, vec3(sp, 1.0)), dot(a_m1.xyz, vec3(sp, 1.0)));
  v_inv0 = a_inv0.xyz;
  v_inv1 = a_inv1.xyz;
  v_box = a_box;
  v_al = a_inv0.w;
  gl_Position = vec4((dp + 0.5) / u_size * 2.0 - 1.0, 0.0, 1.0);
}
"""


def build(p, c, w, h, opaque):
    pr = prog(p, c)
    if pr <= 0.0:
        return Built([])
    nx = max(1, int(p["cols"]))
    s = w / float(nx)
    ny = int(math.ceil(h / s))
    r = np.random.default_rng(int(p["seed"]))
    order = []
    px, py = float(p["x"]) / 100.0, float(p["y"]) / 100.0
    for j in range(ny):
        for i in range(nx):
            dd = math.hypot((i + 0.5) / nx - px, ((j + 0.5) * s - h * py) / w)
            lp = max(0.0, min(1.0, (pr * 1.8 - dd * 0.9 - float(r.random()) * 0.25) / 0.8))
            order.append((lp, i, j, float(r.normal(0, 1))))
    inst = []
    fall = float(p["fall"]) / 100.0
    for lp, i, j, rv in sorted(order, key=lambda o: -o[0]):
        if lp >= 1.0:
            continue
        x0, y0 = int(i * s), int(j * s)
        x1, y1 = int(min(w, (i + 1) * s)) + 1, int(min(h, (j + 1) * s)) + 1
        if x1 <= x0 or y1 <= y0:
            continue
        if lp <= 0.0:
            M = np.array([[1.0, 0.0, 0.0], [0.0, 1.0, 0.0]], np.float64)
            al = 1.0
        else:
            cx, cy = (x0 + x1) * 0.5, (y0 + y1) * 0.5
            sc = 1.0 - lp * 0.7
            rot = math.radians(rv * 60.0 * lp)
            a, b = sc * math.cos(rot), sc * math.sin(rot)
            tx = (1.0 - a) * cx - b * cy + rv * lp * s * 0.8
            ty = b * cx + (1.0 - a) * cy + lp * lp * h * fall * (0.5 + 0.5 * abs(rv))
            M = np.array([[a, b, tx], [-b, a, ty]], np.float64)
            al = 1.0 - lp * 0.6
        det = M[0, 0] * M[1, 1] - M[0, 1] * M[1, 0]
        if abs(det) < 1e-9:
            continue
        r0 = [M[1, 1] / det, -M[0, 1] / det, (M[0, 1] * M[1, 2] - M[1, 1] * M[0, 2]) / det]
        r1 = [-M[1, 0] / det, M[0, 0] / det, (M[1, 0] * M[0, 2] - M[0, 0] * M[1, 2]) / det]
        inst.append([
            float(x0), float(y0), float(x1), float(y1),
            M[0, 0], M[0, 1], M[0, 2], 0.0,
            M[1, 0], M[1, 1], M[1, 2], 0.0,
            r0[0], r0[1], r0[2], al,
            r1[0], r1[1], r1[2], 0.0,
        ])
    if not inst:
        return Built([Pass(SH["clear"], {}, {}, "main")], alpha=True)
    vbo = np.array([0, 0, 1, 0, 0, 1, 1, 1], np.float32).tobytes()
    arr = np.array(inst, np.float32)
    draw = Pass(SH["piece"], {}, {"u_in": "in"}, "sbpm", dt="f2", geo={
        "vert": _VERT, "mode": "TRIANGLE_STRIP",
        "vbo": vbo, "vfmt": ("2f", ("a_pos",)),
        "ibo": arr.tobytes(), "ifmt": ("4f 4f 4f 4f 4f", ("a_box", "a_m0", "a_m1", "a_inv0", "a_inv1")),
        "count": len(inst), "clear": (0.0, 0.0, 0.0, 0.0), "blend": "over",
    })
    from ...render.glfx_lib import _UNPREM
    return Built([draw, Pass(_UNPREM, {}, {"u_in": "sbpm"}, "main")], alpha=True)
