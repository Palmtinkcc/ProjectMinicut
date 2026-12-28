"""Frame renderer: compositing, masks, text, compound clips and the background preview worker."""
from ..shared.deps import *
from ..shared.core import *
from ..shared.compound import compound_identity, inner_layers
from .nodegraph import *
from . import textfx
from . import textgl as _TGL
from .effects import apply_effects, clip_spills, time_used, TEXT_FX, _effect_param_value
from .fastcomp import blend_into, blend_mode, visible_rect, resize_part, covers_canvas, to_cv_matrix
from .gpu import GPU
from . import meshgl as _meshgl
from . import ramgov as _ramgov
from . import effects as _EFX
from . import devstats as _DS
try: from . import glfx as _GFX                      # render core, step 3: effects on the GPU (None when OpenGL is not there)
except Exception: _GFX = None
from . import rprof as _rp                  # Patch 47: frame stage profiler (off unless MINICUT_RPROF=1)
from .perf import lower_thread_priority


_text_cache = OrderedDict()


def _mc37_composite_path(path, reason=None):
    """Log only path transitions, so diagnostics reveal the actual compositor without flooding the log."""
    _rp.note("path", path)
    _DS.set_engine({"meshgl": "GPU", "gpu": "GPU", "cpu": "CPU"}.get(path, path))
    try:
        prev = getattr(_TLS, "_mc37_composite_path", None)
        key = (path, reason)
        if prev != key:
            from .debug_trace import trace_event
            trace_event("compositor_path", path=path, reason=reason,
                        selected_mode=getattr(GPU, "mode", "unknown"),
                        gpu_status=getattr(GPU, "status", "unknown"))
            _TLS._mc37_composite_path = key
    except Exception:
        pass


def _bend_path(path, degrees):
    """Bend a text outline onto an arc. The points are moved, not the letters, so Thai marks stay on their base letter."""
    box = path.boundingRect(); cx, cy = box.center().x(), box.center().y()
    rad = box.width() / math.radians(degrees); out = QPainterPath(); out.setFillRule(path.fillRule())
    for poly in path.toSubpathPolygons():
        pts = []
        seq = list(poly)
        for a, b in zip(seq, seq[1:]):
            n = max(1, int(math.hypot(b.x() - a.x(), b.y() - a.y()) / 3))          # long straight edges must bend too
            for i in range(n):
                x = a.x() + (b.x() - a.x()) * i / n - cx; y = a.y() + (b.y() - a.y()) * i / n - cy
                ang = x / rad; r = rad - y
                pts.append(QPointF(r * math.sin(ang), rad - r * math.cos(ang)))
        if pts: out.addPolygon(QPolygonF(pts)); out.closeSubpath()
    return out


def text_at(c, lt):
    """A text clip with its animated shape values taken at local time lt (rounded, so the caches get hits)."""
    if c.get("kind") != "text": return c
    out = dict(c); total = {"tspace": 0.0, "tskew": 0.0, "tcurve": 0.0}
    tfx = []
    for e in c.get("effects", []):
        spec = textfx.SPECS.get(e.get("type"))
        if spec and e.get("on", True):
            vals = []
            for key, _label, kind, dflt, _lo, _hi in spec[1]:
                v = _effect_param_value(e, key, lt, dflt)
                vals.append((key, round(float(v), 1) if kind in ("float", "int") else v))
            tfx.append((e["type"], tuple(vals)))
        k = TEXT_FX.get(e.get("type"))
        if k and e.get("on", True): total[k] += float(_effect_param_value(e, "amount", lt, 0.0))
    for k, step in (("tspace", 0.5), ("tskew", 0.5), ("tcurve", 1.0)): out[k] = round(total[k] / step) * step
    out["tfx"] = tuple(tfx)
    return out


def render_text(c, q):
    q = max(0.05, q)
    key = (c["text"], c["font"], c["fsize"], c["tcolor"], c["stroke"], c["scolor"], c["bold"], round(q, 3),
           c.get("tspace", 0), c.get("tskew", 0), c.get("tcurve", 0), c.get("tfx", ()))
    if key in _text_cache: _text_cache.move_to_end(key); return _text_cache[key]
    font = QFont(c["font"]); font.setPixelSize(max(1, int(c["fsize"] * q))); font.setBold(bool(c["bold"]))
    
    space, skew, curve = c.get("tspace", 0), c.get("tskew", 0), c.get("tcurve", 0)
    if space: font.setLetterSpacing(QFont.AbsoluteSpacing, space * q)
    fm = QFontMetrics(font); lines = (c["text"] or " ").split("\n")
    sw = int(c["stroke"] * q); pad = sw + 4
    w = max(1, max(fm.horizontalAdvance(l) for l in lines)) + 2 * pad; h = fm.height() * len(lines) + 2 * pad
    fx = [(t, dict(p)) for t, p in c.get("tfx", ())]
    path = textfx.letters_path(lines, font, fm, w - 2 * pad, fx); path.translate(pad, pad)
    path = textfx.warp(path, fx)
    if skew or curve or any(t in textfx.SHAPE or t in textfx.LETTER for t, _ in fx):          # the picture is sized to the new shape, so nothing is cut off
        if curve: path = _bend_path(path, curve)
        if skew:
            path = QTransform().shear(-math.tan(math.radians(skew)), 0).map(path)
        box = path.boundingRect(); w = max(1, int(math.ceil(box.width()))) + 2 * pad; h = max(1, int(math.ceil(box.height()))) + 2 * pad
        path.translate(pad - box.left(), pad - box.top())
    # Tall marks (Thai tone marks above a vowel) reach past the font's line box: grow both sides so the centre stays put.
    box = path.boundingRect(); m = sw + 1
    gx = max(0, int(math.ceil(max(m - box.left(), box.right() + m - w)))); gy = max(0, int(math.ceil(max(m - box.top(), box.bottom() + m - h))))
    if gx or gy: path.translate(gx, gy); w += 2 * gx; h += 2 * gy
    extra = textfx.margin(fx, q)
    if extra: path.translate(extra, extra); w += 2 * extra; h += 2 * extra
    mid = path.boundingRect().center().x()
    rows = [(mid - fm.horizontalAdvance(l) / 2, mid + fm.horizontalAdvance(l) / 2,
             (h - fm.height() * len(lines)) / 2 + fm.ascent() + i * fm.height(), fm.ascent()) for i, l in enumerate(lines)]
    img = textfx.paint(path, w, h, q, c, sw, fx, rows)
    img = img.convertToFormat(QImage.Format_ARGB32)
    arr = np.frombuffer(img.constBits(), np.uint8, count=img.sizeInBytes()).reshape(h, img.bytesPerLine())[:, :w * 4]
    arr = arr.reshape(h, w, 4).copy()   # memory order = B,G,R,A
    _text_cache[key] = arr
    while len(_text_cache) > 64: _text_cache.popitem(last=False)
    return arr


MASKS = ["None", "Split", "Filmstrip", "Circle", "Rect", "Heart", "Star", "Custom", "Image"]


CUSTOM_MASKS = set(MASKS) - {"None"}


MASK_DEFAULT = {"cx": .5, "cy": .5, "w": .6, "h": .6, "rot": 0.0, "round": 0.0, "invert": False, "pts": [], "img": "", "channel": "alpha"}


def _mask_shape(c):
    d = c.get("mask_shape")
    if not isinstance(d, dict): d = {}; c["mask_shape"] = d
    for k, v in MASK_DEFAULT.items(): d.setdefault(k, copy.deepcopy(v))
    return d


def mask_polygon(shape, ms, iw, ih):
    cx, cy = ms["cx"] * iw, ms["cy"] * ih
    a, b = max(1.0, ms["w"] * iw / 2), max(1.0, ms["h"] * ih / 2)
    if shape == "Custom":
        pts = ms.get("pts") or []
        return np.array([[x * iw, y * ih] for x, y in pts], np.float32) if len(pts) >= 3 else None
    if shape == "Circle":
        t = np.linspace(0, 2 * np.pi, 96, endpoint=False); P = np.stack([np.cos(t) * a, np.sin(t) * b], 1)
    elif shape == "Rect":
        rr = min(a, b) * float(ms.get("round", 0))
        if rr < 1: P = np.array([[-a, -b], [a, -b], [a, b], [-a, b]], np.float32)
        else:
            P = []
            for sx, sy, st in ((1, -1, -90), (1, 1, 0), (-1, 1, 90), (-1, -1, 180)):
                ccx, ccy = sx * (a - rr), sy * (b - rr)
                for k in range(9):
                    ang = math.radians(st + k * 90 / 8); P.append([ccx + rr * math.cos(ang), ccy + rr * math.sin(ang)])
            P = np.array(P, np.float32)
    elif shape == "Heart":
        t = np.linspace(0, 2 * np.pi, 120, endpoint=False)
        x = 16 * np.sin(t) ** 3; y = -(13 * np.cos(t) - 5 * np.cos(2 * t) - 2 * np.cos(3 * t) - np.cos(4 * t))
        P = np.stack([x / 16 * a, (y - 2.6) / 14.4 * b], 1)
    elif shape == "Star":
        k = np.arange(10); ang = -np.pi / 2 + k * np.pi / 5; r = np.where(k % 2 == 0, 1.0, 0.42)
        P = np.stack([np.cos(ang) * r * a, np.sin(ang) * r * b], 1)
    else: return None
    th = math.radians(ms.get("rot", 0)); R = np.array([[math.cos(th), -math.sin(th)], [math.sin(th), math.cos(th)]], np.float32)
    return np.asarray(P, np.float32) @ R.T + np.array([cx, cy], np.float32)


IMG_MASK_CACHE = OrderedDict()


def _image_mask(path, iw, ih, channel="alpha"):
    """Mask from an image of the project: its alpha (transparency) or its brightness, resized to the clip frame."""
    if not path or not os.path.isfile(path): return None
    key = (path, os.path.getmtime(path))
    img = IMG_MASK_CACHE.get(key)
    if img is None:
        img = cv2.imread(path, cv2.IMREAD_UNCHANGED)
        if img is None: return None
        if img.ndim == 2: img = cv2.cvtColor(img, cv2.COLOR_GRAY2BGRA)
        elif img.shape[2] == 3: img = cv2.cvtColor(img, cv2.COLOR_BGR2BGRA)
        if img.dtype != np.uint8: img = (img / 256).astype(np.uint8)
        IMG_MASK_CACHE[key] = img
        while len(IMG_MASK_CACHE) > 6: IMG_MASK_CACHE.popitem(last=False)
    src = img[..., 3] if channel == "alpha" else cv2.cvtColor(img[..., :3], cv2.COLOR_BGR2GRAY)
    return cv2.resize(src, (max(1, int(iw)), max(1, int(ih))), interpolation=cv2.INTER_LINEAR)


def layer_list(c):
    """The base mask of the clip followed by its extra mask layers (each: mode add / subtract / intersect)."""
    base = {"mode": "add", "mask": c.get("mask", "None"), "mask_shape": c.get("mask_shape") or {}, "mask_feather": c.get("mask_feather", 0)}
    return [base] + [L for L in (c.get("mask_layers") or []) if isinstance(L, dict)]


def clip_has_mask(c):
    return any(L.get("mask", "None") in CUSTOM_MASKS for L in layer_list(c))


def combined_mask(c, iw, ih):
    """All layers combined into one 0..255 mask (None when there is nothing to show)."""
    acc = None
    for L in layer_list(c):
        if L.get("mask", "None") not in CUSTOM_MASKS: continue
        ms = dict(MASK_DEFAULT, **(L.get("mask_shape") or {}))
        m = mask_alpha(L["mask"], ms, iw, ih, L.get("mask_feather", 0))
        if m is None: continue
        f = m.astype(np.float32) * (1.0 / 255); mode = L.get("mode", "add")
        if acc is None:
            if mode != "add": continue          # nothing to subtract from yet
            acc = f
        elif mode == "subtract": acc = acc * (1.0 - f)
        elif mode == "intersect": acc = acc * f
        else: acc = acc + f - acc * f
    if acc is None: return None
    return np.clip(acc * 255 + .5, 0, 255).astype(np.uint8)


def mask_alpha(shape, ms, iw, ih, feather):
    if shape == "Image":
        m = _image_mask(ms.get("img", ""), iw, ih, ms.get("channel", "alpha"))
        if m is None: return None
    elif shape in ("Split", "Filmstrip"):
        cx, cy = ms["cx"] * iw, ms["cy"] * ih; th = math.radians(ms.get("rot", 0))
        nx, ny = -math.sin(th), math.cos(th)
        yy = np.arange(ih, dtype=np.float32)[:, None]; xx = np.arange(iw, dtype=np.float32)[None, :]
        d = (xx - cx) * nx + (yy - cy) * ny
        m = ((d >= 0) if shape == "Split" else (np.abs(d) <= ms["h"] * ih / 2)).astype(np.uint8) * 255
    else:
        poly = mask_polygon(shape, ms, iw, ih)
        if poly is None: return None
        m = np.zeros((ih, iw), np.uint8)
        cv2.fillPoly(m, [np.round(poly * 16).astype(np.int32)], 255, cv2.LINE_AA, shift=4)
    f = float(feather or 0)
    if f > 0: m = cv2.GaussianBlur(m, (0, 0), max(.5, f / 100 * .12 * min(iw, ih)))
    if ms.get("invert"): m = 255 - m
    return m


def _blend(mode, b, t):
    if mode == "add": return np.minimum(b + t, 1)
    if mode == "multiply": return b * t
    if mode == "screen": return 1 - (1 - b) * (1 - t)
    if mode == "overlay": return np.where(b < .5, 2 * b * t, 1 - 2 * (1 - b) * (1 - t))
    if mode == "soft light": return (1 - 2 * t) * b * b + 2 * t * b
    if mode == "darken": return np.minimum(b, t)
    if mode == "lighten": return np.maximum(b, t)
    if mode == "difference": return np.abs(b - t)
    if mode == "subtract": return np.maximum(b - t, 0)
    return t


_TLS = threading.local()      # .preview = True on the preview thread (only that thread may use the GPU); .depth = render() nesting


def clip_origin(c):
    """(ox, oy): the pivot of the media in percent of the media size, measured from the centre of the media ([0, 0] = centre)."""
    o = c.get("origin")
    try: return float(o[0]), float(o[1])
    except Exception: return 0.0, 0.0


def origin_vec(ox, oy, bw, bh, sx, sy, rot):
    """(dx, dy) in project pixels from the centre of the media to a point of it that is (ox, oy) percent of the media size away from the
    centre, with the scale (sx, sy in %) and the rotation (degrees) of the clip applied."""
    lx, ly = ox / 100.0 * bw * sx / 100.0, oy / 100.0 * bh * sy / 100.0; th = math.radians(rot); cs, sn = math.cos(th), math.sin(th)
    return lx * cs - ly * sn, lx * sn + ly * cs


def origin_shift(c, bw, bh, sx, sy, rot):
    """(dx, dy) in project pixels from the origin of the media to its centre. Position X / Y put the ORIGIN on the canvas, and the
    media turns and scales around it, so the centre of the media lies this far from the (x, y) point. (0, 0) when the origin is the centre."""
    ox, oy = clip_origin(c)
    if ox == 0.0 and oy == 0.0: return 0.0, 0.0
    dx, dy = origin_vec(ox, oy, bw, bh, sx, sy, rot); return -dx, -dy


class Renderer:
    def __init__(self, pool):
        self.pool = pool; self.lut_cache = {}; self.version = 0; _ramgov.register(self)   # bumped on every project change (see clear_preview_cache)
        # Rendered frames are kept for repeated scrubbing; the limit is in bytes (Settings -> Preview RAM cache).
        self.preview_cache = OrderedDict(); self.preview_cache_bytes = 300e6; self._pc_bytes = 0
        self._fx_cache = OrderedDict(); self._fx_bytes = 0; self._fx_lock = threading.Lock(); self._fx_still = {}      # _fx_still: (clip, effects) -> True when that stack gives the same picture at every moment
        self._src_lock = threading.RLock(); self._cache_lock = threading.RLock(); self._mask_cache = OrderedDict()
        self._csrc = OrderedDict()
        def make_compound(c):
            # Patch 38: one source per compound clip (the pool used to build a NEW one for every call, so its frame cache never worked and a
            # compound inside a compound was drawn again and again: ~9 composition passes per frame). Only the preview thread reuses them: it
            # draws from a snapshot that stays the same object until the project changes.
            if not getattr(_TLS, "preview", False): return CompoundSource(c, self)
            e = self._csrc.get(id(c))
            if e is not None and e[0] is c: self._csrc.move_to_end(id(c)); return e[1]
            src = CompoundSource(c, self); self._csrc[id(c)] = (c, src)
            while len(self._csrc) > 64: self._csrc.popitem(last=False)
            return src
        pool.make_compound = make_compound      # lets the pool build compound-clip sources
    def clear_preview_cache(self):
        self.version += 1   # every edit calls this, so the version tells the preview when the project changed
        with self._cache_lock:
            self.preview_cache.clear()
            self._pc_bytes = 0
        # Effect outputs have their own cache separate from preview frames. Clear it too
        # on edits so changing/adding/removing effect keyframes cannot leave an old
        # processed frame visible during scrubbing or playback.
        fx_lock = getattr(self, "_fx_lock", None)
        if fx_lock is not None:
            with fx_lock:
                self._fx_cache.clear()
                self._fx_bytes = 0
                self._fx_still.clear()
        # Mask shapes are cached separately; clear them too so edits to mask
        # controls (position, feather, invert, etc.) appear in the preview at once.
        self._mask_cache.clear()
    def _preroll(self, proj, t):
        """Patch 54: while the preview plays, the next video clip of every file (it starts within the next 3 s) gets its reader moved to its
        first frame in the background (see VideoSource.prewarm); a file that is not open yet is opened in the background. Nothing is done when
        the clip simply goes on where the one before ends (no jump). No work on this thread beyond a short look at the clip list, at most
        ten times a second."""
        now = time.monotonic()
        if now - self.__dict__.get("_pr_t", 0.0) < 0.1: return
        self._pr_t = now
        from .media import proxy_sources
        horizon = float(CFG.get("preroll_s", 3.0)); items = proxy_sources(proj.clips); active = {}; soon = []
        for c, off in items:
            if c.get("kind") != "video" or not c.get("path"): continue
            s = c["start"] + off
            if s <= t < s + c["dur"]: active.setdefault(c["path"], []).append((c, s))
            elif t < s <= t + horizon: soon.append((s, c))
        soon.sort(key=lambda x: x[0]); done = set()
        for s, c in soon:
            path = c["path"]
            if path in done: continue                      # only the nearest clip of each file: one helper reader per file
            done.add(path); src = self.pool.src.get(path); fps = getattr(src, "fps", 0) or 30; first = src_time(c, 0.0)
            if any(s <= a_s + a["dur"] + 1e-3 and abs(src_time(a, s - a_s) - first) < 2.0 / fps for a, a_s in active.get(path, ())): continue
            if src is None:
                key = ("open", path)
                if key in self.__dict__.setdefault("_pr_open", set()): continue
                self._pr_open.add(key)
                def op(c=c, key=key):
                    try:
                        s2 = self.pool.get(c)
                        if s2 is not None and hasattr(s2, "prewarm"): s2.prewarm(int(src_time(c, 0.0) * (getattr(s2, "fps", 0) or 30) + 1e-6))
                    finally: self._pr_open.discard(key)
                threading.Thread(target=op, name="MiniCutPreOpen", daemon=True).start()
            elif hasattr(src, "prewarm"): src.prewarm(int(first * fps + 1e-6))
    def render_cached(self, proj, t, q, fast=False, ver=None, fp=None):
        _ramgov.check()                                            # Patch 46: above the RAM limit -> the caches are trimmed (read once a second)
        if self.live_play and getattr(_TLS, "preview", False):
            try: self._preroll(proj, t)
            except Exception: pass
        fps = max(1, proj.fps); frame = int(round(max(0.0, t) * fps))
        # The frame key is the project content (a fingerprint of everything that is drawn) plus the version.
        if fp is None:
            try: fp = hash(json.dumps([proj.clips, proj.tracks, proj.bg, proj.w, proj.h, getattr(proj, "graph", None)], sort_keys=True, default=str))
            except Exception: fp = id(proj)
        sig = (fp, self.version if ver is None else ver)
        key = (sig, frame, round(float(q), 3), bool(fast))
        with self._cache_lock:
            hit = self.preview_cache.get(key)
            if hit is not None: self.preview_cache.move_to_end(key); return hit
        img = self.render(proj, frame / fps, q, fast)
        with self._cache_lock:
            self.preview_cache[key] = img; self._pc_bytes += img.nbytes
            while self._pc_bytes > self.preview_cache_bytes and len(self.preview_cache) > 1:
                self._pc_bytes -= self.preview_cache.popitem(last=False)[1].nbytes
        return img
    def base_size(self, proj, c):
        if c["kind"] == "fxbox": return None
        if c["kind"] == "text":
            img = render_text(c, 1.0); return img.shape[1], img.shape[0]
        src = self.pool.get(c)
        if not src or not src.w: return None
        f = min(proj.w / src.w, proj.h / src.h); return src.w * f, src.h * f
    def geometry(self, proj, c, t):
        c = node_apply(proj, c, t, ui=True); c = text_at(c, t - c["start"])
        bs = self.base_size(proj, c)
        if not bs: return None
        lt = t - c["start"]; x, y, sx, sy, rot = (prop_at(c, k, lt) for k in ("x", "y", "sx", "sy", "rot"))
        hw, hh = bs[0] * sx / 200, bs[1] * sy / 200; th = math.radians(rot); cs, sn = math.cos(th), math.sin(th)
        cx, cy = proj.w / 2 + x, proj.h / 2 + y
        odx, ody = origin_shift(c, bs[0], bs[1], sx, sy, rot); cx += odx; cy += ody      # the origin sits on (x, y); the centre of the media is offset from it
        return [(cx + lx * cs - ly * sn, cy + lx * sn + ly * cs) for lx, ly in ((-hw, -hh), (hw, -hh), (hw, hh), (-hw, hh))]

    # ---------------------------------------------------------------- planning (cheap: no decoding)
    def _plan(self, proj, c, t, q):
        """Where and how a clip is drawn at time t: size, place, rotation, opacity. None when nothing is drawn."""
        lt = t - c["start"]; op = prop_at(c, "opacity", lt) / 100
        sx, sy = prop_at(c, "sx", lt), prop_at(c, "sy", lt)
        if op <= 0.001 or abs(sx) < .01 or abs(sy) < .01: return None
        c = text_at(c, lt)
        bs = self.base_size(proj, c)
        if not bs: return None
        bw, bh = bs; rot = prop_at(c, "rot", lt); odx, ody = origin_shift(c, bw, bh, sx, sy, rot)
        return {"c": c, "lt": lt, "op": op, "sx": sx, "sy": sy, "bw": bw, "bh": bh, "ms": max(abs(sx), abs(sy)) / 100,
                "rot": rot, "cx": (proj.w / 2 + prop_at(c, "x", lt) + odx) * q, "cy": (proj.h / 2 + prop_at(c, "y", lt) + ody) * q,
                "dw": bw * q * abs(sx) / 100, "dh": bh * q * abs(sy) / 100, "W": max(2, int(round(proj.w * q))), "H": max(2, int(round(proj.h * q)))}
    @staticmethod
    def _hides_everything_below(p, W, H):
        """True when this layer is opaque and covers the whole picture, so the layers under it never need to be decoded."""
        c = p["c"]
        if c["kind"] != "video" or p["op"] < 0.999 or c.get("blend", "normal") != "normal": return False      # a compound clip may have transparent parts
        if c.get("effects") or clip_has_mask(c): return False
        return covers_canvas(p["cx"], p["cy"], p["dw"], p["dh"], W, H, p["rot"])
    def _expand(self, proj, c, t, q, out, depth):
        """Add the plan of clip c to out. A compound clip with nothing of its own to apply is not drawn as a picture: the clips inside it are
        planned instead, in its place (any depth), so they are composited by the normal (GPU) path with no extra layer."""
        if c.get("kind") == "fxbox":          # effect box: no picture of its own, its effects act on everything drawn below it
            if any(e.get("on", True) for e in (c.get("effects") or ())): out.append({"c": c, "lt": t - c["start"], "op": 1.0, "fx": True})
            return
        if depth == 0: c = node_apply(proj, c, t)
        if (c.get("kind") == "compound" and depth < 8 and compound_identity(c, t - c["start"], proj.w, proj.h) and not clip_has_mask(c)
                and not any(k.get("kind") == "fxbox" for k in c.get("children", ()))):
            for k in inner_layers(c, t): self._expand(proj, k, t, q, out, depth + 1)
            return
        p = self._plan(proj, c, t, q)
        if p: out.append(p)
    def _plans(self, proj, t, q, W, H):
        plans = []
        # Build a per-track index of clips that are active at time t so we do
        # one pass over proj.clips instead of one pass per visible track.
        by_track = {}
        for c in proj.clips:
            if c["start"] <= t < c["start"] + c["dur"]:
                by_track.setdefault(c["track"], []).append(c)
        for tr in reversed([tr for tr in proj.tracks if tr["kind"] == "video"]):
            if tr["hidden"]: continue
            for c in by_track.get(tr["id"], ()):
                try: self._expand(proj, c, t, q, plans, 0)
                except Exception as ex: print("composite error:", ex)
        for i in range(len(plans) - 1, -1, -1):
            if self._hides_everything_below(plans[i], W, H): return plans[i:]
        return plans

    # ---------------------------------------------------------------- the clip's picture
    def _layer_image(self, p, q, fast, gpu=False, bg=None, mesh=None):
        """(picture, opaque). The picture is BGR when it is fully opaque, otherwise BGRA. Video without effects is used as it
        comes from the decoder (no resize, no copy); the one resize happens when the layer is placed.
        bg: BGR canvas snapshot of layers beneath this one (for copy_background effect).
        mesh: the GPU engine (meshgl) when the frame is composed on the GPU: a video frame is then handed over as it is (the GPU scales it) and
        a Bone2D clip without effects comes back as a MeshJob, drawn by the GPU straight into the frame."""
        c = p["c"]; kind = c["kind"]; lt = p["lt"]; has_fx = bool(c.get("effects")) or clip_has_mask(c)
        if kind == "text":
            q_t = min(4.0, max(0.1, math.ceil(q * p["ms"] * 4) / 4))
            if mesh is not None and _GFX is not None and _GFX.active() and not os.environ.get("MINICUT_NO_GPU_TEXT") and not clip_spills(c):
                fxi = self._gpu_fx_items(c, lt, None) if has_fx else None
                if not has_fx or fxi is not None:
                    tx_res = _TGL.build_text_passes(c, q_t)
                    if tx_res is not None:
                        tx_passes, tx_planes, tw, th = tx_res
                        if max(tw, th) <= mesh.max_tex:
                            base_job = _meshgl.CompoundJob(tw, th, [])
                            if has_fx:
                                fj = self._gpu_fx_job(c, p, base_job, fast, mesh, fxi)
                                if fj is not None:
                                    fj.groups = [tx_passes] + list(fj.groups)
                                    fj.planes.update(tx_planes)
                                    return fj, False
                            else:
                                return _meshgl.EffectJob(base_job, [tx_passes], tw, th, cache=False, planes=tx_planes), False
            if mesh is not None and _GFX is not None and _GFX.active() and not os.environ.get("MINICUT_NO_GPU_TEXT") and clip_spills(c):
                job = self._gpu_text_spill(c, p, q_t, fast, mesh)
                if job is not None: return job, False
            img = render_text(c, q_t)
        else:
            src = self.pool.get(c)
            if not src: return None, False
            alpha_src = getattr(src, "has_alpha", False)          # a Better Chroma Key render: colour + matte, never the opaque shortcuts
            if kind == "video" and not has_fx and (mesh is not None or not gpu) and not alpha_src: return src.raw_frame(src_time(c, lt)), True
            ds = min(1.0, max(0.125, math.ceil(p["bw"] * q * p["ms"] / src.w * 4) / 4))
            ts = src_time(c, lt) if kind != "image" else 0
            fxi = self._gpu_fx_items(c, lt, None) if (mesh is not None and has_fx and kind in ("bone2d", "compound")) else None          # decided before the picture is made
            if mesh is not None and kind == "bone2d" and (not has_fx or fxi is not None) and hasattr(src, "gpu_job"):
                job = src.gpu_job(ts, ds)
                if job is not None:
                    if not has_fx: return job, False
                    fj = self._gpu_fx_job(c, p, job, fast, mesh, fxi)
                    if fj is not None: return fj, False
            if mesh is not None and kind == "compound" and (not has_fx or fxi is not None) and hasattr(src, "proj"):
                job = self._compound_job(src, ts, ds, mesh)
                if job is not None:
                    if not has_fx: return job, False
                    fj = self._gpu_fx_job(c, p, job, fast, mesh, fxi)
                    if fj is not None: return fj, False
            if not has_fx and not gpu:
                if kind == "compound": return src.frame_auto(ts, ds)
                if kind == "image" and getattr(src, "opaque", False): return src.frame_bgr(ds), True
            if has_fx and kind != "compound" and self.live_play and getattr(_TLS, "preview", False) and CFG.get("fx_adapt", True):
                s = self._fx_scale(c)
                if s < 0.999: ds = max(0.125, math.floor(ds * s * 8) / 8.0)       # Patch 40: the effect runs on fewer pixels, the placement scales it up
            img = src.frame_bgr(ts, ds) if (kind == "video" and has_fx and not alpha_src and not clip_has_mask(c) and not clip_spills(c) and hasattr(src, "frame_bgr")) else src.frame(ts, ds)      # Patch 34: effects work on 3 channels when they can
        if has_fx:
            if mesh is not None and isinstance(img, np.ndarray):          # a picture with effects: the effects run on the GPU when all of them can
                fj = self._gpu_fx_job(c, p, img, fast, mesh)
                if fj is not None: return fj, False
            if clip_spills(c):
                big, inner = self._pad_for_spill(p, img)
                return self._effects_cached(c, big, p, fast, inner, bg=bg), False
            img = self._effects_cached(c, img, p, fast, bg=bg)
        return img, False
    FX_BYTES = 200e6          # budget of the effect-picture cache of one preview renderer (render/ramgov.py)
    export_mode = False       # True on the renderers of an export: small caches (nothing is drawn twice)
    live_play = False         # True while the preview plays or a slider moves (set by the app); the export renderer never sets it
    @staticmethod
    def _spill_pad(p, iw, ih, ratio=False):
        """(px, py): how many picture pixels an effect may draw outside the media, on each side. It reaches as far as the picture frame (nothing
        is seen beyond it), in steps of 1/8 of the media size so that moving the media does not change the layer on every frame, and within a
        pixel budget so a small media does not make a huge layer."""
        W, H, dw, dh = p["W"], p["H"], p["dw"], p["dh"]
        if dw < 1 or dh < 1: return 0, 0
        cx, cy = p["cx"], p["cy"]
        if abs(p["rot"]) > 0.01: hx = hy = math.hypot(max(cx, W - cx), max(cy, H - cy))
        else: hx, hy = max(cx, W - cx), max(cy, H - cy)
        ax = math.ceil(max(0.0, (hx - dw / 2) / dw) * 8) / 8.0; ay = math.ceil(max(0.0, (hy - dh / 2) / dh) * 8) / 8.0       # a part of the media size
        cap = max(1.6 * W * H / (dw * dh), 2.25); s = 1.0                  # area of the layer / area of the media
        for _ in range(16):
            if (1 + 2 * ax * s) * (1 + 2 * ay * s) <= cap: break
            s *= 0.8
        if ratio: return ax * s, ay * s
        return int(round(iw * ax * s)), int(round(ih * ay * s))
    def spill_ratio(self, proj, c, t):
        """(ax, ay): how far an effect that spills may draw beyond each side of the media, as a part of the media width / height (what the
        preview overlay needs to find a point of the padded picture on the screen). (0, 0) when the clip does not spill."""
        try:
            if not clip_spills(c): return 0.0, 0.0
            p = self._plan(proj, node_apply(proj, c, t), t, 1.0)
            return self._spill_pad(p, 1, 1, ratio=True) if p else (0.0, 0.0)
        except Exception: return 0.0, 0.0
    def _gpu_text_spill(self, c, p, q_t, fast, mesh):
        """Text with "Spill outside the media" effects, drawn and processed on the GPU. None: the CPU path does it
        (a mask, an effect without spill or without a GPU version, too big)."""
        if clip_has_mask(c): return None
        for e in c.get("effects") or []:
            t = e.get("type"); spec = _EFX.FX.get(t)
            if not e.get("on", True) or spec is None or t.startswith(("tx_", "text_")): continue
            if not e.get("spill") or spec.get("area"): return None
        items = self._gpu_fx_items(c, p["lt"], None, spill_ok=True)
        if not items: return None
        first = _TGL.build_text_passes(c, q_t)
        if first is None: return None
        tw, th = first[2], first[3]; px, py = self._spill_pad(p, tw, th)
        passes, planes, w, h = _TGL.build_text_passes(c, q_t, (px, py))
        if max(w, h) > mesh.max_tex: return None
        q2 = dict(p)
        for key, f in (("bw", w / float(tw)), ("bh", h / float(th)), ("dw", w / float(tw)), ("dh", h / float(th))): q2[key] = p[key] * f
        q2["_inner"] = (px, py, px + tw, py + th)
        fj = self._gpu_fx_job(c, q2, _meshgl.CompoundJob(w, h, []), fast, mesh, items)
        if fj is None: return None
        for key in ("bw", "bh", "dw", "dh"): p[key] = q2[key]          # the layer is that much bigger, around the same centre
        fj.groups = [passes] + list(fj.groups); fj.planes.update(planes)
        return fj
    def _pad_for_spill(self, p, img):
        """The media with an empty border around it, for effects that draw outside the media: (picture, (x0, y0, x1, y1) of the media in it).
        The media keeps its size and place: the plan is told that the layer is that much bigger, around the same centre."""
        ih, iw = img.shape[:2]; px, py = self._spill_pad(p, iw, ih); big = np.zeros((ih + 2 * py, iw + 2 * px, 4), np.uint8)
        if img.ndim == 3 and img.shape[2] == 3: big[py:py + ih, px:px + iw, :3] = img; big[py:py + ih, px:px + iw, 3] = 255
        else: big[py:py + ih, px:px + iw] = img
        fx_, fy_ = big.shape[1] / float(iw), big.shape[0] / float(ih)
        for key, f in (("bw", fx_), ("bh", fy_), ("dw", fx_), ("dh", fy_)): p[key] *= f
        return big, (px, py, px + iw, py + ih)
    def _fx_scale(self, c):
        st = self.__dict__.setdefault("_fx_s", {}).get(c["id"]); return st["s"] if st else 1.0
    def _fx_note(self, cid, ms):
        """Adaptive effect resolution: a clip whose effects are slower than the budget gets fewer pixels while playing (down to 1/16),
        and gets them back when they are fast enough. Standing still, everything is drawn in full."""
        d = self.__dict__.setdefault("_fx_s", {}); st = d.get(cid) or {"s": 1.0, "ema": None}
        e = ms if st["ema"] is None else st["ema"] * 0.6 + ms * 0.4; st["ema"] = e; tgt = float(CFG.get("fx_budget_ms", 8.0))
        if e > tgt * 1.3 and st["s"] > 0.25: st["s"] = max(0.25, st["s"] * max(0.5, min(0.9, (tgt / e) ** 0.5))); st["ema"] = None      # pixels ~ s^2: aim at the budget at once
        elif e < tgt * 0.45 and st["s"] < 1.0: st["s"] = min(1.0, st["s"] * 1.2); st["ema"] = None
        d[cid] = st
    def _effects_cached(self, c, img, p, fast, inner=None, bg=None):
        """Effects and masks act on the picture before it is placed. The result is kept for the same clip, effects and time,
        so moving or fading a clip that has effects does not compute the effects again.
        An effect stack that does not depend on time (no keyframes, never reads the clip time) on media that does not change (a still picture,
        text) gives the same picture at every moment, so one result is kept for all of them: a still image with effects is drawn once.
        bg: BGR canvas snapshot for copy_background; when present the cache is bypassed (bg changes every frame)."""
        lt = p["lt"]; k = img.shape[1] / max(1.0, float(p["bw"]))
        if c["kind"] in ("compound",): return self.apply_color(c, img, k=k, lt=lt, fast=fast, bg=bg)
        # Detect whether this clip uses copy_background so we know whether to skip the cache.
        _uses_copy_bg = any(e.get("type") == "copy_background" for e in (c.get("effects") or []) if e.get("on", True))
        if not _uses_copy_bg:
            sig = json.dumps([c.get("effects"), c.get("mask"), c.get("mask_shape"), c.get("mask_feather"), c.get("mask_layers"),
                              (c.get("text"), c.get("font"), c.get("fsize"), c.get("tcolor"), c.get("stroke"), c.get("scolor"), c.get("bold"),
                               c.get("tspace"), c.get("tskew"), c.get("tcurve")) if c["kind"] == "text" else None],
                             sort_keys=True, default=str)
            moving = c["kind"] in ("video", "gif", "bone2d")                       # the media itself changes with time
            static_id = (c["id"], sig); still = self._fx_still.get(static_id, False) and not moving
            key = (c["id"], c.get("path"), round(src_time(c, lt), 4) if moving else None, None if still else round(lt, 4), sig, img.shape, bool(fast), inner)
            with self._fx_lock:
                hit = self._fx_cache.get(key)
                if hit is not None: self._fx_cache.move_to_end(key); _rp.count("fx_cache_hit"); return hit
            t0 = time.perf_counter(); _t = _rp.t0()
            src = self.pool.get(c) if c["kind"] == "video" else None
            if src is not None:          # Video Motion Blur asks for the frames around this one
                ts, step, ds = src_time(c, lt), 1.0 / max(1.0, float(getattr(src, "fps", 0) or 30.0)), min(1.0, img.shape[1] / float(src.w))
                _EFX._NB.fn = lambda off: src.frame(max(0.0, ts + off), ds); _EFX._NB.step = step; _EFX._NB.key = (c.get("path"), round(ts, 4))
            try: out = self.apply_color(c, img, k=k, lt=lt, fast=fast, inner=inner, bg=None)
            finally: _EFX._NB.fn = None
            _rp.end("fx:" + c["kind"], _t); _rp.count("fx_computed")
            if self.live_play and getattr(_TLS, "preview", False): self._fx_note(c["id"], (time.perf_counter() - t0) * 1000.0)
            if out is not None:
                if not moving and not time_used():                      # learned from this run: the picture is the same at every moment
                    if len(self._fx_still) > 512: self._fx_still.clear()
                    self._fx_still[static_id] = True; key = key[:3] + (None,) + key[4:]
                with self._fx_lock:
                    self._fx_cache[key] = out; self._fx_bytes += out.nbytes
                    lim_n, lim_b = (3, 40e6) if self.export_mode else (32, Renderer.FX_BYTES)          # Patch 46: an export never draws the same effect picture twice
                    while (len(self._fx_cache) > lim_n or self._fx_bytes > lim_b) and len(self._fx_cache) > 1:
                        self._fx_bytes -= self._fx_cache.popitem(last=False)[1].nbytes
            return out
        # copy_background: bg changes every frame, skip cache entirely
        t0 = time.perf_counter(); _t = _rp.t0(); out = self.apply_color(c, img, k=k, lt=lt, fast=fast, inner=inner, bg=bg); _rp.end("fx:" + c["kind"], _t); _rp.count("fx_computed")
        if self.live_play and getattr(_TLS, "preview", False): self._fx_note(c["id"], (time.perf_counter() - t0) * 1000.0)
        return out
    @staticmethod
    def _pixel_exact(p, iw, ih, W, H):
        """True when the layer is drawn without turning, flipping or scaling, on a whole-pixel position."""
        if abs(p["rot"]) > 0.01 or p["sx"] <= 0 or p["sy"] <= 0: return False
        kx, ky = p["bw"] * 1.0 * p["sx"] / 100.0, p["bh"] * 1.0 * p["sy"] / 100.0
        tx, ty = p["cx"] - iw / 2.0, p["cy"] - ih / 2.0
        return (abs(p["dw"] - iw) < 1e-3 and abs(p["dh"] - ih) < 1e-3 and abs(tx - round(tx)) < 1e-3 and abs(ty - round(ty)) < 1e-3)
    @staticmethod
    def _matrix(p, q, iw, ih):
        kx, ky = p["bw"] * q * p["sx"] / 100 / iw, p["bh"] * q * p["sy"] / 100 / ih
        th = math.radians(p["rot"]); cs, sn = math.cos(th), math.sin(th)
        a00, a01, a10, a11 = cs * kx, -sn * ky, sn * kx, cs * ky
        return np.array([[a00, a01, p["cx"] - a00 * iw / 2 - a01 * ih / 2], [a10, a11, p["cy"] - a10 * iw / 2 - a11 * ih / 2]], np.float32)

    # ---------------------------------------------------------------- drawing on the CPU
    @staticmethod
    def _blend_roi(roi, bgr, alpha, op, blend):
        if blend == "normal": blend_into(roi, bgr, alpha, op); return
        # All non-normal modes now use the fast uint8/uint16 path in fastcomp.blend_mode
        # (2-3x faster than the old float32 conversion for most modes).
        blend_mode(roi, bgr, alpha, op, blend)
    def _draw_cpu(self, canvas, p, q, fast, precise, bg=None, acc=None):
        img, opaque = self._layer_image(p, q, fast, bg=bg)
        if img is None: return
        H, W = canvas.shape[:2]; c = p["c"]; ih, iw = img.shape[:2]
        if abs(p["rot"]) <= 0.01 and not precise:
            # No rotation: resize only the visible part, once, straight to its final size.
            r = visible_rect(p["cx"], p["cy"], p["dw"], p["dh"], W, H)
            if r is None: return
            x0, y0, x1, y1, u0, v0, u1, v1 = r
            if p["sx"] < 0: u0, u1 = 1 - u1, 1 - u0
            if p["sy"] < 0: v0, v1 = 1 - v1, 1 - v0
            part = resize_part(img, u0, v0, u1, v1, x1 - x0, y1 - y0, fast)
            if p["sx"] < 0 and p["sy"] < 0: part = cv2.flip(part, -1)
            elif p["sx"] < 0: part = cv2.flip(part, 1)
            elif p["sy"] < 0: part = cv2.flip(part, 0)
        elif self._pixel_exact(p, iw, ih, W, H):
            # Patch 36: the picture is placed 1:1 on whole pixels (a full-size video in a project of its size): copying the pixels gives
            # exactly what the exact-placement warp would (weights 1 and 0), without the warp and the two colour conversions.
            tx = int(round(p["cx"] - iw / 2.0)); ty = int(round(p["cy"] - ih / 2.0))
            x0, y0, x1, y1 = max(0, tx), max(0, ty), min(W, tx + iw), min(H, ty + ih)
            if x1 <= x0 or y1 <= y0: return
            part = img[y0 - ty:y1 - ty, x0 - tx:x1 - tx]
        else:
            M = to_cv_matrix(self._matrix(p, q, iw, ih))
            corn = M @ np.array([[0, iw, iw, 0], [0, 0, ih, ih], [1, 1, 1, 1]], np.float32)
            x0, x1 = max(0, int(math.floor(corn[0].min()))), min(W, int(math.ceil(corn[0].max())))
            y0, y1 = max(0, int(math.floor(corn[1].min()))), min(H, int(math.ceil(corn[1].max())))
            if x1 <= x0 or y1 <= y0: return
            M[0, 2] -= x0; M[1, 2] -= y0
            src = img if img.shape[2] == 4 else cv2.cvtColor(img, cv2.COLOR_BGR2BGRA)
            part = cv2.warpAffine(src, M, (x1 - x0, y1 - y0), flags=cv2.INTER_NEAREST if fast else cv2.INTER_LINEAR,
                                  borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0))
        alpha = None
        if part.shape[2] == 4:
            a = cv2.extractChannel(part, 3)
            if cv2.countNonZero(cv2.compare(a, 255, cv2.CMP_LT)): alpha = a
            part = cv2.cvtColor(part, cv2.COLOR_BGRA2BGR)
        self._blend_roi(canvas[y0:y1, x0:x1], part, alpha, p["op"], c.get("blend", "normal"))
        if acc is not None: _acc_alpha(acc[y0:y1, x0:x1], alpha, p["op"])        # Patch 53: the alpha of the picture is added up next to it

    # ---------------------------------------------------------------- one frame
    def render(self, proj, t, q, fast=False):
        depth = getattr(_TLS, "depth", 0); _TLS.depth = depth + 1; _pf = _rp.frame_begin() if depth == 0 else 0.0
        _ds = _DS.frame_begin() if depth == 0 else 0.0
        try: return self._render(proj, t, q, fast, depth)
        finally: _TLS.depth = depth; _rp.frame_end(_pf); _DS.frame_end(_ds)
    def _render(self, proj, t, q, fast, depth):
        W, H = max(2, int(round(proj.w * q))), max(2, int(round(proj.h * q)))
        if depth == 0: _DS.set_frame_size(W, H)
        bg = QColor(proj.bg); bgr = (bg.blue(), bg.green(), bg.red())
        _t = _rp.t0(); plans = self._plans(proj, t, q, W, H); _rp.end("plan", _t); _rp.count("plans", len(plans))
        E = None
        if depth == 0 and plans and any(p.get("fx") for p in plans): return self._render_fx(proj, plans, q, fast, W, H, bgr)
        if depth == 0 and plans:                                  # Patch 46: the whole frame on the GPU (preview and export threads), Bone2D as GPU meshes
            try: E = _meshgl.engine()
            except Exception: E = None
        if E is not None:
            if all(p["c"].get("blend", "normal") in _meshgl.BLEND_IDS and not any(e.get("type") == "copy_background" and e.get("on", True) for e in (p["c"].get("effects") or [])) for p in plans):
                try:
                    layers = self._gpu_layers(plans, q, fast, E)
                    out = self._timed_gpu(E.composite, layers, W, H, bgr)
                    _mc37_composite_path("meshgl", "mesh GPU renderer active (Patch 46)")
                    return out
                except Exception as ex:
                    try: from .. import errors as _errors; _errors.report("gpu.composite", ex)
                    except Exception: pass
                    _meshgl.fail("drawing failed: %s" % (ex,)); _mc37_composite_path("cpu", "mesh GPU renderer failed; fallback")
            else:
                _mc37_composite_path("cpu", "blend mode unsupported by the GPU renderer")
        gpu = GPU if (depth == 0 and getattr(_TLS, "preview", False) and plans and E is None) else None
        if gpu is not None and all(p["c"].get("blend", "normal") == "normal" and not any(e.get("type") == "copy_background" and e.get("on", True) for e in (p["c"].get("effects") or [])) for p in plans):
            try:
                if gpu.usable():
                    layers = []
                    for p in plans:
                        try:
                            _t = _rp.t0(); img, _ = self._layer_image(p, q, fast, gpu=True); _rp.end("layer:" + p["c"]["kind"], _t)
                            if img is not None: layers.append((img, self._matrix(p, q, img.shape[1], img.shape[0]), p["op"]))
                        except Exception as ex: print("composite error:", ex)
                    _t = _rp.t0(); out = self._timed_gpu(gpu.draw, layers, W, H, bgr); _rp.end("qt_gpu:draw", _t)
                    _mc37_composite_path("gpu", "OpenGL+GLSL compositing active (Patch 33)")
                    return out
                _mc37_composite_path("cpu", gpu.status or "GPU unavailable")
            except Exception as ex:
                gpu.fail("drawing failed: %s" % (ex,))        # the CPU draws this frame and every later one
                _mc37_composite_path("cpu", "GPU draw failed; CPU fallback")
        elif gpu is not None:
            _mc37_composite_path("cpu", "blend mode unsupported by GPU compositor")
        canvas = np.empty((H, W, 3), np.uint8); canvas[:] = bgr
        precise = q >= 0.999 and not fast                      # export and full-quality stills: exact (sub-pixel) placement
        for p in plans:
            try:
                # Snapshot the canvas *before* drawing this layer so copy_background
                # can read the composited pixels of all layers beneath it.
                _needs_bg = any(e.get("type") == "copy_background" for e in (p["c"].get("effects") or []) if e.get("on", True))
                bg_snap = canvas.copy() if _needs_bg else None
                _t = _rp.t0(); self._draw_cpu(canvas, p, q, fast, precise, bg=bg_snap); _rp.end("cpu_draw:" + p["c"]["kind"], _t)
            except Exception as ex: print("composite error:", ex)
        return canvas
    @staticmethod
    def _timed_gpu(fn, *a):
        _g = _DS.gpu_begin()
        try: return fn(*a)
        finally: _DS.gpu_end(_g)
    def _gpu_fx_ok(self, c, spill_ok=False):
        """Cheap test before anything is made: may the effect stack of this clip run as GPU nodes at all?"""
        return bool(_GFX is not None and (c.get("effects") or clip_has_mask(c)) and (spill_ok or not clip_spills(c)) and not os.environ.get("MINICUT_NO_GPU_FX") and _GFX.active())
    def _gpu_fx_items(self, c, lt, base_np, spill_ok=False):
        """The (type, parameters) list of the clip's enabled effects when ALL of them can run as GPU nodes, else None. Decided before any picture is made.
        base_np: the picture (numpy) the effects will work on, or None for a picture that lives on the GPU (a rig, a compound): such a picture is never
        opaque, so the answer is asked of the builders (blurs and glows have see-through versions since render core step 3b)."""
        if not self._gpu_fx_ok(c, spill_ok): return None
        items = []; area_seen = False
        for e in c.get("effects") or []:
            if not e.get("on", True): continue
            t = e.get("type"); spec = _EFX.FX.get(t)
            if spec is None: continue
            if not _GFX.supported(t) or t == "copy_background": return None
            if spec.get("area"):
                if area_seen: return None
                area_seen = True
            try: items.append((t, _EFX._effect_params(e, spec, lt)))
            except Exception: return None
        if not items and not clip_has_mask(c): return None            # [] with a mask: only the mask runs as a node
        if items and base_np is None:
            pl = _GFX.build_chain_shape(64, 64, 4, False, items, _EFX._Ctx(1.0, lt, False))
            if pl is None or pl.n < len(items): return None
        return items
    def _gpu_fx_job(self, c, p, base, fast, E, items=None):
        """An EffectJob when EVERY enabled effect of the clip has an OpenGL version (and none needs the CPU: spill / copy_background);
        the effects then run on the layer's own GPU texture, in the frame's engine, with no upload and no read-back.
        Otherwise None: the CPU does the whole stack as before. base: the picture (numpy), a MeshJob or a CompoundJob."""
        isnp = isinstance(base, np.ndarray); lt = p["lt"]
        _prep_t0 = time.perf_counter()
        if items is None: items = self._gpu_fx_items(c, lt, base if isnp else None)
        if items is None: return None
        if isnp: h, w = base.shape[:2]; ch = base.shape[2]; opaque = ch == 3 or _GFX._alpha_opaque(base)
        else: w, h = base.W, base.H; ch = 4; opaque = False
        if max(w, h) > E.max_tex: return None
        planes = {}
        for e in c.get("effects") or []:
            if not e.get("on", True): continue
            spec = _EFX.FX.get(e.get("type"))
            if spec and spec.get("area"):
                m = _EFX._area_mask({}, e.get("p") or {}, w, h)
                planes["am"] = np.ascontiguousarray((m * 255.0 + 0.5).astype(np.uint8).reshape(h, w, 1)) if m is not None else np.full((1, 1, 1), 255, np.uint8)
                break
        groups = []
        if items:
            src = self.pool.get(c) if c.get("kind") == "video" else None
            _set_nb = src is not None and any(t == "video_motion_blur" for t, _ in items)
            if _set_nb:
                ts = src_time(c, lt); step = 1.0 / max(1.0, float(getattr(src, "fps", 0) or 30.0))
                ds_nb = min(1.0, 320.0 / max(1.0, float(max(getattr(src, "w", w), getattr(src, "h", h)))))
                _EFX._NB.fn = lambda off: src.frame(max(0.0, ts + off), ds_nb); _EFX._NB.step = step; _EFX._NB.key = (c.get("path"), round(ts, 4))
            try:
                ctx = _EFX._Ctx(max(1e-3, float(w) / max(1.0, float(p["bw"]))), lt, fast); ctx.inner = p.get("_inner")
                plan = _GFX.build_chain_shape(w, h, ch, opaque, items, ctx, extra=planes or None)
            finally:
                if _set_nb: _EFX._NB.fn = None
            if plan is None or plan.n < len(items): return None
            if plan.extra: planes.update(plan.extra)
            groups = list(plan.groups)
        if clip_has_mask(c):                                        # the mask (made by the same function as for the CPU, cached) is a texture; its pass comes after the effects
            mp = self._gpu_mask_plane(c, w, h)
            if mp is not None:
                from . import glfx_lib as _GL
                groups.append([_GFX.Pass(_GL._MASKPASS, {}, {"u_in": "in", "u_mask": _GL.MASK_NAME}, "main")]); planes[_GL.MASK_NAME] = mp; _rp.count("mask_gpu")
        if not groups: return None
        _rp.count("effect_gpu")
        _fx_list = []
        for _e in (c.get("effects") or ()):
            if _e.get("on", True):
                _DS.note(_e, "GPU")
                if _e.get("type") in _EFX.FX: _fx_list.append(_e)
        _prep_ms = (time.perf_counter() - _prep_t0) * 1000.0
        return _meshgl.EffectJob(base, groups, w, h, cache=bool(isnp and c.get("kind") == "image"), planes=planes, fx_meta={"fx": _fx_list, "prep_ms": _prep_ms})       # a still image: its texture is kept, only the passes run each frame
    def _gpu_mask_plane(self, c, w, h):
        """The combined mask of the clip as an (h, w, 1) uint8 array; the same array object every time while the mask and the size stay the same."""
        cache = getattr(self, "_mask_gpu", None)
        if cache is None: cache = self._mask_gpu = OrderedDict()
        key = (json.dumps(layer_list(c), sort_keys=True, default=str), w, h); m = cache.get(key)
        if m is None:
            m2 = self._mask_cache.get(key)
            if m2 is None:
                m2 = combined_mask(c, w, h)
                if m2 is None: return None
                self._mask_cache[key] = m2
            m = cache[key] = np.ascontiguousarray(m2.reshape(h, w, 1))
            while len(cache) > 48: cache.popitem(last=False)
        return m
    def _gpu_layers(self, plans, q, fast, E):
        """The layer list the GPU engine draws, for the frame and for the inside of a compound (render core, step 2): one builder for both.
        Each entry is (picture | MeshJob | CompoundJob, placement matrix, opacity, cache flag)."""
        layers = []
        for p in plans:
            try:
                _t = _rp.t0(); img, _ = self._layer_image(p, q, fast, gpu=True, mesh=E); _rp.end("layer:" + p["c"]["kind"], _t)
                if img is not None: layers.append((img, self._matrix(p, q, img.shape[1], img.shape[0]), p["op"], p["c"]["kind"] in ("image", "text", "gif") and not p["c"].get("effects"), p["c"].get("blend", "normal")))
            except Exception as ex: print("composite error:", ex)
        return layers
    def _compound_job(self, src, ts, ds, E):
        """A compound clip (own opacity / move / scale / turn, no effect or mask) as a sub-frame for the GPU engine: the clips inside are planned like the
        clips of a frame and drawn into a texture on the GPU (nested compounds the same way), instead of one CPU pass and an upload. None when something
        inside needs the CPU (a blend mode, copy_background): the caller then uses the CPU picture of the compound as before."""
        if os.environ.get("MINICUT_NO_GPU_COMPOUND"): return None
        d = getattr(_TLS, "cdepth", 0)
        if d >= 8: return None
        W = max(2, int(round(src.proj.w * ds))); H = max(2, int(round(src.proj.h * ds))); _TLS.cdepth = d + 1
        try:
            plans = self._plans(src.proj, float(ts), ds, W, H)
            for p in plans:
                c = p["c"]
                if p.get("fx"): _rp.count("compound_cpu_fallback"); return None
                if c.get("blend", "normal") != "normal" or any(e.get("type") == "copy_background" and e.get("on", True) for e in (c.get("effects") or ())):
                    _rp.count("compound_cpu_fallback"); return None
            layers = self._gpu_layers(plans, ds, False, E); _rp.count("compound_gpu")
            return _meshgl.CompoundJob(W, H, layers)
        finally: _TLS.cdepth = d
    # ---------------------------------------------------------------- effect box (a clip whose effects act on every layer below it)
    def _fx_identity(self, W, H, q):
        return self._matrix({"bw": W / q, "bh": H / q, "sx": 100.0, "sy": 100.0, "rot": 0.0, "cx": W / 2.0, "cy": H / 2.0}, q, W, H)
    def _fx_gpu_layers(self, plans, q, fast, E, W, H, bgr):
        """Layer list for the GPU: at each effect box everything drawn so far (over the project colour) becomes ONE sub-frame on the GPU,
        the box's effects run on its texture, and the result is the only layer below the next ones. No read-back. None: a box needs the CPU."""
        layers = []
        for p in plans:
            if p.get("fx"):
                c = p["c"]; items = self._gpu_fx_items(c, p["lt"], None)
                if not items: return None
                solid = np.empty((2, 2, 3), np.uint8); solid[:] = bgr
                bgl = (solid, self._matrix({"bw": W / q, "bh": H / q, "sx": 100.0, "sy": 100.0, "rot": 0.0, "cx": W / 2.0, "cy": H / 2.0}, q, 2, 2), 1.0, True, "normal")
                job = _meshgl.CompoundJob(W, H, [bgl] + layers)
                fj = self._gpu_fx_job(c, {"lt": p["lt"], "bw": W / q}, job, fast, E, items)
                if fj is None: return None
                layers = [(fj, self._fx_identity(W, H, q), 1.0, False, "normal")]; _rp.count("fxbox_gpu")
            else:
                got = self._gpu_layers([p], q, fast, E)
                layers += got
        return layers
    def _fx_on_canvas(self, c, canvas, lt, q, proj, fast, bgr):
        """The effects of the box on a finished frame (BGR) on the CPU / GL chooser path; see-through results show the project colour."""
        out = apply_effects(c, canvas, max(1e-3, q), lt, fast)
        if out is None: return canvas
        if out.ndim == 3 and out.shape[2] == 4:
            a = out[..., 3:4].astype(np.float32) * (1 / 255.0)
            if float(a.min()) >= 0.999: return np.ascontiguousarray(out[..., :3])
            bgc = np.array(bgr, np.float32).reshape(1, 1, 3)
            return np.clip(out[..., :3].astype(np.float32) * a + bgc * (1 - a) + .5, 0, 255).astype(np.uint8)
        return out
    def _fx_alpha(self, canvas, acc, p, q, proj):
        """An effect box inside a compound clip (picture over black + alpha plane): effects run on the straight-alpha picture."""
        pic = _unmatte(canvas, acc); pic = apply_effects(p["c"], pic, max(1e-3, q), p["lt"], False)
        if pic is None or pic.ndim != 3: return
        if pic.shape[2] == 3: pic = cv2.cvtColor(pic, cv2.COLOR_BGR2BGRA); pic[..., 3] = acc
        a = pic[..., 3]; canvas[...] = cv2.multiply(pic[..., :3], cv2.merge((a, a, a)), scale=1 / 255.0); acc[...] = a
    def _render_fx(self, proj, plans, q, fast, W, H, bgr):
        E = None
        try: E = _meshgl.engine()
        except Exception: E = None
        if E is not None and all(p.get("fx") or (p["c"].get("blend", "normal") in _meshgl.BLEND_IDS and not any(e.get("type") == "copy_background" and e.get("on", True) for e in (p["c"].get("effects") or ()))) for p in plans):
            try:
                layers = self._fx_gpu_layers(plans, q, fast, E, W, H, bgr)
                if layers is not None:
                    out = self._timed_gpu(E.composite, layers, W, H, bgr); _mc37_composite_path("meshgl", "effect box on the GPU"); return out
            except Exception as ex:
                try: from .. import errors as _errors; _errors.report("gpu.composite", ex)
                except Exception: pass
                _meshgl.fail("drawing failed: %s" % (ex,))
        _mc37_composite_path("cpu", "effect box on the CPU")
        canvas = np.empty((H, W, 3), np.uint8); canvas[:] = bgr; precise = q >= 0.999 and not fast
        for p in plans:
            try:
                if p.get("fx"): canvas = self._fx_on_canvas(p["c"], canvas, p["lt"], q, proj, fast, bgr); continue
                need_bg = any(e.get("type") == "copy_background" and e.get("on", True) for e in (p["c"].get("effects") or ()))
                self._draw_cpu(canvas, p, q, fast, precise, bg=canvas.copy() if need_bg else None)
            except Exception as ex: print("composite error:", ex)
        return canvas
    def render_alpha(self, proj, t, q):
        """One frame drawn over a transparent canvas, in ONE pass: (picture over black, alpha), both uint8. The alpha is added up while the
        layers are drawn. A blend mode inside is drawn with its blend mode and counts as normal for the alpha."""
        depth = getattr(_TLS, "depth", 0); _TLS.depth = depth + 1
        try:
            W, H = max(2, int(round(proj.w * q))), max(2, int(round(proj.h * q)))
            plans = self._plans(proj, t, q, W, H)
            canvas = np.zeros((H, W, 3), np.uint8); acc = np.zeros((H, W), np.uint8); precise = q >= 0.999; _rp.count("compound_cpu_frames")
            for p in plans:
                if p.get("fx"):
                    try: self._fx_alpha(canvas, acc, p, q, proj)
                    except Exception as ex: print("effect box error:", ex)
                    continue
                try:
                    need_bg = any(e.get("type") == "copy_background" and e.get("on", True) for e in (p["c"].get("effects") or ()))
                    _t = _rp.t0(); self._draw_cpu(canvas, p, q, False, precise, bg=canvas.copy() if need_bg else None, acc=acc); _rp.end("compound_cpu:" + p["c"]["kind"], _t)
                except Exception as ex: print("composite error:", ex)
            return canvas, acc
        finally: _TLS.depth = depth
    def apply_color(self, c, img, k=1.0, lt=0.0, fast=False, inner=None, bg=None):
        img = apply_effects(c, img, k, lt, fast, inner, bg=bg)
        if img is None or img.ndim != 3 or img.shape[2] != 4 or not clip_has_mask(c): return img
        ih, iw = img.shape[:2]; cache = self._mask_cache
        if inner is not None: x0, y0, x1, y1 = inner; iw, ih = x1 - x0, y1 - y0       # the mask belongs to the media, not to the empty border
        key = (json.dumps(layer_list(c), sort_keys=True, default=str), iw, ih); m = cache.get(key)
        if m is None:
            m = combined_mask(c, iw, ih)
            if m is None: return img
            cache[key] = m
            while len(cache) > 48: cache.popitem(last=False)
        img = img.copy()
        if inner is not None: a = img[y0:y1, x0:x1, 3]; a[...] = (a.astype(np.uint16) * m // 255).astype(np.uint8); return img
        if img.dtype == np.uint8: img[..., 3] = (img[..., 3].astype(np.uint16) * m // 255).astype(np.uint8)
        else: img[..., 3] *= (m.astype(img.dtype) / 255)
        return img


def _unmatte(over_black, alpha):
    """Straight-alpha BGRA from a picture over black (= colour * alpha) and its alpha."""
    al = np.maximum(alpha, 1)
    col = cv2.divide(over_black, cv2.merge([al, al, al]), scale=255.0)
    return cv2.merge([col[..., 0], col[..., 1], col[..., 2], alpha])


def _acc_alpha(roi, alpha, op):
    """Patch 53: alpha plane of a transparent canvas after one more layer: roi = a + roi * (1 - a), with a = layer alpha * opacity."""
    if alpha is None:
        if op >= 0.999: roi[...] = 255
        else: roi[...] = cv2.convertScaleAbs(roi, alpha=1.0 - op, beta=op * 255.0)
        return
    a = cv2.convertScaleAbs(alpha, alpha=op) if op < 0.999 else alpha
    roi[...] = cv2.add(a, cv2.multiply(roi, cv2.bitwise_not(a), scale=1.0 / 255))


class CompoundSource:
    """A compound clip drawn as ONE picture (only when it has its own opacity / move / scale / effect / mask / blend / speed; otherwise its
    clips are drawn straight into the parent, see Renderer._expand). One pass over a transparent canvas gives the picture and its alpha."""
    def __init__(self, c, renderer):
        self.c = c; self.r = renderer
        self.w = int(c.get("cw", 1920)); self.h = int(c.get("chh", 1080)); self.fps = c.get("cfps", 30); self.n = 10 ** 9
        self.proj = Project("compound", self.w, self.h, self.fps)
        self.proj.clips = c.get("children", []); self.proj.tracks = c.get("subtracks", [])
        self._ac = OrderedDict()
    def frame_auto(self, t, ds=1.0):
        """(picture, opaque): BGR + True when nothing inside is transparent, else straight-alpha BGRA + False."""
        key = (round(float(t), 4), ds); hit = self._ac.get(key)
        if hit is not None: self._ac.move_to_end(key); return hit
        pic, alpha = self.r.render_alpha(self.proj, float(t), ds)
        res = (pic, True) if cv2.minMaxLoc(alpha)[0] >= 250 else (_unmatte(pic, alpha), False)
        self._ac[key] = res
        while len(self._ac) > 8: self._ac.popitem(last=False)
        return res
    def frame_bgr(self, t, ds=1.0):
        img, opaque = self.frame_auto(t, ds); return img if opaque else np.ascontiguousarray(img[..., :3])
    def frame(self, t, ds=1.0):
        img, opaque = self.frame_auto(t, ds); return cv2.cvtColor(img, cv2.COLOR_BGR2BGRA) if opaque else img


def _snapshot(proj):
    p = copy.copy(proj); p.clips = copy.deepcopy(proj.clips); p.tracks = copy.deepcopy(proj.tracks); return p


def frame_to_qimage(fr):
    """The frame as a QImage without copying it (the array is kept alive by the image)."""
    try:
        h, w = fr.shape[:2]
        img = QImage(fr.data, w, h, fr.strides[0], QImage.Format_BGR888)
        img._keep = fr
        return img
    except Exception:
        return np_to_qimage(fr)


_ZOMBIES = []              # render workers that were asked to stop but are still finishing a frame (kept referenced, see RenderWorker.stop)


class RenderWorker(QThread):
    ready = Signal(object)
    def __init__(self, renderer):
        super().__init__(); self.r = renderer; self.cv = threading.Condition(); self.job = None; self.alive = True; self.last_ms = 0.0; self.done_t = None
    def submit(self, proj, t, q, fast):
        # Only hands the request over. The copy of the project is made by the render thread, never by the GUI thread.
        ver = self.r.version
        with self.cv: self.job = (proj, t, q, fast, ver); self.cv.notify()
    def _snapshot_for(self, live):
        """Reuse the render snapshot while the project's edit-version is unchanged.

        Previously every preview request JSON-serialized the entire project (often twice) just to
        discover that nothing changed. Timeline scrubbing can submit many requests per second, so
        this work caused avoidable CPU spikes. Project edits call clear_preview_cache(), which
        increments Renderer.version; use that existing dirty signal as the fast path. When the
        version changes, retain the content fingerprint check as a safety net and copy only if needed.
        """
        version = self.r.version
        if getattr(self, "_snap_version", None) == version and hasattr(self, "_snap"):
            return self._snap, self._fp
        for _ in range(4):
            try:
                version = self.r.version
                # One JSON round-trip to fingerprint the live project.  Only when
                # the version changed (an edit happened) do we need this check at all;
                # the fast path above already returned when version was unchanged.
                fp = hash(json.dumps([live.clips, live.tracks, live.bg, live.w, live.h, getattr(live, "graph", None)], sort_keys=True, default=str))
                if fp == getattr(self, "_fp", None) and hasattr(self, "_snap"):
                    self._snap_version = version
                    return self._snap, self._fp
                # Content changed: take a deep-copy snapshot.  Reuse the fingerprint
                # we already computed — a second json.dumps of snap would give the same
                # result (snap is a copy of live made right now) and costs extra time.
                snap = _snapshot(live)
                if self.r.version != version:
                    continue    # an edit landed while copying; the snapshot may be mixed
                self._snap, self._fp, self._snap_version = snap, fp, version
                return snap, fp
            except RuntimeError:
                continue                      # the GUI changed the project while it was read: read it again
        return getattr(self, "_snap", live), getattr(self, "_fp", None)
    def stop(self, timeout=2000):
        """Patch 36: a render that is still busy after the wait used to be dropped while its thread ran, and Qt ends the whole program
        with 'QThread: Destroyed while thread is still running' (a rare crash with no visible cause). The worker is now kept alive in
        _ZOMBIES until its thread has really finished."""
        with self.cv: self.alive = False; self.cv.notify()
        if not self.wait(timeout) and self.isRunning():
            _ZOMBIES.append(self)
            try: self.finished.connect(lambda w=self: _ZOMBIES.remove(w) if w in _ZOMBIES else None)
            except Exception: pass
    def run(self):
        _TLS.preview = True
        from . import prewarm as _prewarm
        try:                                  # Patch 35: this is the only thread that may run OpenGL effect chains
            from . import glfx; glfx.enable_current_thread()
        except Exception: pass
        try: _meshgl.enable_current_thread()                    # Patch 46
        except Exception: pass
        if CFG.get("low_priority", True): lower_thread_priority()
        while True:
            with self.cv:
                while self.job is None and self.alive and not _prewarm.pending(): self.cv.wait()
                if not self.alive: return
                job, self.job = self.job, None
            if job is None:                       # idle: prepare one shader / text atlas, then look for a frame again
                _prewarm.step(); continue
            live, t, q, fast, ver = job
            snap, fpv = self._snapshot_for(live)
            if (fpv, q) != getattr(self, "_warm_key", None) and not fast:
                self._warm_key = (fpv, q); _prewarm.scan(snap, q)
            # Skip rendering when the last emitted frame is already current:
            # same content version, same time and quality.  This avoids a
            # redundant composite when the GUI re-requests the same frame
            # (e.g. after a UI repaint with no timeline change).
            last_key = getattr(self, "_last_key", None)
            cur_key = (ver, fpv, round(t, 4), round(q, 3), bool(fast))
            if cur_key == last_key:
                continue
            try:
                t0 = time.perf_counter()
                with self.r._src_lock: fr = self.r.render_cached(snap, t, q, fast, ver, fpv)
                self.last_ms = (time.perf_counter() - t0) * 1000.0; self.done_t = t
                self._last_key = cur_key
                self.ready.emit(frame_to_qimage(fr))
            except Exception as ex: print("preview render error:", ex)


# MINI CUT PATCH 36 RENDER DIAGNOSTICS
try:
    from .debug_trace import trace_event, trace_timing
    _mc36_orig_render_cached = Renderer.render_cached
    def _mc36_render_cached(self, proj, t, q, fast=False, ver=None, fp=None):
        _mc36_t0 = time.perf_counter()
        _mc36_frame = int(round(max(0.0, float(t)) * max(1, proj.fps)))
        _mc36_key = None
        try:
            _mc36_fp = fp
            if _mc36_fp is None:
                _mc36_fp = hash(json.dumps([proj.clips, proj.tracks, proj.bg, proj.w, proj.h, getattr(proj, "graph", None)], sort_keys=True, default=str))
            _mc36_key = ((_mc36_fp, self.version if ver is None else ver), _mc36_frame, round(float(q), 3), bool(fast))
            with self._cache_lock:
                _mc36_hit = _mc36_key in self.preview_cache
        except Exception:
            _mc36_hit = None
        try:
            return _mc36_orig_render_cached(self, proj, t, q, fast, ver, fp)
        finally:
            trace_timing("preview_frame", (time.perf_counter() - _mc36_t0) * 1000.0,
                         cache_hit=_mc36_hit, t=round(float(t), 4), frame=_mc36_frame,
                         q=round(float(q), 3), fast=bool(fast), clips=len(getattr(proj, "clips", [])))
    Renderer.render_cached = _mc36_render_cached

    _mc36_orig_render = Renderer.render
    def _mc36_render(self, proj, t, q, fast=False):
        _mc36_t0 = time.perf_counter()
        try:
            return _mc36_orig_render(self, proj, t, q, fast)
        finally:
            trace_timing("composite_render", (time.perf_counter() - _mc36_t0) * 1000.0,
                         t=round(float(t), 4), q=round(float(q), 3), fast=bool(fast))
    Renderer.render = _mc36_render

    _mc36_orig_submit = RenderWorker.submit
    def _mc36_submit(self, proj, t, q, fast):
        try:
            with self.cv:
                _mc36_replaced = self.job is not None
            if _mc36_replaced:
                trace_event("preview_request_replaced", t=round(float(t), 4), q=round(float(q), 3))
        except Exception: pass
        return _mc36_orig_submit(self, proj, t, q, fast)
    RenderWorker.submit = _mc36_submit

    _mc36_orig_snapshot = RenderWorker._snapshot_for
    def _mc36_snapshot(self, live):
        _mc36_t0 = time.perf_counter()
        try:
            return _mc36_orig_snapshot(self, live)
        finally:
            trace_timing("project_snapshot", (time.perf_counter() - _mc36_t0) * 1000.0,
                         version=getattr(self.r, "version", None), clips=len(getattr(live, "clips", [])))
    RenderWorker._snapshot_for = _mc36_snapshot
except Exception as _mc36_hook_error:
    try: trace_event("instrumentation_error", error=repr(_mc36_hook_error))
    except Exception: pass
# END MINI CUT PATCH 36 RENDER DIAGNOSTICS


# MINI CUT PATCH 39 ADAPTIVE PROXY (baked preview segments). Off by default (Settings); any failure means normal live rendering.
try:
    from . import bake as _mc39_bake
    _mc39_bake.install(Renderer, RenderWorker, _snapshot, _TLS, lower_thread_priority)
except Exception as _mc39_ex:
    print("[bake] not installed:", _mc39_ex)
