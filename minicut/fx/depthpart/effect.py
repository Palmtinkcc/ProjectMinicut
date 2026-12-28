"""Depth particles: vertex-shader texture-sampled parallax particles with glow."""
import numpy as np
from ..pool.gl import Pass, Built, particle_fin_passes, shaders, bgr, _quad_vbo

ID = "depthpart"
SH = shaders(__file__)

_VERT = """#version 330
in vec2 a_pos;
in vec4 a_seed;   // x0, y0, ph, 0
uniform sampler2D u_in; uniform vec2 u_in_sz, u_size;
uniform float u_t, u_sz; uniform int u_from; uniform vec3 u_col;
out vec2 v_loc; out float v_rad; out vec3 v_col;
float lum(vec3 c) { return dot(c, vec3(0.114, 0.587, 0.299)); }
void main() {
  ivec2 si = clamp(ivec2(a_seed.xy), ivec2(0), ivec2(u_in_sz) - 1);
  vec3 sc = texelFetch(u_in, si, 0).rgb;
  float d = lum(sc);
  float x = mod(a_seed.x + sin(u_t + a_seed.z) * u_size.x * 0.05 * (0.3 + d), u_size.x);
  float y = mod(a_seed.y - u_t * u_size.y * 0.05 * (0.3 + d), u_size.y);
  float rad = max(1.0, floor(u_sz * (0.3 + d * 1.4)));
  float pad = rad + 1.0;
  v_loc = a_pos * pad;
  v_rad = rad;
  v_col = u_from == 1 ? sc * (0.6 + 0.6 * d) : u_col * (0.4 + 0.6 * d);
  vec2 p = vec2(x + 0.5, y + 0.5) + v_loc;
  gl_Position = vec4(p / u_size * 2.0 - 1.0, 0.0, 1.0);
}
"""


def build(p, c, w, h, opaque):
    op = float(p["opacity"]) / 100.0
    if op <= 0.0:
        return Built([])
    r = np.random.default_rng(int(p["seed"]))
    n = int(p["count"])
    arr = np.empty((n, 4), np.float32)
    arr[:, 0] = r.random(n) * w
    arr[:, 1] = r.random(n) * h
    arr[:, 2] = r.random(n) * 6.28
    arr[:, 3] = 0.0
    draw = Pass(SH["disc"], {
        "u_t": c.lt * float(p["speed"]),
        "u_sz": max(1.0, float(p["size"]) * c.k),
        "u_from": 1 if p["from_picture"] else 0,
        "u_col": bgr(p["color"]),
    }, {"u_in": "in"}, "dpcv", dt="f2", geo={
        "vert": _VERT, "mode": "TRIANGLE_STRIP",
        "vbo": _quad_vbo(), "vfmt": ("2f", ("a_pos",)),
        "ibo": arr.tobytes(), "ifmt": ("4f", ("a_seed",)),
        "count": n, "clear": (0.0, 0.0, 0.0, 0.0), "blend": "add",
    })
    ps = [draw] + particle_fin_passes(w, h, c.k, "dpcv", 2.5, p["mode"], op, prefix="dpg")
    return Built(ps, alpha=(p["mode"] in ("behind", "replace", "add", "screen")))
