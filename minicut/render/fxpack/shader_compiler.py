"""Uber-Shader Graph Compiler & Multi-Pass Pipeline for MiniCut Shader Nodes.

Pipeline:
  1. DAG Validation & Topological Sort
  2. Dead Code Elimination (DCE) from Final Output (or active Viewer node)
  3. AST -> GLSL (#version 330) Single-Pass Uber-Shader Code Generation
     - Polymorphic implicit type casting (float <-> vec2 <-> vec3 <-> color/vec4)
     - Linear color space inside graph (sRGB BGRA -> Linear RGBA -> sRGB BGRA)
     - Dynamic Uniforms (sliders/keyframes update uniforms without recompiling)
  4. Multi-Pass & Ping-Pong Buffer Split for Spatial Filters & Temporal nodes
"""
import math, re, time
from collections import deque
import numpy as np

from .shader_nodes import SHADER_NODE_TYPES

_GLSL_COMMON = """#version 330
in vec2 v_uv;
out vec4 o;
uniform vec2 u_size;
uniform vec2 u_res;
uniform float u_aspect;
uniform float u_time;
uniform float u_frame;
uniform float u_progress;
uniform float u_audio_bass;
uniform float u_audio_mid;
uniform float u_audio_treble;
uniform float u_audio_all;
uniform sampler2D u_in;
uniform sampler2D u_orig;
uniform sampler2D u_bg;
uniform sampler2D u_prev;

vec3 _srgb2lin(vec3 c) { return pow(max(c, vec3(0.0)), vec3(2.2)); }
vec3 _lin2srgb(vec3 c) { return pow(max(c, vec3(0.0)), vec3(1.0 / 2.2)); }
vec4 _sample_lin(sampler2D t, vec2 uv) {
    vec4 s = texture(t, clamp(uv, vec2(0.0), vec2(1.0)));
    return vec4(_srgb2lin(s.bgr), s.a);
}
vec4 _sample_pm(sampler2D t, vec2 uv) {
    vec4 s = _sample_lin(t, uv);
    return vec4(s.rgb * s.a, s.a);
}
vec4 _unpremul(vec4 pm) {
    return vec4(pm.a > 1e-5 ? pm.rgb / pm.a : vec3(0.0), clamp(pm.a, 0.0, 1.0));
}
float _lum(vec3 c) { return dot(c, vec3(0.299, 0.587, 0.114)); }

vec3 _rgb2hsv(vec3 c) {
    float mx = max(c.r, max(c.g, c.b)), mn = min(c.r, min(c.g, c.b)), d = mx - mn, h = 0.0;
    if (d > 1e-6) {
        if (mx == c.r) h = mod((c.g - c.b) / d, 6.0);
        else if (mx == c.g) h = (c.b - c.r) / d + 2.0;
        else h = (c.r - c.g) / d + 4.0;
        h /= 6.0;
    }
    return vec3(h, mx > 1e-6 ? d / mx : 0.0, mx);
}
vec3 _hsv2rgb(vec3 hsv) {
    vec3 rgb = clamp(abs(mod(fract(hsv.x) * 6.0 + vec3(0.0, 4.0, 2.0), 6.0) - 3.0) - 1.0, 0.0, 1.0);
    return hsv.z * mix(vec3(1.0), rgb, hsv.y);
}
vec3 _rgb2yuv(vec3 c) {
    float y = _lum(c);
    return vec3(y, 0.492 * (c.b - y) + 0.5, 0.877 * (c.r - y) + 0.5);
}
vec3 _yuv2rgb(vec3 yuv) {
    float y = yuv.x, u = yuv.y - 0.5, v = yuv.z - 0.5;
    return vec3(y + 1.14 * v, y - 0.395 * u - 0.581 * v, y + 2.032 * u);
}

float _hash21(vec2 p) {
    p = fract(p * vec2(123.34, 456.21));
    p += dot(p, p + 45.32);
    return fract(p.x * p.y);
}
vec2 _hash22(vec2 p) {
    vec3 a = fract(p.xyx * vec3(123.34, 234.34, 345.65));
    a += dot(a, a + 34.45);
    return fract(vec2(a.x * a.y, a.y * a.z));
}
float _vnoise(vec2 p, float seed) {
    vec2 i = floor(p), f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    float a = _hash21(i + seed), b = _hash21(i + vec2(1.0, 0.0) + seed);
    float c = _hash21(i + vec2(0.0, 1.0) + seed), d = _hash21(i + vec2(1.0, 1.0) + seed);
    return mix(mix(a, b, f.x), mix(c, d, f.x), f.y);
}
float _fbm(vec2 p, int oct, float rough) {
    float v = 0.0, a = 0.5;
    for (int i = 0; i < 8; i++) {
        if (i >= oct) break;
        v += a * _vnoise(p, float(i) * 13.7);
        p *= 2.03; a *= rough;
    }
    return v;
}
vec2 _voronoi(vec2 p, float jitter) {
    vec2 n = floor(p), f = fract(p);
    float md = 8.0, cid = 0.0;
    for (int j = -1; j <= 1; j++) {
        for (int i = -1; i <= 1; i++) {
            vec2 g = vec2(float(i), float(j));
            vec2 o = _hash22(n + g);
            vec2 r = g + (0.5 + jitter * (o - 0.5)) - f;
            float d = dot(r, r);
            if (d < md) { md = d; cid = _hash21(n + g); }
        }
    }
    return vec2(sqrt(md), cid);
}
float _sdf_shape(vec2 uv, int kind, float sz, float rnd) {
    vec2 p = uv - 0.5;
    if (kind == 0) return length(p) - sz;
    if (kind == 1) {
        vec2 d = abs(p) - vec2(sz - rnd);
        return length(max(d, 0.0)) + min(max(d.x, d.y), 0.0) - rnd;
    }
    float a = atan(p.y, p.x);
    if (kind == 2) {
        float r = sz * (0.65 + 0.35 * cos(a * 5.0));
        return length(p) - r;
    }
    float seg = 6.2831853 / 6.0;
    float d2 = cos(floor(0.5 + a / seg) * seg - a) * length(p);
    return d2 - sz;
}
vec3 _blend3(vec3 b, vec3 s, int mode) {
    if (mode == 1) return b + s;
    if (mode == 2) return b * s;
    if (mode == 3) return 1.0 - (1.0 - b) * (1.0 - s);
    if (mode == 4) return mix(2.0 * b * s, 1.0 - 2.0 * (1.0 - b) * (1.0 - s), step(0.5, b));
    if (mode == 5) return mix(2.0 * b * s + b * b * (1.0 - 2.0 * s), sqrt(max(b, 0.0)) * (2.0 * s - 1.0) + 2.0 * b * (1.0 - s), step(0.5, s));
    if (mode == 6) return abs(b - s);
    if (mode == 7) return min(b, s);
    if (mode == 8) return max(b, s);
    return s;
}
"""

_TYPE_ALIASES = {
    "float": "float",
    "int": "float",
    "bool": "float",
    "vec2": "vec2",
    "vec3": "vec3",
    "color": "vec4",
    "vec4": "vec4",
    "image": "vec4",
    "sampler2D": "vec4",
}


def canon_type(t: str) -> str:
    return _TYPE_ALIASES.get(t or "float", "float")


def cast_expr(expr: str, from_t: str, to_t: str) -> str:
    """Implicit Polymorphic Auto-Casting in GLSL."""
    f = canon_type(from_t)
    t = canon_type(to_t)
    if f == t:
        return expr
    if f == "float":
        if t == "vec2": return f"vec2({expr})"
        if t == "vec3": return f"vec3({expr})"
        if t == "vec4": return f"vec4(vec3({expr}), 1.0)"
    elif f == "vec2":
        if t == "float": return f"length({expr})"
        if t == "vec3": return f"vec3({expr}, 0.0)"
        if t == "vec4": return f"vec4({expr}, 0.0, 1.0)"
    elif f == "vec3":
        if t == "float": return f"_lum({expr})"
        if t == "vec2": return f"({expr}).xy"
        if t == "vec4": return f"vec4({expr}, 1.0)"
    elif f == "vec4":
        if t == "float": return f"_lum(({expr}).rgb)"
        if t == "vec2": return f"({expr}).rg"
        if t == "vec3": return f"({expr}).rgb"
    return expr


def _hex_to_lin_rgb(hx: str):
    hx = str(hx or "#ffffff").strip().lstrip("#")
    if len(hx) == 3:
        hx = "".join(c * 2 for c in hx)
    if len(hx) < 6:
        return (1.0, 1.0, 1.0)
    try:
        r = (int(hx[0:2], 16) / 255.0) ** 2.2
        g = (int(hx[2:4], 16) / 255.0) ** 2.2
        b = (int(hx[4:6], 16) / 255.0) ** 2.2
        return (r, g, b)
    except Exception:
        return (1.0, 1.0, 1.0)


def _safe_var(nid: str) -> str:
    return re.sub(r"[^a-zA-Z0-9_]", "_", str(nid))


def is_shader_graph(graph: dict) -> bool:
    for n in (graph or {}).get("nodes", []):
        if n.get("type") in SHADER_NODE_TYPES:
            return True
    return False


def _toposort_and_dce(graph: dict):
    """Stage 1 & 2: DAG Validation + Topological Sort + Dead Code Elimination."""
    nodes = {n["id"]: n for n in graph.get("nodes", []) if isinstance(n, dict) and n.get("id")}
    if not nodes:
        raise ValueError("Graph is empty")
    links = {}
    for lk in graph.get("links", []):
        a, fo, b, ti = str(lk.get("from")), int(lk.get("fo", 0)), str(lk.get("to")), int(lk.get("ti", 0))
        if a in nodes and b in nodes:
            links[(b, ti)] = (a, fo)

    # Target: active Viewer node if any, else Final Output
    target_id = None
    for nid, n in nodes.items():
        if n.get("type") == "sh_viewer" and (n.get("p") or {}).get("active"):
            target_id = nid
            break
    if target_id is None:
        outs = [nid for nid, n in nodes.items() if n.get("type") == "fx_output"]
        if not outs:
            raise ValueError("Missing Final Output node")
        target_id = outs[0]

    # DCE: backward DFS from target_id
    reachable = set()
    stack = [target_id]
    while stack:
        cur = stack.pop()
        if cur in reachable:
            continue
        reachable.add(cur)
        for (to_id, _ti), (from_id, _fo) in links.items():
            if to_id == cur and from_id not in reachable:
                stack.append(from_id)

    # Kahn's topological sort on reachable subgraph (also validates DAG)
    indeg = {nid: 0 for nid in reachable}
    adj = {nid: [] for nid in reachable}
    for (to_id, _ti), (from_id, _fo) in links.items():
        if to_id in reachable and from_id in reachable:
            adj[from_id].append(to_id)
            indeg[to_id] += 1

    q = deque([nid for nid, d in indeg.items() if d == 0])
    order = []
    while q:
        u = q.popleft()
        order.append(u)
        for v in adj[u]:
            indeg[v] -= 1
            if indeg[v] == 0:
                q.append(v)

    if len(order) != len(reachable):
        raise ValueError("Cycle detected in shader graph")

    return nodes, links, order, target_id


class ShaderCompiledEffect:
    """Compiled Uber-Shader + Multi-pass plan with dynamic uniform updates."""

    def __init__(self, graph: dict, pass_specs: list, warnings: list, debug_info: dict = None):
        self.graph = graph
        self.pass_specs = pass_specs  # list of {"frag": str, "kind": str, "uniforms": fn(p, ctx, w, h)}
        self._fx_warnings = warnings
        self.debug_info = debug_info or {}
        self._prev_frame = None

    def build_glfx(self, p: dict, ctx, w: int, h: int):
        from ..glfx import Pass, Built
        passes = []
        lt = float(getattr(ctx, "lt", 0.0) or 0.0)
        clip = getattr(ctx, "clip", None) or {}
        dur = max(1e-3, float(clip.get("dur", 3.0) or 3.0))
        prog = max(0.0, min(1.0, lt / dur))
        base_u = {
            "u_res": (float(w), float(h)),
            "u_aspect": float(w) / max(1.0, float(h)),
            "u_time": lt,
            "u_frame": round(lt * 30.0),
            "u_progress": prog,
            "u_audio_bass": 0.0,
            "u_audio_mid": 0.0,
            "u_audio_treble": 0.0,
            "u_audio_all": 0.0,
        }
        for pi, ps in enumerate(self.pass_specs):
            u = dict(base_u)
            u.update(ps["uniforms"](p or {}, ctx, w, h))
            tex = dict(ps.get("tex") or {"u_in": "in" if pi == 0 else "main", "u_orig": "orig"})
            passes.append(Pass(ps["frag"], u, tex, ps.get("out", "main")))
        return Built(passes, alpha=True)

    def __call__(self, img: np.ndarray, p: dict, ctx):
        """Execute on GPU via glfx."""
        from .. import glfx as _GLX
        _GLX.enable_current_thread()
        if not _GLX.active():
            raise RuntimeError("GPU effect engine is not active")
        built = self.build_glfx(p, ctx, img.shape[1], img.shape[0])
        plan = _GLX.Plan([[ps] for ps in built.passes], len(built.passes), 4)
        return _GLX.execute(img, plan)


def compile_shader_graph(graph: dict) -> ShaderCompiledEffect:
    """Compile a Shader Node graph into a single-pass Uber-Shader (or multi-pass chain)."""
    nodes, links, order, target_id = _toposort_and_dce(graph)
    warnings = []
    casts = []

    # Helper to find socket output type
    def _out_type(nid, fo):
        spec = SHADER_NODE_TYPES.get(nodes[nid]["type"], {})
        ots = spec.get("out_types")
        if ots and 0 <= fo < len(ots):
            return ots[fo]
        return spec.get("out_type") or "color"

    # Build GLSL body for the Uber-Shader
    # Note: spatial/temporal nodes split into extra passes if placed in chain
    pass_specs = []
    pre_decls = []
    body = []
    uniform_fns = []
    cur_pass_idx = 0

    class _VarMap(dict):
        def __setitem__(self, k, val):
            super().__setitem__(k, (val[0], val[1], cur_pass_idx))

    vars_map = _VarMap()

    node_code = {}      # nid -> GLSL lines of that node, so a later pass can compute it again
    node_unis = {}      # uniform name -> (declaration, value fn)
    replayed = []       # lines added by _replay (not part of the current node's own code)

    def _replay(nid):
        if nid not in node_code:
            return False
        for (to_id, _ti), src in links.items():
            if to_id == nid and (src not in vars_map or vars_map[src][2] != cur_pass_idx):
                if not _replay(src[0]):
                    return False
        lines = [ln.replace("u_in,", "u_orig,") for ln in node_code[nid]]
        lines = [ln for ln in lines if ln not in body]
        body.extend(lines)
        replayed.extend(lines)
        for uname, (decl, fn) in node_unis.items():
            if uname.startswith(f"u_p_{_safe_var(nid)}_"):
                pre_decls.append(decl)
                uniform_fns.append(fn)
        for key in [k for k in vars_map if k[0] == nid]:
            vars_map[key] = vars_map[key][:2]
        return True

    def _get_in(nid, ti, want_type, default_expr, default_t="float"):
        src = links.get((nid, ti))
        if src and src in vars_map and vars_map[src][2] != cur_pass_idx:
            _replay(src[0])
        if src and src in vars_map:
            expr, got_t, p_idx = vars_map[src]
            if p_idx != cur_pass_idx:
                # Variable was declared in an earlier pass: safely re-sample or re-evaluate
                s_nid = src[0]
                s_typ = nodes[s_nid]["type"]
                if s_typ == "sh_uv":
                    expr = "v_uv" if src[1] == 0 else "((v_uv - 0.5) * vec2(u_aspect, 1.0) + 0.5)"
                elif s_typ == "sh_resolution":
                    expr = "u_res" if src[1] == 0 else "u_aspect"
                elif s_typ in ("fx_input", "sh_image_tex"):
                    expr = "_sample_lin(u_orig, v_uv)"
                else:
                    expr = "_sample_lin(u_in, v_uv)" if canon_type(got_t) == "vec4" else default_expr
            if canon_type(got_t) != canon_type(want_type):
                casts.append((src[0], got_t, nid, want_type))
            return cast_expr(expr, got_t, want_type)
        return cast_expr(default_expr, default_t, want_type)

    def _param_u(nid, key, ps, n_p, ex):
        from .custom import exposed_key
        uname = f"u_p_{_safe_var(nid)}_{key}"
        kind = ps[2]
        dflt = n_p.get(key, ps[3])
        ek = exposed_key(nid, key)
        if kind == "color":
            pre_decls.append(f"uniform vec3 {uname};")
            def _uf(p, ctx, w, h, ek=ek, key=key, dflt=dflt, ex=ex, uname=uname):
                val = p.get(ek, dflt) if key in ex else dflt
                return {uname: _hex_to_lin_rgb(val)}
            uniform_fns.append(_uf)
            node_unis[uname] = (pre_decls[-1], _uf)
            return uname, "vec3"
        elif kind in ("float", "int"):
            pre_decls.append(f"uniform float {uname};")
            def _uf(p, ctx, w, h, ek=ek, key=key, dflt=dflt, ex=ex, uname=uname):
                try:
                    val = float(p.get(ek, dflt) if key in ex else dflt)
                except Exception:
                    val = float(dflt)
                return {uname: val}
            uniform_fns.append(_uf)
            node_unis[uname] = (pre_decls[-1], _uf)
            return uname, "float"
        elif kind == "bool":
            pre_decls.append(f"uniform float {uname};")
            def _uf(p, ctx, w, h, ek=ek, key=key, dflt=dflt, ex=ex, uname=uname):
                val = 1.0 if bool(p.get(ek, dflt) if key in ex else dflt) else 0.0
                return {uname: val}
            uniform_fns.append(_uf)
            node_unis[uname] = (pre_decls[-1], _uf)
            return uname, "float"
        return None, kind

    def _flush_uber_pass(out_expr: str):
        nonlocal pre_decls, body, uniform_fns, cur_pass_idx
        frag = _GLSL_COMMON + "\n".join(dict.fromkeys(pre_decls)) + "\nvoid main() {\n" + "\n".join(body) + f"\n    vec4 _fin = {out_expr};\n    o = vec4(_lin2srgb(_fin.rgb).bgr, clamp(_fin.a, 0.0, 1.0));\n}}\n"
        fns = list(uniform_fns)
        def _collect(p, ctx, w, h, fns=fns):
            u = {}
            for fn in fns:
                u.update(fn(p, ctx, w, h))
            return u
        pass_specs.append({"frag": frag, "kind": "uber", "uniforms": _collect})
        pre_decls = []
        body = []
        uniform_fns = []
        cur_pass_idx += 1

    rec = None          # (nid, first body index) of the node being emitted

    def _record():
        if rec is not None:
            node_code[rec[0]] = [ln for ln in body[rec[1]:] if ln not in replayed]

    for nid in order:
        _record()
        rec = None
        n = nodes[nid]
        typ = n["type"]
        spec = SHADER_NODE_TYPES.get(typ)
        if not spec and typ in ("fx_param_float", "fx_param_int", "fx_param_color", "fx_constant"):
            spec = {"outs": ["Value"], "params": []}            # value blocks shared with the classic block set
        if not spec:
            continue
        from .custom import exposed_of
        np_ = n.get("p") or {}
        ex = exposed_of(n)
        sv = _safe_var(nid)
        if typ != "fx_output" and (n.get("mute") or not spec.get("multipass")):
            rec = (nid, len(body))

        if typ == "fx_output":
            if (nid, 0) in links:
                fin = _get_in(nid, 0, "color", "vec4(0.0)", "color")
            else:
                fin = "vec4(0.0)"
                warnings.append("Final Output is not connected (output is transparent).")
            _flush_uber_pass(fin)
            continue

        if n.get("mute"):
            ot = _out_type(nid, 0)
            in0 = _get_in(nid, 0, ot, "vec4(0.0)" if ot in ("color", "image") else "0.0", ot)
            v = f"v_{sv}_0"
            body.append(f"    {canon_type(ot)} {v} = {in0};")
            for fo in range(max(1, len(spec.get("outs", [])))):
                vars_map[(nid, fo)] = (v, ot)
            continue

        # Pre-create uniforms for float/color/bool params
        pu_u = {}
        for ps in spec.get("params", []):
            if ps[2] in ("float", "int", "color", "bool"):
                pu_u[ps[0]] = _param_u(nid, ps[0], ps, np_, ex)[0]

        sock_of = {}
        _si = 0
        _seen_pk = set()
        for item in spec.get("ins", []):
            if len(item) >= 3 and item[2]:
                sock_of[item[2]] = _si; _seen_pk.add(item[2])
            _si += 1
        if not spec.get("nosock"):
            for ps in spec.get("params", []):
                if ps[0] not in _seen_pk and ps[2] in ("float", "int", "color"):
                    sock_of[ps[0]] = _si; _si += 1
        pk_kind = {ps[0]: ("vec3" if ps[2] == "color" else "float") for ps in spec.get("params", [])}

        def _p(key, ti=None, want=None):
            idx = sock_of.get(key, ti)
            w = want or pk_kind.get(key, "float")
            if idx is not None and (nid, idx) in links:
                return _get_in(nid, idx, w, "0.0", "float")
            return pu_u[key]

        class _PX(dict):
            def __getitem__(self, k):
                return _p(k)
            def get(self, k, d=None):
                return _p(k) if k in pu_u else d

        pu = _PX()

        # ── Emit GLSL per node type ───────────────────────────────────────────
        if typ == "fx_input":
            uv = _get_in(nid, 0, "vec2", "v_uv", "vec2")
            samp = "u_bg" if np_.get("track") == "bg" else "u_in"
            v = f"v_{sv}_0"
            body.append(f"    vec4 {v} = _sample_lin({samp}, {uv});")
            vars_map[(nid, 0)] = (v, "color")

        elif typ == "sh_image_tex":
            uv = _get_in(nid, 0, "vec2", "v_uv", "vec2")
            v = f"v_{sv}_0"
            body.append(f"    vec4 {v} = _sample_lin(u_in, {uv});")
            vars_map[(nid, 0)] = (v, "color")

        elif typ == "sh_uv":
            v0, v1 = f"v_{sv}_0", f"v_{sv}_1"
            body.append(f"    vec2 {v0} = v_uv;")
            body.append(f"    vec2 {v1} = (v_uv - 0.5) * vec2(u_aspect, 1.0) + 0.5;")
            vars_map[(nid, 0)] = (v0, "vec2")
            vars_map[(nid, 1)] = (v1, "vec2")

        elif typ == "sh_time":
            sp = pu["speed"]
            v0, v1, v2 = f"v_{sv}_0", f"v_{sv}_1", f"v_{sv}_2"
            body.append(f"    float {v0} = u_time * {sp};")
            body.append(f"    float {v1} = u_frame * {sp};")
            body.append(f"    float {v2} = clamp(u_progress * {sp}, 0.0, 1.0);")
            vars_map[(nid, 0)] = (v0, "float")
            vars_map[(nid, 1)] = (v1, "float")
            vars_map[(nid, 2)] = (v2, "float")

        elif typ == "sh_resolution":
            v0, v1 = f"v_{sv}_0", f"v_{sv}_1"
            body.append(f"    vec2 {v0} = u_res;")
            body.append(f"    float {v1} = u_aspect;")
            vars_map[(nid, 0)] = (v0, "vec2")
            vars_map[(nid, 1)] = (v1, "float")

        elif typ == "sh_audio_fft":
            band = {"bass": "u_audio_bass", "mid": "u_audio_mid", "treble": "u_audio_treble"}.get(np_.get("band"), "u_audio_all")
            v = f"v_{sv}_0"
            body.append(f"    float {v} = {band} * {pu['gain']};")
            vars_map[(nid, 0)] = (v, "float")

        elif typ == "sh_value":
            v = f"v_{sv}_0"
            body.append(f"    float {v} = {pu['value']};")
            vars_map[(nid, 0)] = (v, "float")

        elif typ == "sh_color":
            v = f"v_{sv}_0"
            body.append(f"    vec4 {v} = vec4({pu['color']} * {pu['hdr']}, 1.0);")
            vars_map[(nid, 0)] = (v, "color")

        elif typ == "sh_math":
            a, b = _p("a", 0), _p("b", 1)
            op = np_.get("op", "add")
            expr = {
                "add": f"({a} + {b})", "sub": f"({a} - {b})", "mul": f"({a} * {b})",
                "div": f"({a} / (abs({b}) > 1e-6 ? {b} : 1e-6))",
                "pow": f"pow(max({a}, 0.0), {b})", "mod": f"mod({a}, max(abs({b}), 1e-6))",
                "min": f"min({a}, {b})", "max": f"max({a}, {b})",
            }.get(op, f"({a} + {b})")
            v = f"v_{sv}_0"
            body.append(f"    float {v} = {expr};")
            vars_map[(nid, 0)] = (v, "float")

        elif typ == "sh_trig":
            x, y = _p("x", 0), _p("y", 1)
            op = np_.get("op", "sin")
            expr = {"sin": f"sin({x})", "cos": f"cos({x})", "tan": f"tan({x})", "atan2": f"atan({y}, {x})"}.get(op, f"sin({x})")
            v = f"v_{sv}_0"
            body.append(f"    float {v} = {expr};")
            vars_map[(nid, 0)] = (v, "float")

        elif typ == "sh_vec_math":
            a = _get_in(nid, 0, "vec3", "vec3(0.0)", "vec3")
            b = _get_in(nid, 1, "vec3", "vec3(0.0)", "vec3")
            op = np_.get("op", "add")
            v0, v1 = f"v_{sv}_0", f"v_{sv}_1"
            vexpr = {"add": f"{a}+{b}", "sub": f"{a}-{b}", "mul": f"{a}*{b}", "cross": f"cross({a},{b})", "norm": f"length({a})>1e-6?normalize({a}):vec3(0.0)"}.get(op, a)
            fexpr = {"dot": f"dot({a},{b})", "len": f"length({a})", "dist": f"distance({a},{b})"}.get(op, f"length({v0})")
            body.append(f"    vec3 {v0} = {vexpr};")
            body.append(f"    float {v1} = {fexpr};")
            vars_map[(nid, 0)] = (v0, "vec3")
            vars_map[(nid, 1)] = (v1, "float")

        elif typ == "sh_map_range":
            val = _p("val", 0)
            v = f"v_{sv}_0"
            body.append(f"    float _t_{sv} = ({val} - {pu['in_min']}) / (abs({pu['in_max']} - {pu['in_min']}) > 1e-6 ? ({pu['in_max']} - {pu['in_min']}) : 1e-6);")
            body.append(f"    if ({pu['clamp']} > 0.5) _t_{sv} = clamp(_t_{sv}, 0.0, 1.0);")
            body.append(f"    float {v} = mix({pu['out_min']}, {pu['out_max']}, _t_{sv});")
            vars_map[(nid, 0)] = (v, "float")

        elif typ == "sh_clamp":
            val = _p("val", 0)
            v = f"v_{sv}_0"
            body.append(f"    float {v} = clamp({val}, {pu['min']}, {pu['max']});")
            vars_map[(nid, 0)] = (v, "float")

        elif typ == "sh_smoothstep":
            val, e0, e1 = _p("val", 0), _p("e0", 1), _p("e1", 2)
            v = f"v_{sv}_0"
            body.append(f"    float {v} = smoothstep({e0}, {e1}, {val});")
            vars_map[(nid, 0)] = (v, "float")

        elif typ == "sh_mix":
            a = _get_in(nid, 0, "color", "vec4(0.0)", "color")
            b = _get_in(nid, 1, "color", "vec4(1.0)", "color")
            fac = _p("fac", 2)
            v = f"v_{sv}_0"
            body.append(f"    vec4 _ma_{sv} = {a}; vec4 _mb_{sv} = {b};")
            body.append(f"    vec4 {v} = _unpremul(mix(vec4(_ma_{sv}.rgb * _ma_{sv}.a, _ma_{sv}.a), vec4(_mb_{sv}.rgb * _mb_{sv}.a, _mb_{sv}.a), clamp({fac}, 0.0, 1.0)));")
            vars_map[(nid, 0)] = (v, "color")

        elif typ == "sh_compare":
            a, b = _p("a", 0), _p("b", 1)
            op = np_.get("op", "gt")
            cond = {
                "gt": f"({a} > {b})", "lt": f"({a} < {b})", "ge": f"({a} >= {b})",
                "le": f"({a} <= {b})", "eq": f"(abs({a} - {b}) <= {pu['eps']})", "ne": f"(abs({a} - {b}) > {pu['eps']})",
            }.get(op, f"({a} > {b})")
            v = f"v_{sv}_0"
            body.append(f"    float {v} = {cond} ? 1.0 : 0.0;")
            vars_map[(nid, 0)] = (v, "float")

        elif typ == "sh_bool":
            a = _get_in(nid, 0, "float", "0.0", "float")
            b = _get_in(nid, 1, "float", "0.0", "float")
            op = np_.get("op", "and")
            expr = {
                "and": f"min(step(0.5, {a}), step(0.5, {b}))",
                "or": f"max(step(0.5, {a}), step(0.5, {b}))",
                "not": f"(1.0 - step(0.5, {a}))",
                "xor": f"abs(step(0.5, {a}) - step(0.5, {b}))",
            }.get(op, "0.0")
            v = f"v_{sv}_0"
            body.append(f"    float {v} = {expr};")
            vars_map[(nid, 0)] = (v, "float")

        elif typ == "sh_deriv":
            val = _get_in(nid, 0, "float", "0.0", "float")
            op = np_.get("op", "fwidth")
            fn_d = {"dfdx": "dFdx", "dfdy": "dFdy"}.get(op, "fwidth")
            v = f"v_{sv}_0"
            body.append(f"    float {v} = {fn_d}({val});")
            vars_map[(nid, 0)] = (v, "float")

        elif typ == "sh_round":
            val = _p("val", 0)
            op = np_.get("op", "fract")
            fn_r = op if op in ("floor", "ceil", "round", "fract") else "fract"
            v = f"v_{sv}_0"
            body.append(f"    float {v} = {fn_r}({val});")
            vars_map[(nid, 0)] = (v, "float")

        elif typ == "sh_abs_sign":
            val = _p("val", 0)
            fn_a = "sign" if np_.get("op") == "sign" else "abs"
            v = f"v_{sv}_0"
            body.append(f"    float {v} = {fn_a}({val});")
            vars_map[(nid, 0)] = (v, "float")

        elif typ == "sh_matrix":
            vec = _get_in(nid, 0, "vec3", "vec3(v_uv, 0.0)", "vec3")
            v = f"v_{sv}_0"
            body.append(f"    float _rad_{sv} = radians({pu['rz']});")
            body.append(f"    mat2 _m2_{sv} = mat2(cos(_rad_{sv}), -sin(_rad_{sv}), sin(_rad_{sv}), cos(_rad_{sv}));")
            body.append(f"    vec3 {v} = vec3(_m2_{sv} * ({vec}.xy * vec2({pu['sx']}, {pu['sy']})), {vec}.z);")
            vars_map[(nid, 0)] = (v, "vec3")

        elif typ == "sh_switch":
            cond = _p("cond", 0)
            a = _get_in(nid, 1, "color", "vec4(0.0)", "color")
            b = _get_in(nid, 2, "color", "vec4(1.0)", "color")
            v = f"v_{sv}_0"
            body.append(f"    vec4 {v} = ({cond} >= 0.5) ? ({b}) : ({a});")
            vars_map[(nid, 0)] = (v, "color")

        # ── UV & Coordinates ──
        elif typ == "sh_transform_2d":
            uv = _get_in(nid, 0, "vec2", "v_uv", "vec2")
            ang = _p("angle", 1)
            scl = _p("scale", 2)
            v = f"v_{sv}_0"
            body.append(f"    float _ra_{sv} = radians({ang}); float _ca_{sv} = cos(_ra_{sv}); float _sa_{sv} = sin(_ra_{sv});")
            body.append(f"    vec2 _p_{sv} = ({uv} - 0.5 - vec2({pu['tx']}, {pu['ty']})) / max(abs({scl}), 1e-4);")
            body.append(f"    vec2 {v} = mat2(_ca_{sv}, -_sa_{sv}, _sa_{sv}, _ca_{sv}) * _p_{sv} + 0.5;")
            vars_map[(nid, 0)] = (v, "vec2")

        elif typ == "sh_polar":
            uv = _get_in(nid, 0, "vec2", "v_uv", "vec2")
            v = f"v_{sv}_0"
            if np_.get("mode") == "to_cart":
                body.append(f"    float _a_{sv} = {uv}.x * 6.2831853; vec2 {v} = vec2(cos(_a_{sv}), sin(_a_{sv})) * {uv}.y + 0.5;")
            else:
                body.append(f"    vec2 _p_{sv} = {uv} - 0.5; vec2 {v} = vec2(atan(_p_{sv}.y, _p_{sv}.x) / 6.2831853 + 0.5, length(_p_{sv}) * 2.0);")
            vars_map[(nid, 0)] = (v, "vec2")

        elif typ == "sh_tile":
            uv = _get_in(nid, 0, "vec2", "v_uv", "vec2")
            sx, sy = _p("sx", 1), _p("sy", 2)
            v = f"v_{sv}_0"
            body.append(f"    vec2 _tuv_{sv} = {uv} * vec2({sx}, {sy});")
            body.append(f"    vec2 {v} = ({pu['mirror']} > 0.5) ? abs(mod(_tuv_{sv}, 2.0) - 1.0) : fract(_tuv_{sv});")
            vars_map[(nid, 0)] = (v, "vec2")

        elif typ == "sh_mirror":
            uv = _get_in(nid, 0, "vec2", "v_uv", "vec2")
            m = np_.get("mode", "x")
            expr = {
                "x": f"vec2(abs({uv}.x - 0.5) * 2.0, {uv}.y)",
                "y": f"vec2({uv}.x, abs({uv}.y - 0.5) * 2.0)",
                "xy": f"abs({uv} - 0.5) * 2.0",
                "flip_x": f"vec2(1.0 - {uv}.x, {uv}.y)",
                "flip_y": f"vec2({uv}.x, 1.0 - {uv}.y)",
            }.get(m, uv)
            v = f"v_{sv}_0"
            body.append(f"    vec2 {v} = {expr};")
            vars_map[(nid, 0)] = (v, "vec2")

        elif typ == "sh_kaleidoscope":
            uv = _get_in(nid, 0, "vec2", "v_uv", "vec2")
            segs, ang = _p("segs", 1), _p("angle", 2)
            v = f"v_{sv}_0"
            body.append(f"    vec2 _p_{sv} = {uv} - 0.5; float _r_{sv} = length(_p_{sv}); float _a_{sv} = atan(_p_{sv}.y, _p_{sv}.x) + radians({ang});")
            body.append(f"    float _seg_{sv} = 6.2831853 / max(2.0, {segs}); _a_{sv} = abs(mod(_a_{sv}, _seg_{sv}) - _seg_{sv} * 0.5);")
            body.append(f"    vec2 {v} = vec2(cos(_a_{sv}), sin(_a_{sv})) * _r_{sv} + 0.5;")
            vars_map[(nid, 0)] = (v, "vec2")

        elif typ == "sh_uv_displace":
            uv = _get_in(nid, 1, "vec2", "v_uv", "vec2")
            off = _get_in(nid, 2, "vec2", "vec2(0.0)", "vec2")
            st = _p("strength", 3)
            v = f"v_{sv}_0"
            body.append(f"    vec4 {v} = _sample_lin(u_in, {uv} + ({off} - 0.5) * {st});")
            vars_map[(nid, 0)] = (v, "color")

        elif typ == "sh_spherize":
            uv = _get_in(nid, 0, "vec2", "v_uv", "vec2")
            amt = _p("amount", 1)
            v = f"v_{sv}_0"
            body.append(f"    vec2 _p_{sv} = {uv} - 0.5; float _d_{sv} = length(_p_{sv}) / max({pu['radius']}, 1e-4);")
            body.append(f"    float _f_{sv} = (_d_{sv} < 1.0) ? pow(_d_{sv}, max(0.05, 1.0 + {amt})) / max(_d_{sv}, 1e-4) : 1.0;")
            body.append(f"    vec2 {v} = _p_{sv} * _f_{sv} + 0.5;")
            vars_map[(nid, 0)] = (v, "vec2")

        elif typ == "sh_twirl":
            uv = _get_in(nid, 0, "vec2", "v_uv", "vec2")
            ang, rad = _p("angle", 1), _p("radius", 2)
            v = f"v_{sv}_0"
            body.append(f"    vec2 _p_{sv} = {uv} - 0.5; float _d_{sv} = length(_p_{sv});")
            body.append(f"    float _tw_{sv} = max(0.0, 1.0 - _d_{sv} / max({rad}, 1e-4)) * {ang};")
            body.append(f"    float _ct_{sv} = cos(_tw_{sv}), _st_{sv} = sin(_tw_{sv});")
            body.append(f"    vec2 {v} = mat2(_ct_{sv}, -_st_{sv}, _st_{sv}, _ct_{sv}) * _p_{sv} + 0.5;")
            vars_map[(nid, 0)] = (v, "vec2")

        elif typ == "sh_pixelate":
            uv = _get_in(nid, 0, "vec2", "v_uv", "vec2")
            blk = _p("blocks", 1)
            v = f"v_{sv}_0"
            body.append(f"    vec2 _b_{sv} = max(vec2(1.0), vec2({blk}, {blk} / max(u_aspect, 0.01)));")
            body.append(f"    vec2 {v} = (floor({uv} * _b_{sv}) + 0.5) / _b_{sv};")
            vars_map[(nid, 0)] = (v, "vec2")

        # ── Generators & SDF ──
        elif typ == "sh_simplex":
            uv = _get_in(nid, 0, "vec2", "v_uv", "vec2")
            sc, sd = _p("scale", 1), _p("seed", 2)
            v = f"v_{sv}_0"
            body.append(f"    float {v} = _vnoise({uv} * {sc}, {sd});")
            vars_map[(nid, 0)] = (v, "float")

        elif typ == "sh_voronoi":
            uv = _get_in(nid, 0, "vec2", "v_uv", "vec2")
            sc, jit = _p("scale", 1), _p("jitter", 2)
            v0, v1 = f"v_{sv}_0", f"v_{sv}_1"
            body.append(f"    vec2 _vr_{sv} = _voronoi({uv} * {sc}, {jit});")
            body.append(f"    float {v0} = _vr_{sv}.x; float {v1} = _vr_{sv}.y;")
            vars_map[(nid, 0)] = (v0, "float")
            vars_map[(nid, 1)] = (v1, "float")

        elif typ == "sh_fbm":
            uv = _get_in(nid, 0, "vec2", "v_uv", "vec2")
            sc, oc = _p("scale", 1), _p("octaves", 2)
            v = f"v_{sv}_0"
            body.append(f"    float {v} = _fbm({uv} * {sc}, int({oc}), {pu['roughness']});")
            vars_map[(nid, 0)] = (v, "float")

        elif typ == "sh_wave":
            uv = _get_in(nid, 0, "vec2", "v_uv", "vec2")
            sc, ph = _p("scale", 1), _p("phase", 2)
            sh = np_.get("shape", "sine")
            v = f"v_{sv}_0"
            if sh == "rings":
                body.append(f"    float {v} = 0.5 + 0.5 * sin(length({uv} - 0.5) * {sc} * 6.2831853 + {ph});")
            elif sh == "saw":
                body.append(f"    float {v} = fract({uv}.x * {sc} + {ph});")
            else:
                body.append(f"    float {v} = 0.5 + 0.5 * sin({uv}.x * {sc} * 6.2831853 + {ph});")
            vars_map[(nid, 0)] = (v, "float")

        elif typ == "sh_gradient":
            uv = _get_in(nid, 0, "vec2", "v_uv", "vec2")
            m = np_.get("mode", "linear")
            v0, v1 = f"v_{sv}_0", f"v_{sv}_1"
            fexpr = {"radial": f"clamp(length({uv} - 0.5) * 2.0, 0.0, 1.0)",
                     "angular": f"(atan({uv}.y - 0.5, {uv}.x - 0.5) / 6.2831853 + 0.5)"}.get(m, f"clamp({uv}.x, 0.0, 1.0)")
            body.append(f"    float {v1} = {fexpr}; vec4 {v0} = vec4(mix({pu['col_a']}, {pu['col_b']}, {v1}), 1.0);")
            vars_map[(nid, 0)] = (v0, "color")
            vars_map[(nid, 1)] = (v1, "float")

        elif typ == "sh_angle2d":
            a = pu["angle"]
            body.append(f"    float v_{sv}_0 = {a}; float v_{sv}_1 = radians({a});")
            vars_map[(nid, 0)] = (f"v_{sv}_0", "float")
            vars_map[(nid, 1)] = (f"v_{sv}_1", "float")

        elif typ == "sh_angle3d":
            for fo, key in enumerate(("rx", "ry", "rz")):
                body.append(f"    float v_{sv}_{fo} = {pu[key]};")
                vars_map[(nid, fo)] = (f"v_{sv}_{fo}", "float")

        elif typ == "sh_gradient_multi":
            uv = _get_in(nid, 0, "vec2", "v_uv", "vec2")
            stops = []
            for item in str(np_.get("stops") or spec["params"][1][3]).split(","):
                pos, _, col = item.partition(":")
                try:
                    stops.append((min(1.0, max(0.0, float(pos))), col))
                except ValueError:
                    pass
            stops.sort(key=lambda s: s[0])
            stops = stops or [(0.0, "#000000"), (1.0, "#ffffff")]
            fexpr = {"radial": f"clamp(length({uv} - 0.5) * 2.0, 0.0, 1.0)",
                     "angular": f"(atan(({uv}).y - 0.5, ({uv}).x - 0.5) / 6.2831853 + 0.5)"}.get(np_.get("mode"), f"clamp(({uv}).x, 0.0, 1.0)")
            vec = lambda c: "vec3(%.6f, %.6f, %.6f)" % _hex_to_lin_rgb(c)
            v0, v1 = f"v_{sv}_0", f"v_{sv}_1"
            body.append(f"    float {v1} = {fexpr}; vec4 {v0} = vec4({vec(stops[0][1])}, 1.0);")
            for (p0, _c0), (p1, c1) in zip(stops, stops[1:]):
                body.append(f"    {v0}.rgb = mix({v0}.rgb, {vec(c1)}, clamp(({v1} - {p0:.6f}) / {max(1e-4, p1 - p0):.6f}, 0.0, 1.0));")
            vars_map[(nid, 0)] = (v0, "color")
            vars_map[(nid, 1)] = (v1, "float")

        elif typ == "sh_area":
            uv = _get_in(nid, 0, "vec2", "v_uv", "vec2")
            cx, cy, bw, bh = (_p(k, 1) for k in ("cx", "cy", "w", "h"))
            shape = np_.get("shape", "rect")
            if shape == "circle":
                pts = [(0.5 + 0.5 * math.cos(i * math.pi / 32), 0.5 + 0.5 * math.sin(i * math.pi / 32)) for i in range(64)]
            elif shape == "triangle":
                pts = [(0.5, 0.0), (1.0, 1.0), (0.0, 1.0)]
            elif shape == "custom":
                try:
                    pts = [tuple(float(a) for a in s.split(","))[:2] for s in str(np_.get("points", "")).split(";")]
                except ValueError:
                    pts = []
                if len(pts) < 3 or any(len(q) != 2 for q in pts):
                    pts = [(0.5, 0.0), (1.0, 0.4), (0.8, 1.0), (0.2, 1.0), (0.0, 0.4)]
            else:
                pts = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
            v = f"v_{sv}_0"
            body.append(f"    float {v};")
            body.append(f"    {{ vec2 P = ({uv}) * u_res; vec2 S = vec2({bw}, {bh}) * u_res; vec2 O = vec2({cx}, {cy}) * u_res - S * 0.5;")
            body.append("      vec2 a, b, e, q; float d = 1e9; bool ins = false;")
            for i, p0 in enumerate(pts):
                p1 = pts[(i + 1) % len(pts)]
                body.append("      a = O + S * vec2(%.5f, %.5f); b = O + S * vec2(%.5f, %.5f); e = b - a; q = P - a; "
                            "d = min(d, length(q - e * clamp(dot(q, e) / max(dot(e, e), 1e-6), 0.0, 1.0))); "
                            "if ((a.y > P.y) != (b.y > P.y)) { if (P.x < e.x * q.y / e.y + a.x) ins = !ins; }" % (*p0, *p1))
            soft = max(0.0, float(np_.get("feather", 0.0)))
            flip = "1.0 - " if np_.get("invert") else ""
            body.append(f"      {v} = {flip}clamp((ins ? d : -d) / max(u_res.y * {soft:.5f}, 1.0) + 0.5, 0.0, 1.0); }}")
            vars_map[(nid, 0)] = (v, "float")

        elif typ in ("fx_param_float", "fx_param_int", "fx_param_color", "fx_constant"):
            is_color = typ == "fx_param_color"
            key = None if typ == "fx_constant" else (str(np_.get("key") or "").strip() or ("color" if is_color else "amount"))
            dflt = np_.get("value", "#ff8800" if is_color else (1.0 if typ == "fx_constant" else 50))
            uname = f"u_p_{sv}_value"

            def _uf(p, ctx, w, h, key=key, dflt=dflt, is_color=is_color, uname=uname):
                val = p.get(key, dflt) if key else dflt
                try:
                    return {uname: tuple(_hex_to_lin_rgb(str(val))) if is_color else float(val)}
                except (TypeError, ValueError):
                    return {uname: (1.0, 1.0, 1.0) if is_color else 0.0}

            pre_decls.append(f"uniform {'vec3' if is_color else 'float'} {uname};")
            uniform_fns.append(_uf)
            node_unis[uname] = (pre_decls[-1], _uf)
            if is_color:
                body.append(f"    vec4 v_{sv}_0 = vec4({uname}, 1.0);")
            else:
                body.append(f"    float v_{sv}_0 = {uname};")
            vars_map[(nid, 0)] = (f"v_{sv}_0", "color" if is_color else "float")

        elif typ == "sh_checker":
            uv = _get_in(nid, 0, "vec2", "v_uv", "vec2")
            sc = _p("scale", 1)
            v0, v1 = f"v_{sv}_0", f"v_{sv}_1"
            body.append(f"    vec2 _ck_{sv} = floor({uv} * {sc}); float {v1} = mod(_ck_{sv}.x + _ck_{sv}.y, 2.0);")
            body.append(f"    vec4 {v0} = vec4(mix({pu['col_a']}, {pu['col_b']}, {v1}), 1.0);")
            vars_map[(nid, 0)] = (v0, "color")
            vars_map[(nid, 1)] = (v1, "float")

        elif typ == "sh_grid":
            uv = _get_in(nid, 0, "vec2", "v_uv", "vec2")
            sc, wd = _p("scale", 1), _p("width", 2)
            v = f"v_{sv}_0"
            body.append(f"    vec2 _guv_{sv} = {uv} * {sc};")
            if np_.get("mode") == "brick":
                body.append(f"    _guv_{sv}.x += step(1.0, mod(_guv_{sv}.y, 2.0)) * 0.5;")
            body.append(f"    vec2 _gf_{sv} = fract(_guv_{sv}); float {v} = (min(_gf_{sv}.x, _gf_{sv}.y) < {wd}) ? 1.0 : 0.0;")
            vars_map[(nid, 0)] = (v, "float")

        elif typ == "sh_white_noise":
            uv = _get_in(nid, 0, "vec2", "v_uv", "vec2")
            sd = _p("seed", 1)
            v = f"v_{sv}_0"
            body.append(f"    float {v} = _hash21({uv} * u_res + {sd});")
            vars_map[(nid, 0)] = (v, "float")

        elif typ == "sh_shape_sdf":
            uv = _get_in(nid, 0, "vec2", "v_uv", "vec2")
            sz, ft = _p("size", 1), _p("feather", 2)
            kind_i = {"circle": 0, "box": 1, "star": 2, "poly": 3}.get(np_.get("shape"), 0)
            v0, v1 = f"v_{sv}_0", f"v_{sv}_1"
            body.append(f"    float {v1} = _sdf_shape({uv}, {kind_i}, {sz}, {pu['round']});")
            body.append(f"    float {v0} = 1.0 - smoothstep(-max({ft}, 1e-4), max({ft}, 1e-4), {v1});")
            vars_map[(nid, 0)] = (v0, "float")
            vars_map[(nid, 1)] = (v1, "float")

        elif typ == "sh_sdf_bool":
            a = _get_in(nid, 0, "float", "0.0", "float")
            b = _get_in(nid, 1, "float", "0.0", "float")
            k = _p("k", 2)
            op = np_.get("op", "smin")
            v = f"v_{sv}_0"
            if op == "union": body.append(f"    float {v} = min({a}, {b});")
            elif op == "sub": body.append(f"    float {v} = max({a}, -{b});")
            elif op == "isect": body.append(f"    float {v} = max({a}, {b});")
            else:
                body.append(f"    float _h_{sv} = clamp(0.5 + 0.5 * ({b} - {a}) / max({k}, 1e-4), 0.0, 1.0);")
                body.append(f"    float {v} = mix({b}, {a}, _h_{sv}) - {k} * _h_{sv} * (1.0 - _h_{sv});")
            vars_map[(nid, 0)] = (v, "float")

        # ── Color & Tone ──
        elif typ == "sh_color_ramp":
            fac = _p("fac", 0)
            v = f"v_{sv}_0"
            body.append(f"    float _rf_{sv} = clamp(({fac} - {pu['pos_a']}) / max(1e-4, {pu['pos_b']} - {pu['pos_a']}), 0.0, 1.0);")
            body.append(f"    vec4 {v} = vec4(mix({pu['col_a']}, {pu['col_b']}, _rf_{sv}), 1.0);")
            vars_map[(nid, 0)] = (v, "color")

        elif typ == "sh_rgb_curves":
            c = _get_in(nid, 0, "color", "_sample_lin(u_in, v_uv)", "color")
            v = f"v_{sv}_0"
            body.append(f"    vec4 {v} = vec4(pow(max({c}.rgb, 0.0), 1.0 / (vec3({pu['r']}, {pu['g']}, {pu['b']}) * {pu['master']})), {c}.a);")
            vars_map[(nid, 0)] = (v, "color")

        elif typ == "sh_hsv_adjust":
            c = _get_in(nid, 0, "color", "_sample_lin(u_in, v_uv)", "color")
            h, s, vl = _p("hue", 1), _p("sat", 2), _p("val", 3)
            v = f"v_{sv}_0"
            body.append(f"    vec3 _hsv_{sv} = _rgb2hsv({c}.rgb);")
            body.append(f"    _hsv_{sv}.x = fract(_hsv_{sv}.x + {h} / 360.0); _hsv_{sv}.y = clamp(_hsv_{sv}.y * {s}, 0.0, 2.0); _hsv_{sv}.z *= {vl};")
            body.append(f"    vec4 {v} = vec4(_hsv2rgb(_hsv_{sv}), {c}.a);")
            vars_map[(nid, 0)] = (v, "color")

        elif typ == "sh_brightness_contrast":
            c = _get_in(nid, 0, "color", "_sample_lin(u_in, v_uv)", "color")
            br, ct = _p("bright", 1), _p("contrast", 2)
            v = f"v_{sv}_0"
            body.append(f"    vec4 {v} = vec4(max(vec3(0.0), ({c}.rgb - 0.5) * {ct} + 0.5 + {br}), {c}.a);")
            vars_map[(nid, 0)] = (v, "color")

        elif typ == "sh_exposure_gamma":
            c = _get_in(nid, 0, "color", "_sample_lin(u_in, v_uv)", "color")
            ex_p, gm_p = _p("exposure", 1), _p("gamma", 2)
            v = f"v_{sv}_0"
            body.append(f"    vec4 {v} = vec4(pow(max({c}.rgb * exp2({ex_p}), 0.0), vec3(1.0 / max({gm_p}, 0.05))), {c}.a);")
            vars_map[(nid, 0)] = (v, "color")

        elif typ == "sh_color_balance":
            c = _get_in(nid, 0, "color", "_sample_lin(u_in, v_uv)", "color")
            v = f"v_{sv}_0"
            body.append(f"    vec3 _lift_{sv} = ({pu['lift']} - 0.215) * 0.5; vec3 _gam_{sv} = 1.0 / max(vec3(0.2), {pu['gamma']} * 4.65); vec3 _gain_{sv} = {pu['gain']} * 4.65;")
            body.append(f"    vec4 {v} = vec4(pow(max({c}.rgb * _gain_{sv} + _lift_{sv}, 0.0), _gam_{sv}), {c}.a);")
            vars_map[(nid, 0)] = (v, "color")

        elif typ == "sh_invert":
            c = _get_in(nid, 0, "color", "_sample_lin(u_in, v_uv)", "color")
            amt = _p("amount", 1)
            v = f"v_{sv}_0"
            body.append(f"    vec4 {v} = vec4(mix({c}.rgb, max(vec3(0.0), 1.0 - {c}.rgb), clamp({amt}, 0.0, 1.0)), {c}.a);")
            vars_map[(nid, 0)] = (v, "color")

        elif typ == "sh_posterize":
            c = _get_in(nid, 0, "color", "_sample_lin(u_in, v_uv)", "color")
            st = _p("steps", 1)
            v = f"v_{sv}_0"
            body.append(f"    float _st_{sv} = max(2.0, {st}); vec4 {v} = vec4(floor({c}.rgb * _st_{sv}) / (_st_{sv} - 1.0), {c}.a);")
            vars_map[(nid, 0)] = (v, "color")

        elif typ == "sh_threshold":
            c = _get_in(nid, 0, "color", "_sample_lin(u_in, v_uv)", "color")
            lv = _p("level", 1)
            v = f"v_{sv}_0"
            body.append(f"    float {v} = smoothstep({lv} - {pu['soft']}, {lv} + {pu['soft']} + 1e-4, _lum({c}.rgb));")
            vars_map[(nid, 0)] = (v, "float")

        elif typ == "sh_chroma_key":
            c = _get_in(nid, 0, "color", "_sample_lin(u_in, v_uv)", "color")
            v0, v1 = f"v_{sv}_0", f"v_{sv}_1"
            body.append(f"    float _kd_{sv} = distance({c}.rgb, {pu['key']});")
            body.append(f"    float {v1} = smoothstep({pu['tol']}, {pu['tol']} + {pu['soft']} + 1e-4, _kd_{sv}) * {c}.a;")
            body.append(f"    vec4 {v0} = vec4(mix({c}.rgb, vec3(_lum({c}.rgb)), (1.0 - {v1}) * {pu['spill']}), {v1});")
            vars_map[(nid, 0)] = (v0, "color")
            vars_map[(nid, 1)] = (v1, "float")

        elif typ == "sh_lut_3d":
            c = _get_in(nid, 0, "color", "_sample_lin(u_in, v_uv)", "color")
            mx = _p("mix", 1)
            v = f"v_{sv}_0"
            body.append(f"    vec3 _lut_{sv} = smoothstep(0.0, 1.0, {c}.rgb); vec4 {v} = vec4(mix({c}.rgb, _lut_{sv}, {mx}), {c}.a);")
            vars_map[(nid, 0)] = (v, "color")

        elif typ == "sh_channel_sc":
            c = _get_in(nid, 0, "color", "_sample_lin(u_in, v_uv)", "color")
            c0, c1, c2, c3 = _p("c0", 1), _p("c1", 2), _p("c2", 3), _p("c3", 4)
            sp = np_.get("space", "rgba")
            v0, v1, v2, v3, v4 = [f"v_{sv}_{i}" for i in range(5)]
            if np_.get("mode") == "combine":
                conv = f"_hsv2rgb(vec3({c0}, {c1}, {c2}))" if sp == "hsva" else (f"_yuv2rgb(vec3({c0}, {c1}, {c2}))" if sp == "yuv" else f"vec3({c0}, {c1}, {c2})")
                body.append(f"    vec4 {v0} = vec4({conv}, {c3}); float {v1}={c0},{v2}={c1},{v3}={c2},{v4}={c3};")
            else:
                conv = f"_rgb2hsv({c}.rgb)" if sp == "hsva" else (f"_rgb2yuv({c}.rgb)" if sp == "yuv" else f"{c}.rgb")
                body.append(f"    vec3 _sp_{sv} = {conv}; float {v1}=_sp_{sv}.x, {v2}=_sp_{sv}.y, {v3}=_sp_{sv}.z, {v4}={c}.a; vec4 {v0}={c};")
            for fo, vn, vt in [(0, v0, "color"), (1, v1, "float"), (2, v2, "float"), (3, v3, "float"), (4, v4, "float")]:
                vars_map[(nid, fo)] = (vn, vt)

        # ── Compositing & Blending ──
        elif typ == "sh_blend":
            b_col = _get_in(nid, 0, "color", "_sample_lin(u_in, v_uv)", "color")
            s_col = _get_in(nid, 1, "color", "vec4(0.0)", "color")
            op_v = _p("opacity", 2)
            md_i = {"normal": 0, "add": 1, "mul": 2, "screen": 3, "overlay": 4, "soft": 5, "diff": 6, "darken": 7, "lighten": 8}.get(np_.get("mode"), 3)
            v = f"v_{sv}_0"
            body.append(f"    vec4 {v} = vec4(mix({b_col}.rgb, _blend3({b_col}.rgb, {s_col}.rgb, {md_i}), clamp({op_v} * {s_col}.a, 0.0, 1.0)), max({b_col}.a, {s_col}.a * {op_v}));")
            vars_map[(nid, 0)] = (v, "color")

        elif typ == "sh_alpha_over":
            top = _get_in(nid, 0, "color", "vec4(0.0)", "color")
            bot = _get_in(nid, 1, "color", "_sample_lin(u_in, v_uv)", "color")
            op_v = _p("opacity", 2)
            v = f"v_{sv}_0"
            body.append(f"    float _a_{sv} = clamp({top}.a * {op_v}, 0.0, 1.0);")
            body.append(f"    vec4 {v} = vec4(mix({bot}.rgb, {top}.rgb, _a_{sv}), _a_{sv} + {bot}.a * (1.0 - _a_{sv}));")
            vars_map[(nid, 0)] = (v, "color")

        elif typ == "sh_premul":
            c = _get_in(nid, 0, "color", "_sample_lin(u_in, v_uv)", "color")
            v = f"v_{sv}_0"
            if np_.get("mode") == "unpremul":
                body.append(f"    vec4 {v} = vec4({c}.a > 1e-4 ? {c}.rgb / {c}.a : vec3(0.0), {c}.a);")
            else:
                body.append(f"    vec4 {v} = vec4({c}.rgb * {c}.a, {c}.a);")
            vars_map[(nid, 0)] = (v, "color")

        elif typ == "sh_mask":
            c = _get_in(nid, 0, "color", "_sample_lin(u_in, v_uv)", "color")
            m = _get_in(nid, 1, "float", "1.0", "float")
            v = f"v_{sv}_0"
            body.append(f"    float _mk_{sv} = clamp({m}, 0.0, 1.0); if ({pu['invert']} > 0.5) _mk_{sv} = 1.0 - _mk_{sv};")
            body.append(f"    vec4 {v} = vec4({c}.rgb, {c}.a * _mk_{sv});")
            vars_map[(nid, 0)] = (v, "color")

        elif typ == "sh_chromab":
            uv = _get_in(nid, 1, "vec2", "v_uv", "vec2")
            amt = _p("amount", 2)
            v = f"v_{sv}_0"
            body.append(f"    vec2 _ca_off_{sv} = ({pu['radial']} > 0.5) ? ({uv} - 0.5) * {amt} : vec2({amt}, 0.0);")
            body.append(f"    vec4 _ca_r_{sv} = _sample_lin(u_in, {uv} + _ca_off_{sv});")
            body.append(f"    vec4 _ca_g_{sv} = _sample_lin(u_in, {uv});")
            body.append(f"    vec4 _ca_b_{sv} = _sample_lin(u_in, {uv} - _ca_off_{sv});")
            body.append(f"    vec4 {v} = vec4(_ca_r_{sv}.r, _ca_g_{sv}.g, _ca_b_{sv}.b, _ca_g_{sv}.a);")
            vars_map[(nid, 0)] = (v, "color")

        elif typ == "sh_channel_copy":
            tgt = _get_in(nid, 0, "color", "_sample_lin(u_in, v_uv)", "color")
            src_c = _get_in(nid, 1, "color", "_sample_lin(u_in, v_uv)", "color")
            s_expr = {"r": f"{src_c}.r", "g": f"{src_c}.g", "b": f"{src_c}.b", "a": f"{src_c}.a"}.get(np_.get("src"), f"_lum({src_c}.rgb)")
            dst = np_.get("dst", "a")
            v = f"v_{sv}_0"
            body.append(f"    vec4 {v} = {tgt}; {v}.{dst} = {s_expr};")
            vars_map[(nid, 0)] = (v, "color")

        # ── Spatial Filters (Multi-pass / Convolution) ──
        elif spec.get("multipass"):
            mp = spec["multipass"]
            in_col = _get_in(nid, 0, "color", "_sample_lin(u_in, v_uv)", "color")
            # Capture this node's own uniform functions BEFORE _flush_uber_pass clears uniform_fns!
            my_unames = set(pu_u.values())
            my_ufns = [fn for fn in uniform_fns if any(k in my_unames for k in fn({}, None, 1, 1))]
            uniform_fns = [fn for fn in uniform_fns if fn not in my_ufns]
            pre_decls = [d for d in pre_decls if not any(un in d for un in my_unames)]
            if body:
                _flush_uber_pass(in_col)
            fn_mp = (lambda p, ctx, w, h, fns=my_ufns: {k: v for fn in fns for k, v in fn(p, ctx, w, h).items()})
            v = f"v_{sv}_0"
            if mp in ("gaussian", "box"):
                rad_u = pu_u["radius"]
                # Use downsampled premultiplied 2-pass blur so large radii never produce 17-tap ghosting/grid artifacts
                # Step 1: premultiply + downsample 4x; Step 2 & 3: smooth H/V blur; Step 4: unpremultiply
                frag_pm = _GLSL_COMMON + "void main() {\n    vec4 s = _sample_pm(u_in, v_uv);\n    o = vec4(_lin2srgb(s.rgb).bgr, s.a);\n}"
                if mp == "gaussian":
                    frag_h = _GLSL_COMMON + f"uniform float {rad_u};\nvoid main() {{\n    float step_px = max(0.0, {rad_u}) / 16.0;\n    vec2 px = vec2(step_px / max(1.0, u_size.x), 0.0);\n    vec4 acc = vec4(0.0); float wsum = 0.0;\n    for (int i = -8; i <= 8; i++) {{ float w = exp(-float(i*i)*0.055); acc += _sample_lin(u_in, v_uv + px * float(i)) * w; wsum += w; }}\n    vec4 res = acc / wsum; o = vec4(_lin2srgb(res.rgb).bgr, res.a);\n}}"
                    frag_v = _GLSL_COMMON + f"uniform float {rad_u};\nvoid main() {{\n    float step_px = max(0.0, {rad_u}) / 16.0;\n    vec2 px = vec2(0.0, step_px / max(1.0, u_size.y));\n    vec4 acc = vec4(0.0); float wsum = 0.0;\n    for (int i = -8; i <= 8; i++) {{ float w = exp(-float(i*i)*0.055); acc += _sample_lin(u_in, v_uv + px * float(i)) * w; wsum += w; }}\n    vec4 res = acc / wsum; o = vec4(_lin2srgb(res.rgb).bgr, res.a);\n}}"
                else:
                    frag_h = _GLSL_COMMON + f"uniform float {rad_u};\nvoid main() {{\n    float step_px = max(0.0, {rad_u}) / 16.0;\n    vec2 px = vec2(step_px / max(1.0, u_size.x), 0.0);\n    vec4 acc = vec4(0.0);\n    for (int i = -8; i <= 8; i++) {{ acc += _sample_lin(u_in, v_uv + px * float(i)); }}\n    vec4 res = acc / 17.0; o = vec4(_lin2srgb(res.rgb).bgr, res.a);\n}}"
                    frag_v = _GLSL_COMMON + f"uniform float {rad_u};\nvoid main() {{\n    float step_px = max(0.0, {rad_u}) / 16.0;\n    vec2 px = vec2(0.0, step_px / max(1.0, u_size.y));\n    vec4 acc = vec4(0.0);\n    for (int i = -8; i <= 8; i++) {{ acc += _sample_lin(u_in, v_uv + px * float(i)); }}\n    vec4 res = acc / 17.0; o = vec4(_lin2srgb(res.rgb).bgr, res.a);\n}}"
                frag_un = _GLSL_COMMON + "void main() {\n    vec4 res = _unpremul(_sample_lin(u_in, v_uv));\n    o = vec4(_lin2srgb(res.rgb).bgr, res.a);\n}"
                pass_specs.append({"frag": frag_pm, "kind": f"{mp}_pm", "uniforms": lambda p, ctx, w, h: {}})
                pass_specs.append({"frag": frag_h, "kind": f"{mp}_h", "uniforms": fn_mp})
                pass_specs.append({"frag": frag_v, "kind": f"{mp}_v", "uniforms": fn_mp})
                pass_specs.append({"frag": frag_un, "kind": f"{mp}_un", "uniforms": lambda p, ctx, w, h: {}})
            elif mp == "dir_blur":
                amt_u, ang_u = pu_u["amount"], pu_u["angle"]
                frag_db = _GLSL_COMMON + f"uniform float {amt_u}; uniform float {ang_u};\nvoid main() {{\n    float r = radians({ang_u}); vec2 dir = vec2(cos(r), sin(r)) * max(0.0, {amt_u}) / max(vec2(1.0), u_size) * 0.125;\n    vec4 acc = vec4(0.0);\n    for (int i = -8; i <= 8; i++) {{ acc += _sample_pm(u_in, v_uv + dir * float(i)); }}\n    vec4 res = _unpremul(acc / 17.0); o = vec4(_lin2srgb(res.rgb).bgr, res.a);\n}}"
                pass_specs.append({"frag": frag_db, "kind": "dir_blur", "uniforms": fn_mp})
            elif mp == "radial_blur":
                amt_u, cx_u, cy_u = pu_u["amount"], pu_u["cx"], pu_u["cy"]
                frag_rb = _GLSL_COMMON + f"uniform float {amt_u}; uniform float {cx_u}; uniform float {cy_u};\nvoid main() {{\n    vec2 ctr = vec2({cx_u}, {cy_u}); vec2 d = (v_uv - ctr) * {amt_u} * 0.1;\n    vec4 acc = vec4(0.0);\n    for (int i = 0; i < 16; i++) {{ acc += _sample_pm(u_in, v_uv - d * (float(i) / 15.0)); }}\n    vec4 res = _unpremul(acc / 16.0); o = vec4(_lin2srgb(res.rgb).bgr, res.a);\n}}"
                pass_specs.append({"frag": frag_rb, "kind": "radial_blur", "uniforms": fn_mp})
            elif mp == "sharpen":
                amt_u, rad_u = pu_u["amount"], pu_u["radius"]
                frag_sh = _GLSL_COMMON + f"uniform float {amt_u}; uniform float {rad_u};\nvoid main() {{\n    vec2 px = max(0.5, {rad_u}) / max(vec2(1.0), u_size);\n    vec4 c0 = _sample_lin(u_in, v_uv);\n    vec4 blur = _unpremul((_sample_pm(u_in, v_uv - vec2(px.x, 0.0)) + _sample_pm(u_in, v_uv + vec2(px.x, 0.0)) + _sample_pm(u_in, v_uv - vec2(0.0, px.y)) + _sample_pm(u_in, v_uv + vec2(0.0, px.y))) * 0.25);\n    vec4 res = vec4(max(vec3(0.0), c0.rgb + (c0.rgb - blur.rgb) * {amt_u}), c0.a);\n    o = vec4(_lin2srgb(res.rgb).bgr, res.a);\n}}"
                pass_specs.append({"frag": frag_sh, "kind": "sharpen", "uniforms": fn_mp})
            elif mp == "edge":
                gain_u = pu_u["gain"]
                frag_ed = _GLSL_COMMON + f"uniform float {gain_u};\nvoid main() {{\n    vec2 px = 1.0 / max(vec2(1.0), u_size);\n    vec3 l = _sample_lin(u_in, v_uv - vec2(px.x, 0.0)).rgb, r = _sample_lin(u_in, v_uv + vec2(px.x, 0.0)).rgb;\n    vec3 u = _sample_lin(u_in, v_uv - vec2(0.0, px.y)).rgb, d = _sample_lin(u_in, v_uv + vec2(0.0, px.y)).rgb;\n    float a = _sample_lin(u_in, v_uv).a;\n    vec3 g = sqrt((r - l)*(r - l) + (d - u)*(d - u)) * {gain_u};\n    o = vec4(_lin2srgb(g).bgr, a);\n}}"
                pass_specs.append({"frag": frag_ed, "kind": "edge", "uniforms": fn_mp})
            elif mp == "morph":
                rad_u = pu_u["radius"]
                op_m = "min" if np_.get("op") == "erode" else "max"
                frag_mo = _GLSL_COMMON + f"uniform float {rad_u};\nvoid main() {{\n    vec2 px = max(1.0, {rad_u}) / max(vec2(1.0), u_size);\n    vec4 res = _sample_lin(u_in, v_uv);\n    for (int j = -1; j <= 1; j++) for (int i = -1; i <= 1; i++) res = {op_m}(res, _sample_lin(u_in, v_uv + vec2(float(i), float(j)) * px));\n    o = vec4(_lin2srgb(res.rgb).bgr, res.a);\n}}"
                pass_specs.append({"frag": frag_mo, "kind": "morph", "uniforms": fn_mp})
            elif mp == "kernel":
                try:
                    ks = [float(x) for x in str(np_.get("kernel", "0,-1,0,-1,5,-1,0,-1,0")).replace(";", ",").split(",") if x.strip()]
                except Exception:
                    ks = []
                while len(ks) < 9: ks.append(0.0)
                k_terms = " + ".join(f"_sample_lin(u_in, v_uv + vec2({(idx % 3) - 1}.0, {(idx // 3) - 1}.0) * px) * {ks[idx]:.4f}" for idx in range(9))
                frag_kn = _GLSL_COMMON + f"void main() {{\n    vec2 px = 1.0 / max(vec2(1.0), u_size); float a = _sample_lin(u_in, v_uv).a;\n    vec4 res = {k_terms};\n    o = vec4(_lin2srgb(max(vec3(0.0), res.rgb)).bgr, a);\n}}"
                pass_specs.append({"frag": frag_kn, "kind": "kernel", "uniforms": lambda p, ctx, w, h: {}})
            else:
                # median 5-tap approximation
                frag_md = _GLSL_COMMON + "void main() {\n    vec2 px = 1.0 / max(vec2(1.0), u_size);\n    vec4 c0 = _sample_lin(u_in, v_uv), c1 = _sample_lin(u_in, v_uv - vec2(px.x, 0.0)), c2 = _sample_lin(u_in, v_uv + vec2(px.x, 0.0));\n    vec4 c3 = _sample_lin(u_in, v_uv - vec2(0.0, px.y)), c4 = _sample_lin(u_in, v_uv + vec2(0.0, px.y));\n    vec4 mn = min(min(c1, c2), min(c3, c4)), mx = max(max(c1, c2), max(c3, c4));\n    vec4 res = clamp(c0, mn, mx); o = vec4(_lin2srgb(res.rgb).bgr, res.a);\n}"
                pass_specs.append({"frag": frag_md, "kind": "median", "uniforms": lambda p, ctx, w, h: {}})
            # A wired parameter replaces the node's own value inside the filter shaders.
            new_passes = [ps for ps in pass_specs if ps["uniforms"] is fn_mp]
            for key, uname in pu_u.items():
                idx = sock_of.get(key)
                if idx is None or (nid, idx) not in links:
                    continue
                saved = (body, pre_decls, uniform_fns, dict(vars_map), cur_pass_idx)
                body, pre_decls, uniform_fns, cur_pass_idx = [], [], [], -1
                dflt = float(np_.get(key, next(x[3] for x in spec["params"] if x[0] == key)))
                val = _get_in(nid, idx, "float", repr(dflt))
                lines, decls, fns = body, list(dict.fromkeys(pre_decls)), list(uniform_fns)
                body, pre_decls, uniform_fns, cur_pass_idx = saved[0], saved[1], saved[2], saved[4]
                vars_map.clear()
                dict.update(vars_map, saved[3])
                main = "\n".join(lines + [f"    float {uname} = {val};"])
                for ps in new_passes:
                    ps["frag"] = ps["frag"].replace(f"uniform float {uname};", "\n".join(decls))
                    ps["frag"] = ps["frag"].replace("void main() {\n", "void main() {\n" + main + "\n", 1)
                    old = ps["uniforms"]
                    ps["uniforms"] = (lambda p, ctx, w, h, old=old, fns=fns:
                                      {**old(p, ctx, w, h), **{k: v for fn in fns for k, v in fn(p, ctx, w, h).items()}})
            body.append(f"    vec4 {v} = _sample_lin(u_in, v_uv);")
            cur_pass_idx += 1
            vars_map[(nid, 0)] = (v, "color")

        # ── Temporal & Multi-pass ──
        elif spec.get("temporal"):
            in_col = _get_in(nid, 0, "color", "_sample_lin(u_in, v_uv)", "color")
            v = f"v_{sv}_0"
            if spec["temporal"] == "flow":
                body.append(f"    vec4 _pv_{sv} = _sample_lin(u_prev, v_uv);")
                body.append(f"    vec2 {v} = vec2(_lum({in_col}.rgb) - _lum(_pv_{sv}.rgb)) * {pu['scale']};")
                vars_map[(nid, 0)] = (v, "vec2")
            else:
                mix_u = pu_u.get("decay") or pu_u.get("mix") or pu_u.get("blend") or "0.5"
                body.append(f"    vec4 _pv_{sv} = _sample_lin(u_prev, v_uv);")
                body.append(f"    vec4 {v} = mix({in_col}, _pv_{sv}, clamp({mix_u}, 0.0, 0.99));")
                vars_map[(nid, 0)] = (v, "color")

        # ── Output & Utility ──
        elif typ in ("sh_viewer", "sh_reroute", "sh_subgraph"):
            in_c = _get_in(nid, 0, "color", "_sample_lin(u_in, v_uv)", "color")
            v = f"v_{sv}_0"
            body.append(f"    vec4 {v} = {in_c};")
            vars_map[(nid, 0)] = (v, "color")
            if nid == target_id and typ == "sh_viewer":
                _flush_uber_pass(v)

        elif typ == "sh_custom_code":
            a = _get_in(nid, 0, "color", "_sample_lin(u_in, v_uv)", "color")
            b = _p("b", 1)
            uv = _get_in(nid, 2, "vec2", "v_uv", "vec2")
            code_expr = str(np_.get("code") or "A * b").strip() or "A"
            # Safe symbol substitution
            expr = re.sub(r"\bA\b", f"({a})", code_expr)
            expr = re.sub(r"\bb\b", f"({b})", expr)
            expr = re.sub(r"\bUV\b", f"({uv})", expr)
            v = f"v_{sv}_0"
            body.append(f"    vec4 {v} = vec4({expr});")
            vars_map[(nid, 0)] = (v, "color")

    if not pass_specs:
        # Fallback if target was not flushed (e.g. muted output)
        _flush_uber_pass("_sample_lin(u_in, v_uv)")

    culled = [nid for nid in nodes if nid not in set(order)]
    debug_info = {
        "total_nodes": len(nodes),
        "active_order": list(order),
        "culled_ids": culled,
        "target_id": target_id,
        "casts": casts,
        "passes": [{"kind": ps["kind"], "frag": ps["frag"]} for ps in pass_specs],
        "warnings": list(warnings),
    }
    return ShaderCompiledEffect(graph, pass_specs, warnings, debug_info=debug_info)
