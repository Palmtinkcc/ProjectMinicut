"""Shared segmented bitonic sort pass builder for pixelsort and sortglitch."""
from .gl import Pass, _build_frag

_PREP = _build_frag("""uniform int u_vert, u_key, u_rev, u_N, u_s0, u_s1;
uniform float u_lo, u_hi;
float _key_val(vec4 c, float L) {
  if (u_key == 1) return floor(bgr2hsv(c.rgb).x * 180.0 + 0.5) / 180.0;
  if (u_key == 2) return c.b;
  return L;
}
void main() {
  ivec2 p = ivec2(gl_FragCoord.xy);
  int col = u_vert == 1 ? p.y : p.x;
  int row = u_vert == 1 ? p.x : p.y;
  if (col >= u_N) {
    o = vec4(1.0, float(col), 1e9, 0.0);
    return;
  }
  ivec2 sp = u_vert == 1 ? ivec2(row + u_s0, col) : ivec2(col, row + u_s0);
  vec4 c = texelFetch(u_in, sp, 0);
  float L = lum(c.rgb);
  bool sel = (L >= u_lo && L <= u_hi);
  bool is_start = (col == 0);
  if (!is_start) {
    ivec2 spp = u_vert == 1 ? ivec2(row + u_s0, col - 1) : ivec2(col - 1, row + u_s0);
    float Lp = lum(texelFetch(u_in, spp, 0).rgb);
    bool selp = (Lp >= u_lo && Lp <= u_hi);
    is_start = (sel != selp);
  }
  float kv = _key_val(c, L);
  float k2 = sel ? (u_rev == 1 ? (1.0 - kv) : kv) : (float(col) / float(u_N));
  o = vec4(k2 * 0.999, float(col), is_start ? float(col) : -1.0, sel ? 1.0 : 0.0);
}""")

_SEG = _build_frag("""uniform int u_vert, u_step, u_N;
void main() {
  ivec2 p = ivec2(gl_FragCoord.xy);
  int col = u_vert == 1 ? p.y : p.x;
  vec4 cur = texelFetch(u_in, p, 0);
  if (col < u_N && col >= u_step) {
    ivec2 q = u_vert == 1 ? ivec2(p.x, p.y - u_step) : ivec2(p.x - u_step, p.y);
    cur.z = max(cur.z, texelFetch(u_in, q, 0).z);
  }
  o = cur;
}""")

_BITONIC = _build_frag("""uniform int u_vert, u_k, u_j;
bool _less(vec4 a, vec4 b) {
  if (a.z != b.z) return a.z < b.z;
  if (a.x != b.x) return a.x < b.x;
  return a.y < b.y;
}
void main() {
  ivec2 p = ivec2(gl_FragCoord.xy);
  int col = u_vert == 1 ? p.y : p.x;
  int partner = col ^ u_j;
  ivec2 qp = u_vert == 1 ? ivec2(p.x, partner) : ivec2(partner, p.y);
  vec4 a = texelFetch(u_in, p, 0);
  vec4 b = texelFetch(u_in, qp, 0);
  bool asc = (col & u_k) == 0;
  bool pick_b = (col < partner) ? (asc ? _less(b, a) : _less(a, b))
                                : (asc ? _less(a, b) : _less(b, a));
  o = pick_b ? b : a;
}""")

_GATHER = _build_frag("""uniform sampler2D u_sort; uniform int u_vert, u_s0, u_s1;
void main() {
  ivec2 p = ivec2(gl_FragCoord.xy);
  int row = u_vert == 1 ? p.x : p.y;
  if (row < u_s0 || row >= u_s1) {
    o = texelFetch(u_in, p, 0);
    return;
  }
  ivec2 sp = u_vert == 1 ? ivec2(p.x - u_s0, p.y) : ivec2(p.x, p.y - u_s0);
  int oc = int(texelFetch(u_sort, sp, 0).y + 0.5);
  ivec2 src_p = u_vert == 1 ? ivec2(p.x, oc) : ivec2(oc, p.y);
  o = texelFetch(u_in, src_p, 0);
}""")

_KEY_MAP = {"lum": 0, "hue": 1, "red": 2}


def sort_band_passes(src_tgt, out_tgt, w, h, s0, s1, lo, hi, key, rev, vert, prefix="ps"):
    """Passes that segment-sort [s0:s1] of `src_tgt` along rows (vert=0) or cols (vert=1) into `out_tgt`."""
    N = h if vert else w
    M = s1 - s0
    P = 1 << max(1, (N - 1).bit_length())
    sz = (M, P) if vert else (P, M)
    tA, tB = prefix + "a", prefix + "b"
    ps = [Pass(_PREP, {
        "u_vert": 1 if vert else 0,
        "u_key": _KEY_MAP.get(key, 0),
        "u_rev": 1 if rev else 0,
        "u_N": N,
        "u_s0": int(s0),
        "u_s1": int(s1),
        "u_lo": float(lo),
        "u_hi": float(hi),
    }, {"u_in": src_tgt}, tA, size=sz, dt="f4")]
    cur, nxt = tA, tB
    step = 1
    while step < N:
        ps.append(Pass(_SEG, {"u_vert": 1 if vert else 0, "u_step": step, "u_N": N}, {"u_in": cur}, nxt, size=sz, dt="f4"))
        cur, nxt = nxt, cur
        step *= 2
    k = 2
    while k <= P:
        j = k >> 1
        while j >= 1:
            ps.append(Pass(_BITONIC, {"u_vert": 1 if vert else 0, "u_k": k, "u_j": j}, {"u_in": cur}, nxt, size=sz, dt="f4"))
            cur, nxt = nxt, cur
            j >>= 1
        k <<= 1
    ps.append(Pass(_GATHER, {"u_vert": 1 if vert else 0, "u_s0": int(s0), "u_s1": int(s1)}, {"u_in": src_tgt, "u_sort": cur}, out_tgt))
    return ps
