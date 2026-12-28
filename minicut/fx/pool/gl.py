"""What every GPU effect imports.

    from ..pool.gl import Pass, Built, gauss_chain, shaders

Pass, Built      one shader pass / the list of passes of one effect (render/glfx.py)
gauss_chain      the Gaussian blur as passes on a shrunken copy (render/glfx_lib.py)
shaders(__file__) loads every *.frag next to the effect and returns {"file name without .frag": shader source}.
                 A line  //#use sampling  at the top of a .frag adds pool/glsl/sampling.glsl in front of it
                 (texel fetch with OpenCV-style borders, bilinear sampling, a safe modulo). Add more files to pool/glsl/ for code that
                 several effects need, and name them in //#use lines.
"""
import glob, math, os, re

from ...render.glfx import Pass, Built
from ...render.glfx_lib import gauss_chain, down_pass, _fs
from ...shared.deps import QColor

_GLSL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "glsl")
_USE = re.compile(r"^//#use\s+(\w+)\s*$", re.M)

BLEND_MODES = {"over": 0, "behind": 1, "replace": 2, "add": 3, "screen": 4, "multiply": 5, "overlay": 6}
ALPHA_BLEND_MODES = frozenset({"behind", "replace", "add", "screen"})


def _glsl(name):
    with open(os.path.join(_GLSL, name + ".glsl"), encoding="utf-8") as f: return f.read()


def _build_frag(text):
    pre = "".join(_glsl(n) for n in _USE.findall(text))
    return _fs(pre + _USE.sub("", text))


def shaders(effect_file):
    out = {}
    for path in sorted(glob.glob(os.path.join(os.path.dirname(os.path.abspath(effect_file)), "*.frag"))):
        with open(path, encoding="utf-8") as f: text = f.read()
        out[os.path.splitext(os.path.basename(path))[0]] = _build_frag(text)
    return out


def bgr(col):
    """QColor / hex string -> (B, G, R) floats in 0..1."""
    q = QColor(col)
    return (q.blueF(), q.greenF(), q.redF())


def prog(p, c, key="progress"):
    """0..1 wipe progress matching fxpack/kit.py:prog."""
    a = float(p.get("anim", 0.0))
    keyed = bool(getattr(c, "progress_keyframed", False)) and key == "progress"
    if a > 0 and not keyed:
        v = min(1.0, max(0.0, (c.lt - float(p.get("delay", 0.0))) / a))
    else:
        v = float(p.get(key, 50.0)) / 100.0
    return float(1.0 - v if p.get("reverse") else v)


def xform(w, h, tx=0.0, ty=0.0, rot=0.0, sc=1.0, cx=0.5, cy=0.5):
    """2x3 affine matrix matching fxpack/kit.py:xform (pure Python/math)."""
    ang = math.radians(-float(rot))
    a = float(sc) * math.cos(ang)
    b = float(sc) * math.sin(ang)
    px, py = w * float(cx), h * float(cy)
    return ((a, b, (1.0 - a) * px - b * py + float(tx)),
            (-b, a, b * px + (1.0 - a) * py + float(ty)))


_AFFINE_FRAG = _build_frag("""//#use sampling
uniform vec3 u_r0, u_r1;
void main() {
  vec2 xy = floor(gl_FragCoord.xy);
  vec2 s = vec2(dot(u_r0, vec3(xy, 1.0)), dot(u_r1, vec3(xy, 1.0)));
  o = bil_clear(s);
}""")


def affine_matrix_pass(M):
    """Built single-pass warpAffine with BORDER_CONSTANT (0,0,0,0) for a 2x3 matrix M."""
    (a, b, tx), (c, d, ty) = M
    det = a * d - b * c
    if abs(det) < 1e-12: return None
    r0 = (d / det, -b / det, (b * ty - d * tx) / det)
    r1 = (-c / det, a / det, (c * tx - a * ty) / det)
    return Built([Pass(_AFFINE_FRAG, {"u_r0": r0, "u_r1": r1})], alpha=True)


def affine_pass(w, h, tx=0.0, ty=0.0, rot=0.0, sc=1.0, cx=0.5, cy=0.5):
    """Built single-pass _tf / xform + warpAffine."""
    return affine_matrix_pass(xform(w, h, tx, ty, rot, sc, cx, cy))


_BARREL_FRAG = _build_frag("""//#use sampling
uniform float u_k1, u_k2, u_sc;
void main() {
  vec2 xy = floor(gl_FragCoord.xy);
  vec2 c = u_in_sz * 0.5;
  float hh = u_in_sz.y * 0.5;
  vec2 n = (xy - c) / hh;
  float r2 = dot(n, n);
  float f = (1.0 + u_k1 * r2 + u_k2 * r2 * r2) * u_sc;
  o = bil_clear(n * f * hh + c);
}""")


def barrel_pass(k1, k2=0.0, scale=1.0):
    """Built single-pass barrel/pincushion distortion matching fxpack/warp.py:_barrel + remap_clear."""
    return Built([Pass(_BARREL_FRAG, {"u_k1": float(k1), "u_k2": float(k2), "u_sc": float(scale)})], alpha=True)


_EDGE_PREP = _build_frag("""void main() {
  vec4 c = texture(u_in, v_uv);
  o = vec4(lum(c.rgb) * c.a, 0.0, 0.0, 1.0);
}""")

_EDGE_SOBEL = _build_frag("""//#use sampling
float _v(ivec2 p) { return fetch101(p).r; }
void main() {
  ivec2 p = ivec2(gl_FragCoord.xy);
  float gx = (_v(p + ivec2(1, -1)) - _v(p + ivec2(-1, -1)))
           + 2.0 * (_v(p + ivec2(1, 0)) - _v(p + ivec2(-1, 0)))
           + (_v(p + ivec2(1, 1)) - _v(p + ivec2(-1, 1)));
  float gy = (_v(p + ivec2(-1, 1)) - _v(p + ivec2(-1, -1)))
           + 2.0 * (_v(p + ivec2(0, 1)) - _v(p + ivec2(0, -1)))
           + (_v(p + ivec2(1, 1)) - _v(p + ivec2(1, -1)));
  o = vec4(clamp(sqrt(gx * gx + gy * gy) * 2.0, 0.0, 1.0), 0.0, 0.0, 1.0);
}""")


def edges_passes(w, h, width, k, src="in", prefix="ed", out="edges"):
    """Passes matching fxpack/kit.py:edges (luminance * alpha -> optional Gaussian -> 3x3 Sobel)."""
    passes = [Pass(_EDGE_PREP, {}, {"u_in": src}, prefix + "g", dt="f2")]
    cur = prefix + "g"
    s = max(0.5, float(width) * float(k) * 0.7)
    if s > 0.6:
        ps, cur, _ = gauss_chain(w, h, s, s, src=cur, prefix=prefix + "b", shrink=False)
        for q in ps: q.dt = "f2"
        passes.extend(ps)
    passes.append(Pass(_EDGE_SOBEL, {}, {"u_in": cur}, out, dt="f2"))
    return passes


_DILATE_FRAG = _build_frag("""//#use sampling
uniform ivec2 u_dir; uniform int u_r;
void main() {
  ivec2 p = ivec2(gl_FragCoord.xy);
  float m = 0.0;
  for (int i = -u_r; i <= u_r; i++) m = max(m, fetch_clear(p + u_dir * i).r);
  o = vec4(m, 0.0, 0.0, 1.0);
}""")


def dilate_passes(src, radius, prefix="dl"):
    """Separable 2-pass max dilation on the .r channel (matches cv2.dilate on 0..1 float)."""
    r = int(radius)
    if r <= 0:
        return [], src
    return [
        Pass(_DILATE_FRAG, {"u_dir": (1, 0), "u_r": r}, {"u_in": src}, prefix + "x", dt="f2"),
        Pass(_DILATE_FRAG, {"u_dir": (0, 1), "u_r": r}, {"u_in": prefix + "x"}, prefix + "y", dt="f2"),
    ], prefix + "y"


_SHADOW_FIN = _build_frag("""//#use blend
uniform sampler2D u_sh; uniform vec3 u_col; uniform float u_op, u_gain;
void main() {
  vec4 c = texture(u_in, v_uv);
  float al = clamp(texture(u_sh, v_uv).r * u_gain, 0.0, 1.0);
  o = blend_fx(c, u_col, al, 1, u_op);
}""")


def shadow_under_pass(sh_tgt, col, opacity, gain=1.0, out="main"):
    """Composite a shadow alpha target behind the picture (matches strokes._shadow_under)."""
    return Pass(_SHADOW_FIN, {"u_col": bgr(col), "u_op": float(opacity), "u_gain": float(gain)},
                {"u_in": "in", "u_sh": sh_tgt}, out)


_QUAD_VTX = None


def _quad_vbo():
    global _QUAD_VTX
    if _QUAD_VTX is None:
        import numpy as np
        _QUAD_VTX = np.array([-1, -1, 1, -1, -1, 1, 1, 1], np.float32).tobytes()
    return _QUAD_VTX


_DISC_VERT = """#version 330
in vec2 a_pos;
in vec4 a_inst;   // cx, cy, rad, pad
in vec4 a_col;    // b, g, r, a
uniform vec2 u_size;
out vec2 v_loc; out float v_rad; out vec4 v_col;
void main() {
  float pad = a_inst.z + 1.0;
  v_loc = a_pos * pad;
  v_rad = a_inst.z;
  v_col = a_col;
  vec2 p = a_inst.xy + v_loc;
  gl_Position = vec4(p / u_size * 2.0 - 1.0, 0.0, 1.0);
}
"""

_DISC_FRAG = _build_frag("""in vec2 v_loc; in float v_rad; in vec4 v_col;
void main() {
  float aa = clamp(v_rad + 0.5 - length(v_loc), 0.0, 1.0);
  if (aa <= 0.0) discard;
  o = vec4(v_col.rgb * aa, v_col.a * aa);
}""")

_LINE_VERT = """#version 330
in vec2 a_pos;    // x in [-1,1], y in [-1,1]
in vec4 a_seg;    // x0, y0, x1, y1
in vec4 a_col;    // b, g, r, half_width
uniform vec2 u_size;
out vec2 v_loc; out float v_hlen, v_hw; out vec3 v_col;
void main() {
  vec2 d = a_seg.zw - a_seg.xy;
  float ln = length(d);
  vec2 u = ln > 1e-5 ? d / ln : vec2(1.0, 0.0);
  vec2 n = vec2(-u.y, u.x);
  float hw = max(0.5, a_col.w);
  float pad = hw + 0.85;
  float hl = ln * 0.5;
  vec2 mid = (a_seg.xy + a_seg.zw) * 0.5;
  v_loc = vec2(a_pos.x * (hl + pad), a_pos.y * pad);
  v_hlen = hl;
  v_hw = hw;
  v_col = a_col.rgb;
  vec2 p = mid + u * v_loc.x + n * v_loc.y;
  gl_Position = vec4(p / u_size * 2.0 - 1.0, 0.0, 1.0);
}
"""

_LINE_FRAG = _build_frag("""in vec2 v_loc; in float v_hlen, v_hw; in vec3 v_col;
void main() {
  vec2 q = vec2(max(0.0, abs(v_loc.x) - v_hlen), abs(v_loc.y));
  float aa = clamp(v_hw + 0.5 - length(q), 0.0, 1.0);
  if (aa <= 0.0) discard;
  o = vec4(v_col * aa, aa);
}""")


def disc_pass(inst_data, count, out="cv", blend="add", clear=(0.0, 0.0, 0.0, 0.0), dt="f2"):
    """Instanced anti-aliased disc pass. inst_data: float32 array shape (count, 8) = [cx, cy, rad, 0, b, g, r, a]."""
    import numpy as np
    arr = np.ascontiguousarray(inst_data, np.float32)
    return Pass(_DISC_FRAG, {}, {}, out, dt=dt, geo={
        "vert": _DISC_VERT, "mode": "TRIANGLE_STRIP",
        "vbo": _quad_vbo(), "vfmt": ("2f", ("a_pos",)),
        "ibo": arr.tobytes(), "ifmt": ("4f 4f", ("a_inst", "a_col")),
        "count": int(count), "clear": clear, "blend": blend,
    })


def line_pass(seg_data, count, out="cv", blend="add", clear=None, dt="f2"):
    """Instanced anti-aliased line segment pass. seg_data: float32 array shape (count, 8) = [x0, y0, x1, y1, b, g, r, half_w]."""
    import numpy as np
    arr = np.ascontiguousarray(seg_data, np.float32)
    return Pass(_LINE_FRAG, {}, {}, out, dt=dt, geo={
        "vert": _LINE_VERT, "mode": "TRIANGLE_STRIP",
        "vbo": _quad_vbo(), "vfmt": ("2f", ("a_pos",)),
        "ibo": arr.tobytes(), "ifmt": ("4f 4f", ("a_seg", "a_col")),
        "count": int(count), "clear": clear, "blend": blend,
    })


_PART_FIN = _build_frag("""//#use blend
uniform sampler2D u_cv, u_gl; uniform int u_mode; uniform float u_op, u_gmul;
void main() {
  vec4 base = texture(u_in, v_uv);
  vec3 lay = clamp(texture(u_cv, v_uv).rgb + texture(u_gl, v_uv).rgb * u_gmul, 0.0, 1.5);
  o = blend_fx(base, lay, 1.0, u_mode, u_op);
}""")


def particle_fin_passes(w, h, k, cv_tgt, glow_sigma, mode, opacity, gmul=1.6, prefix="ptg"):
    """Glow + blend_fx passes matching fxpack/particle.py:_fin."""
    ps = []
    sig = max(0.4, float(glow_sigma) * float(k))
    g_ps, g_tgt, _ = gauss_chain(w, h, sig, sig, src=cv_tgt, prefix=prefix)
    for q in g_ps:
        q.dt = "f2"
    ps.extend(g_ps)
    ps.append(Pass(_PART_FIN, {
        "u_mode": BLEND_MODES.get(mode, 3),
        "u_op": float(opacity),
        "u_gmul": float(gmul),
    }, {"u_in": "in", "u_cv": cv_tgt, "u_gl": g_tgt}, "main"))
    return ps


_REP_VERT = """#version 330
in vec2 a_pos;      // 0..1 corner
in vec4 a_m0;       // M row 0 (a, b, tx), fade
in vec4 a_m1;       // M row 1 (c, d, ty), pad
in vec4 a_inv0;     // inv(M) row 0, pad
in vec4 a_inv1;     // inv(M) row 1, pad
uniform vec2 u_in_sz, u_size;
out vec3 v_inv0, v_inv1; out float v_fade;
void main() {
  vec2 sp = mix(vec2(-1.0), u_in_sz + 1.0, a_pos);
  vec2 dp = vec2(dot(a_m0.xyz, vec3(sp, 1.0)), dot(a_m1.xyz, vec3(sp, 1.0)));
  v_inv0 = a_inv0.xyz;
  v_inv1 = a_inv1.xyz;
  v_fade = a_m0.w;
  gl_Position = vec4((dp + 0.5) / u_size * 2.0 - 1.0, 0.0, 1.0);
}
"""

_REP_FRAG = _build_frag("""//#use sampling
in vec3 v_inv0, v_inv1; in float v_fade;
void main() {
  vec2 xy = floor(gl_FragCoord.xy);
  vec2 s = vec2(dot(v_inv0, vec3(xy, 1.0)), dot(v_inv1, vec3(xy, 1.0)));
  vec4 c = bil_clear(s);
  float a = c.a * v_fade;
  if (a <= 0.0) discard;
  o = vec4(c.rgb * a, a);
}""")


def repeat_quads_passes(items):
    """Instanced affine-copy stack (items = [(M_2x3, fade), ...], bottom-first) -> [draw, unpremul]."""
    import numpy as np
    rows = []
    for M, fade in items:
        (a, b, tx), (c, d, ty) = M
        det = a * d - b * c
        if abs(det) < 1e-12:
            continue
        r0 = (d / det, -b / det, (b * ty - d * tx) / det)
        r1 = (-c / det, a / det, (c * tx - a * ty) / det)
        rows.append([a, b, tx, float(fade), c, d, ty, 0.0, r0[0], r0[1], r0[2], 0.0, r1[0], r1[1], r1[2], 0.0])
    if not rows:
        return []
    vbo = np.array([0, 0, 1, 0, 0, 1, 1, 1], np.float32).tobytes()
    arr = np.array(rows, np.float32)
    draw = Pass(_REP_FRAG, {}, {"u_in": "in"}, "rppm", dt="f2", geo={
        "vert": _REP_VERT, "mode": "TRIANGLE_STRIP",
        "vbo": vbo, "vfmt": ("2f", ("a_pos",)),
        "ibo": arr.tobytes(), "ifmt": ("4f 4f 4f 4f", ("a_m0", "a_m1", "a_inv0", "a_inv1")),
        "count": len(rows), "clear": (0.0, 0.0, 0.0, 0.0), "blend": "over",
    })
    from ...render.glfx_lib import _UNPREM
    return [draw, Pass(_UNPREM, {}, {"u_in": "rppm"}, "main")]
