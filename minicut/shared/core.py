"""Core data and helpers: constants, keyframes / properties, Settings, Project model, clip factory."""
from .deps import *
from .theme import *


FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()


NOWIN = 0x08000000 if os.name == "nt" else 0


APP_DIR = os.path.join(os.path.expanduser("~"), ".minicut")


SR = 44100


CFG = {"frame_cache": 48}


VIDEO_EXT = {".mp4", ".mov", ".mkv", ".avi", ".webm", ".m4v", ".wmv", ".flv", ".mpg", ".mpeg"}


IMAGE_EXT = {".png", ".jpg", ".jpeg", ".bmp", ".webp", ".tif", ".tiff"}


GIF_EXT = {".gif"}


BONE_EXT = {".bone2d"}


AUDIO_EXT = {".mp3", ".wav", ".aac", ".m4a", ".ogg", ".flac", ".wma", ".opus"}


BLENDS = ["normal", "add", "multiply", "screen", "overlay", "soft light", "darken", "lighten", "difference", "subtract"]


CLIP_COLORS = {"video": "#1f4fbf", "image": "#1d6fa5", "gif": "#3b4fc4", "text": "#6b3fd1", "audio": "#0f7c8c", "bone2d": "#b4473f", "fxbox": "#a8326b"}


DEFAULT_PROPS = {"x": 0.0, "y": 0.0, "sx": 100.0, "sy": 100.0, "rot": 0.0, "opacity": 100.0, "volume": 100.0, "speed": 100.0}


KEY_PROPS = [("x", "Position X"), ("y", "Position Y"), ("sx", "Scale X"), ("sy", "Scale Y"),
             ("rot", "Rotation"), ("opacity", "Opacity"), ("volume", "Volume"), ("speed", "Speed")]


EASE_PRESETS = OrderedDict([
    ("Linear", [0, 0, 1, 1]),
    ("Ease In", [.42, 0, 1, 1]),
    ("Ease Out", [0, 0, .58, 1]),
    ("Ease In-Out", [.42, 0, .58, 1]),
    ("Fast In-Out", [.85, 0, .15, 1]),
    ("Smooth", [.25, .1, .25, 1]),
    ("Snap", [.9, 0, .1, 1]),
    ("Back Out", [.34, 1.56, .64, 1]),
    ("Back In", [.36, 0, .66, -0.56]),
    ("Anticipate", [.68, -0.55, .265, 1.55]),
    ("Bounce Out", {"mode": "bounce", "bounces": 4, "decay": 0.52, "dir": "out", "power": 1.0}),
    ("Bounce Soft", {"mode": "bounce", "bounces": 3, "decay": 0.65, "dir": "out", "power": 0.85}),
    ("Bounce Hard", {"mode": "bounce", "bounces": 6, "decay": 0.45, "dir": "out", "power": 1.15}),
    ("Bounce In-Out", {"mode": "bounce", "bounces": 4, "decay": 0.55, "dir": "inout", "power": 1.0}),
    ("Elastic Out", {"mode": "elastic", "amp": 1.0, "freq": 3.0, "decay": 5.0, "dir": "out"}),
    ("Elastic Soft", {"mode": "elastic", "amp": 0.8, "freq": 2.0, "decay": 4.0, "dir": "out"}),
    ("Cycle Ping-Pong 2x", {"mode": "cycle", "cycles": 2.0, "wave": "pingpong", "amp": 1.0, "decay": 0.0, "bias": 0.0, "e": [.42, 0, .58, 1]}),
    ("Cycle Ping-Pong 4x", {"mode": "cycle", "cycles": 4.0, "wave": "pingpong", "amp": 1.0, "decay": 0.0, "bias": 0.0, "e": [.42, 0, .58, 1]}),
    ("Cycle Sine 3x", {"mode": "cycle", "cycles": 3.0, "wave": "sine", "amp": 1.0, "decay": 0.0, "bias": 0.0, "e": [.42, 0, .58, 1]}),
    ("Cycle Saw 3x", {"mode": "cycle", "cycles": 3.0, "wave": "saw", "amp": 1.0, "decay": 0.0, "bias": 0.0, "e": [0, 0, 1, 1]}),
    ("Cycle Decay", {"mode": "cycle", "cycles": 4.0, "wave": "pingpong", "amp": 1.0, "decay": 0.65, "bias": 0.0, "e": [.42, 0, .58, 1]}),
    ("Step 4", {"mode": "step", "steps": 4}),
    ("Step 8", {"mode": "step", "steps": 8}),
    ("Hold", {"mode": "step", "steps": 1}),
])


IDENT = [[0, 0], [1, 1]]


DEFAULT_CURVE = {"m": [[0, 0], [1, 1]], "r": [[0, 0], [1, 1]], "g": [[0, 0], [1, 1]], "b": [[0, 0], [1, 1]]}


QUALITIES = [("Performance · 25%", 0.25), ("Balanced · 50%", 0.5), ("Quality · 75%", 0.75), ("Full · 100%", 1.0)]


def new_id(): return uuid.uuid4().hex[:10]


def kind_of(p):
    e = os.path.splitext(p)[1].lower()
    if e in VIDEO_EXT: return "video"
    if e in GIF_EXT: return "gif"
    if e in IMAGE_EXT: return "image"
    if e in AUDIO_EXT: return "audio"
    if e in BONE_EXT: return "bone2d"
    return None


def is_visual(k): return k in ("video", "image", "gif", "text", "compound", "bone2d")


def safe_path(p):
    if os.name == "nt":
        try:
            p.encode("ascii"); return p
        except UnicodeEncodeError:
            try:
                import ctypes
                buf = ctypes.create_unicode_buffer(1024)
                if ctypes.windll.kernel32.GetShortPathNameW(p, buf, 1024): return buf.value
            except Exception: pass
    return p


def safe_name(n): return re.sub(r'[\\/:*?"<>|]+', "_", n).strip() or "Untitled"


def fmt_time(t, fps=30):
    t = max(0.0, t); s = int(t); f = int(round((t - s) * fps))
    if f >= fps: f = 0; s += 1
    return f"{s // 3600:02d}:{s // 60 % 60:02d}:{s % 60:02d}:{f:02d}"


def imread_any(p):
    try:
        img = cv2.imdecode(np.fromfile(p, np.uint8), cv2.IMREAD_UNCHANGED)
    except Exception:
        return None
    if img is not None and img.dtype != np.uint8: img = (img / 256).astype(np.uint8)
    return img


def to_bgra(img):
    if img is None: return None
    if img.ndim == 2: return cv2.cvtColor(img, cv2.COLOR_GRAY2BGRA)
    if img.shape[2] == 3: return cv2.cvtColor(img, cv2.COLOR_BGR2BGRA)
    return img


def np_to_qimage(img):
    h, w = img.shape[:2]
    if img.ndim == 3 and img.shape[2] == 4:
        rgb = np.ascontiguousarray(cv2.cvtColor(img, cv2.COLOR_BGRA2RGBA)); fmt = QImage.Format_RGBA8888
    else:
        rgb = np.ascontiguousarray(cv2.cvtColor(img, cv2.COLOR_BGR2RGB)); fmt = QImage.Format_RGB888
    return QImage(rgb.data, w, h, rgb.strides[0], fmt).copy()


def ffprobe_dur(path):
    try:
        p = subprocess.run([FFMPEG, "-i", path], capture_output=True, text=True, errors="ignore", creationflags=NOWIN)
        m = re.search(r"Duration:\s*(\d+):(\d+):([\d.]+)", p.stderr)
        if m: return int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3])
    except Exception: pass
    return 0.0


def probe(path):
    k = kind_of(path)
    try:
        if k == "video":
            cap = cv2.VideoCapture(safe_path(path))
            fps = cap.get(cv2.CAP_PROP_FPS) or 30; n = cap.get(cv2.CAP_PROP_FRAME_COUNT); cap.release()
            d = n / fps if n > 0 else ffprobe_dur(path)
            return k, d or 5.0
        if k == "gif":
            im = Image.open(path)
            d = sum(max(20, f.info.get("duration", 100) or 100) for f in ImageSequence.Iterator(im)) / 1000
            return k, max(d, 0.1)
        if k == "image": return k, 5.0
        if k == "bone2d":
            from ..render.bone2d import file_duration
            return k, file_duration(path)
        if k == "audio": return k, ffprobe_dur(path) or 1.0
    except Exception: pass
    return None, 0.0


def _cubic_bezier(e, x):
    x1, y1, x2, y2 = e
    if (x1, y1, x2, y2) == (0, 0, 1, 1): return x
    x = min(1.0, max(0.0, float(x)))
    s = x
    for _ in range(10):
        cx = 3 * x1 * s * (1 - s) ** 2 + 3 * x2 * s * s * (1 - s) + s ** 3 - x
        dx = 3 * x1 * (1 - s) ** 2 + 6 * (x2 - x1) * s * (1 - s) + 3 * (1 - x2) * s * s
        if abs(cx) < 1e-5 or abs(dx) < 1e-6: break
        s = min(1.0, max(0.0, s - cx / dx))
    return 3 * y1 * s * (1 - s) ** 2 + 3 * y2 * s * s * (1 - s) + s ** 3


def _bounce_out(x, bounces=4, decay=0.52, power=1.0):
    x = min(1.0, max(0.0, float(x)))
    if x <= 0.0: return 0.0
    if x >= 1.0: return 1.0
    n = max(1, min(16, int(bounces)))
    r = math.sqrt(max(0.05, min(0.95, float(decay))))
    widths = [1.0] + [2.0 * (r ** k) for k in range(1, n)]
    tot = sum(widths)
    pos = x * tot
    acc = 0.0
    for k, w in enumerate(widths):
        if pos <= acc + w or k == n - 1:
            u = (pos - acc) / max(1e-6, w)
            if k == 0:
                return min(1.0, max(0.0, u ** (2.0 * float(power))))
            h = (float(decay) ** k) * float(power)
            return 1.0 - h * max(0.0, 1.0 - ((u - 0.5) * 2.0) ** 2)
        acc += w
    return 1.0


def _free_eval(pts, x, smooth=True):
    if not pts or len(pts) < 2: return x
    pts = sorted([(float(p[0]), float(p[1])) for p in pts], key=lambda p: p[0])
    if x <= pts[0][0]: return pts[0][1]
    if x >= pts[-1][0]: return pts[-1][1]
    if not smooth:
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            if x0 <= x <= x1:
                u = 0.0 if x1 <= x0 else (x - x0) / (x1 - x0)
                return y0 + (y1 - y0) * u
        return pts[-1][1]
    # Catmull-Rom / PCHIP-like smooth evaluation without clipping overshoot
    n = len(pts)
    px = [p[0] for p in pts]; py = [p[1] for p in pts]
    d = [(py[i + 1] - py[i]) / max(1e-6, px[i + 1] - px[i]) for i in range(n - 1)]
    m = [0.0] * n; m[0] = d[0]; m[-1] = d[-1]
    for i in range(1, n - 1): m[i] = (d[i - 1] + d[i]) * 0.5
    for i in range(n - 1):
        if x <= px[i + 1] or i == n - 2:
            h = max(1e-6, px[i + 1] - px[i]); t = min(1.0, max(0.0, (x - px[i]) / h))
            h00 = 2 * t ** 3 - 3 * t ** 2 + 1; h10 = t ** 3 - 2 * t ** 2 + t
            h01 = -2 * t ** 3 + 3 * t ** 2; h11 = t ** 3 - t ** 2
            return h00 * py[i] + h10 * h * m[i] + h01 * py[i + 1] + h11 * h * m[i + 1]
    return py[-1]


def bezier_ease(e, x):
    if isinstance(e, dict):
        mode = e.get("mode", "bezier")
        x = min(1.0, max(0.0, float(x)))
        if mode == "bounce":
            b, dec, pwr = e.get("bounces", 4), e.get("decay", 0.52), e.get("power", 1.0)
            d = e.get("dir", "out")
            if d == "in": return 1.0 - _bounce_out(1.0 - x, b, dec, pwr)
            if d == "inout":
                return 0.5 * (1.0 - _bounce_out(1.0 - 2.0 * x, b, dec, pwr)) if x < 0.5 else 0.5 + 0.5 * _bounce_out(2.0 * x - 1.0, b, dec, pwr)
            return _bounce_out(x, b, dec, pwr)
        if mode == "elastic":
            if x <= 0.0: return 0.0
            if x >= 1.0: return 1.0
            amp = float(e.get("amp", 1.0)); freq = float(e.get("freq", 3.0)); dec = float(e.get("decay", 5.0))
            d = e.get("dir", "out")
            def _el(t):
                v = 1.0 - amp * math.exp(-dec * t) * math.cos(freq * 2.0 * math.pi * t)
                v0 = 1.0 - amp
                v1 = 1.0 - amp * math.exp(-dec) * math.cos(freq * 2.0 * math.pi)
                return (v - v0) / max(1e-5, v1 - v0) if abs(v1 - v0) > 1e-5 else t
            if d == "in": return 1.0 - _el(1.0 - x)
            return _el(x)
        if mode == "cycle":
            cyc = max(0.5, float(e.get("cycles", 3.0)))
            wave = e.get("wave", "pingpong")
            amp = float(e.get("amp", 1.0))
            dec = max(0.0, min(0.99, float(e.get("decay", 0.0))))
            bias = float(e.get("bias", 0.0))
            ce = e.get("e", [0.42, 0.0, 0.58, 1.0])
            ph = x * cyc
            if wave == "sine":
                y = 0.5 - 0.5 * math.cos(2.0 * math.pi * ph)
            elif wave == "saw":
                u = ph % 1.0
                if x >= 1.0 - 1e-6: u = 1.0
                y = _cubic_bezier(ce, u)
            else:  # pingpong
                seg = int(math.floor(ph * 2.0))
                u = (ph * 2.0) % 1.0
                if seg % 2 == 1: u = 1.0 - u
                y = _cubic_bezier(ce, u)
            att = (1.0 - dec * x) if dec > 0.0 else 1.0
            return bias + y * amp * att
        if mode == "step":
            steps = max(1, int(e.get("steps", 4)))
            if steps == 1: return 1.0 if x >= 1.0 - 1e-6 else 0.0
            if x >= 1.0 - 1e-6: return 1.0
            return math.floor(x * steps) / float(steps - 1)
        if mode == "free":
            pts = e.get("pts", [[0.0, 0.0], [1.0, 1.0]])
            loop = max(1, int(e.get("loop", 1)))
            smooth = bool(e.get("smooth", True))
            pp = bool(e.get("pingpong", False))
            if loop <= 1:
                return _free_eval(pts, x, smooth)
            ph = x * loop
            seg = int(math.floor(ph))
            u = 1.0 if x >= 1.0 - 1e-6 else (ph % 1.0)
            if pp and (seg % 2 == 1): u = 1.0 - u
            return _free_eval(pts, u, smooth)
        e = e.get("e", [0, 0, 1, 1])
    return _cubic_bezier(e, x)


def reverse_curve(e):
    """Reverse a curve horizontally/vertically (1 - f(1 - x))."""
    if isinstance(e, dict):
        d = copy.deepcopy(e)
        m = d.get("mode", "bezier")
        if m in ("bounce", "elastic"):
            d["dir"] = "in" if d.get("dir", "out") == "out" else "out"
        elif m == "free":
            pts = [[round(1.0 - p[0], 3), round(1.0 - p[1], 3)] for p in d.get("pts", [[0, 0], [1, 1]])]
            d["pts"] = sorted(pts, key=lambda p: p[0])
        elif m == "cycle" and isinstance(d.get("e"), list):
            x1, y1, x2, y2 = d["e"]
            d["e"] = [round(1.0 - x2, 3), round(1.0 - y2, 3), round(1.0 - x1, 3), round(1.0 - y1, 3)]
        return d
    x1, y1, x2, y2 = e
    return [round(1.0 - x2, 3), round(1.0 - y2, 3), round(1.0 - x1, 3), round(1.0 - y1, 3)]


def curve_eval(pts, xs):
    pts = sorted(pts); px = np.array([p[0] for p in pts], float); py = np.array([p[1] for p in pts], float)
    n = len(px)
    if n < 2: return np.asarray(xs, float)
    d = np.diff(py) / np.maximum(np.diff(px), 1e-6)
    m = np.empty(n); m[0] = d[0]; m[-1] = d[-1]
    if n > 2: m[1:-1] = (d[:-1] + d[1:]) / 2
    for i in range(n - 1):
        if d[i] == 0: m[i] = m[i + 1] = 0
        else:
            a, b = m[i] / d[i], m[i + 1] / d[i]; s = a * a + b * b
            if s > 9: tau = 3 / math.sqrt(s); m[i] = tau * a * d[i]; m[i + 1] = tau * b * d[i]
    xs = np.asarray(xs, float)
    i = np.clip(np.searchsorted(px, xs) - 1, 0, n - 2)
    h = px[i + 1] - px[i]; t = np.clip((xs - px[i]) / np.maximum(h, 1e-6), 0, 1)
    h00 = 2 * t**3 - 3 * t**2 + 1; h10 = t**3 - 2 * t**2 + t; h01 = -2 * t**3 + 3 * t**2; h11 = t**3 - t**2
    y = h00 * py[i] + h10 * h * m[i] + h01 * py[i + 1] + h11 * h * m[i + 1]
    y = np.where(xs <= px[0], py[0], np.where(xs >= px[-1], py[-1], y))
    return np.clip(y, 0, 1)


def prop_at(c, name, lt):
    p = c["props"][name]; ks = p["k"]
    if not ks: return p["v"]
    if lt <= ks[0]["t"]: return ks[0]["v"]
    if lt >= ks[-1]["t"]: return ks[-1]["v"]
    for a, b in zip(ks, ks[1:]):
        if a["t"] <= lt <= b["t"]:
            span = b["t"] - a["t"]; u = 0 if span <= 0 else (lt - a["t"]) / span
            return a["v"] + (b["v"] - a["v"]) * bezier_ease(a.get("e", [0, 0, 1, 1]), u)
    return ks[-1]["v"]


def key_at(c, name, lt, tol=1 / 60):
    for k in c["props"][name]["k"]:
        if abs(k["t"] - lt) < tol: return k
    return None


def add_key(c, name, lt, v=None):
    p = c["props"][name]
    if v is None: v = prop_at(c, name, lt)
    k = key_at(c, name, lt)
    if k: k["v"] = v; return
    p["k"].append({"t": lt, "v": v, "e": [0, 0, 1, 1]}); p["k"].sort(key=lambda k: k["t"])


def remove_key(c, name, k):
    p = c["props"][name]; p["k"].remove(k)
    if not p["k"]: p["v"] = k["v"]


def set_prop(c, name, lt, v):
    if c["props"][name]["k"]: add_key(c, name, lt, v)
    else: c["props"][name]["v"] = v


# ---------------------------------------------------------------- media speed
# A clip's "speed" property is in percent (100 = normal) and can have keyframes. The clip's length on the timeline is the
# time you see; the file is read faster / slower. src_time() says which moment of the FILE is on screen at a moment of the clip.
SPEED_MIN, SPEED_MAX = 5.0, 1000.0
SPEED_KINDS = ("video", "audio", "gif", "compound")      # Patch 53: a compound clip has a speed too (what is inside runs faster / slower)
_SPEED_TABLES = OrderedDict()
_SPEED_STEP = 1.0 / 120


def clip_has_speed(c):
    if c.get("kind") not in SPEED_KINDS: return False
    p = (c.get("props") or {}).get("speed")
    return bool(p) and (bool(p["k"]) or abs(p["v"] - 100.0) > 1e-6)


def speed_at(c, lt):
    """Playback speed at local time lt (1.0 = normal)."""
    if not clip_has_speed(c): return 1.0
    return max(SPEED_MIN, min(SPEED_MAX, prop_at(c, "speed", lt))) / 100.0


def _speed_table(c):
    p = c["props"]["speed"]; ks = p["k"]
    key = tuple((k["t"], k["v"], tuple(k.get("e", (0, 0, 1, 1)))) for k in ks)
    hit = _SPEED_TABLES.get(key)
    if hit is not None: _SPEED_TABLES.move_to_end(key); return hit
    T = max(ks[-1]["t"], _SPEED_STEP * 2); ts = np.arange(0.0, T + _SPEED_STEP, _SPEED_STEP)
    sp = np.array([max(SPEED_MIN, min(SPEED_MAX, prop_at(c, "speed", float(t)))) / 100.0 for t in ts])
    cum = np.concatenate([[0.0], np.cumsum((sp[1:] + sp[:-1]) * 0.5 * np.diff(ts))])
    hit = (ts, cum, float(sp[-1]), float(sp[0])); _SPEED_TABLES[key] = hit
    while len(_SPEED_TABLES) > 64: _SPEED_TABLES.popitem(last=False)
    return hit


def _span(c, lts):
    """Seconds of the file that have passed at local times lts (array)."""
    ts, cum, last, first = _speed_table(c); lts = np.asarray(lts, float)
    out = np.interp(lts, ts, cum)
    out = np.where(lts > ts[-1], cum[-1] + (lts - ts[-1]) * last, out)
    return np.where(lts < 0, lts * first, out)


def src_time(c, lt):
    """The moment of the FILE that is shown at local time lt of the clip."""
    if not clip_has_speed(c): return c["inp"] + lt
    p = c["props"]["speed"]
    if not p["k"]: return c["inp"] + lt * max(SPEED_MIN, min(SPEED_MAX, p["v"])) / 100.0
    return c["inp"] + float(_span(c, [lt])[0])


def src_time_arr(c, lts):
    lts = np.asarray(lts, float)
    return c["inp"] + (_span(c, lts) if (clip_has_speed(c) and c["props"]["speed"]["k"]) else lts * speed_at(c, 0.0))


def local_of_src(c, rel):
    """Local time at which the file has moved `rel` seconds past the clip's start point (the inverse of src_time)."""
    if not clip_has_speed(c): return rel
    p = c["props"]["speed"]
    if not p["k"]: return rel / (max(SPEED_MIN, min(SPEED_MAX, p["v"])) / 100.0)
    ts, cum, last, first = _speed_table(c)
    return float(np.interp(rel, cum, ts)) if rel <= cum[-1] else float(ts[-1] + (rel - cum[-1]) / last)


def src_delta(c, d):
    """Seconds of the file covered by the first d seconds of the clip (negative d: extended with the speed at the start)."""
    return (src_time(c, d) - c["inp"]) if d >= 0 else d * speed_at(c, 0.0)


def src_limit(c):
    """How much of the file a clip can show: the file, and for an audio clip the tail that its filters (echo, reverb) add."""
    return c.get("src_dur", 0) + (c.get("afx_tail", 0.0) if c.get("kind") == "audio" else 0.0)


DEFAULT_SHORTCUTS = OrderedDict([
    ("play", "Space"), ("split", "Ctrl+B"), ("delete", "Delete"), ("undo", "Ctrl+Z"), ("redo", "Ctrl+Shift+Z"),
    ("copy", "Ctrl+C"), ("paste", "Ctrl+V"), ("duplicate", "Ctrl+D"), ("save", "Ctrl+S"), ("export", "Ctrl+E"),
    ("import", "Ctrl+I"), ("add_text", "T"), ("keyframe", "K"), ("prev_frame", "Left"), ("next_frame", "Right"),
    ("go_start", "Home"), ("go_end", "End"), ("zoom_in", "Ctrl+="), ("zoom_out", "Ctrl+-"), ("zoom_fit", "Shift+Z"),
    ("snap", "S"), ("home", "Ctrl+H"), ("add_marker", "M"), ("prev_marker", "Alt+Left"), ("next_marker", "Alt+Right")])


ACTION_LABELS = {"play": "Play / Pause", "split": "Split clip", "delete": "Delete clip", "undo": "Undo", "redo": "Redo",
    "copy": "Copy clip", "paste": "Paste clip", "duplicate": "Duplicate clip", "save": "Save project",
    "export": "Export", "import": "Import media", "add_text": "Add text", "keyframe": "Add / remove keyframe",
    "prev_frame": "Previous frame", "next_frame": "Next frame", "go_start": "Go to start", "go_end": "Go to end",
    "zoom_in": "Timeline zoom in", "zoom_out": "Timeline zoom out", "zoom_fit": "Timeline zoom to fit",
    "snap": "Toggle auto snap", "home": "Back to projects", "add_marker": "Add / remove marker", "prev_marker": "Previous marker", "next_marker": "Next marker"}


def with_groups(app, ids):
    """Add every clip that shares a group with any clip in ids."""
    gs = {c.get("group") for c in app.proj.clips if c["id"] in ids and c.get("group")}
    return set(ids) | {c["id"] for c in app.proj.clips if c.get("group") and c.get("group") in gs}


class Settings:
    def __init__(self):
        os.makedirs(APP_DIR, exist_ok=True)
        self.file = os.path.join(APP_DIR, "settings.json")
        self.d = {"asset_folder": os.path.join(os.path.expanduser("~"), "Videos"),
                  "project_folder": os.path.join(APP_DIR, "projects"),
                  "export_folder": os.path.join(os.path.expanduser("~"), "Videos"),
                  "preview_quality": 0.5, "preview_interp": "fast", "play_reduce": True, "frame_cache": 24,
                  "preview_fps": 30, "adaptive_preview": True, "hw_decode": False, "encode_hw": "auto", "proxy_preview": True, "proxy_height": 540, "proxy_quality": 23, "layout": None, "curve_presets": {}, "proxy_budget_gb": 40,
                  "fit_viewport": True, "gpu_compose": "auto", "render_threads": 0, "preview_ram_mb": 512, "ram_limit_mb": 1024, "low_priority": True, "proxy_hw": "auto", "audio_cache_gb": 8,
                  "migrated_v21": False, "waveform_gain": 3.0, "export_parallel": 2, "audio_input": "", "autosave": True, "autosave_min": 1,
                  "snap": True, "show_fps": False, "show_frame_detail": False, "bake": False, "fx_adapt": True, "bake_max_gb": 2, "default_w": 1920, "default_h": 1080, "default_fps": 30,
                  "export_preset": "fast", "export_space": 2, "after_split": "new", "fav_fonts": [], "show_build_preview": True, "shortcuts": dict(DEFAULT_SHORTCUTS), "theme": {}}
        try:
            with open(self.file, "r", encoding="utf-8") as f: d = json.load(f)
            sc = d.pop("shortcuts", {}); self.d.update(d); self.d["shortcuts"].update(sc)
        except Exception: pass
        load_theme(self.d.get("theme"))
        os.makedirs(self.d["project_folder"], exist_ok=True)
    def __getitem__(self, k): return self.d[k]
    def __setitem__(self, k, v): self.d[k] = v
    def save(self):
        self.d["theme"] = theme_changes()
        try:
            with open(self.file + ".tmp", "w", encoding="utf-8") as f: json.dump(self.d, f, indent=2, ensure_ascii=False)
            os.replace(self.file + ".tmp", self.file)       # a crash while writing keeps the old settings
        except Exception as ex: print("settings save failed", ex)


def make_clip(kind, path, track, start, dur, src_dur=0.0, name=""):
    return {"id": new_id(), "kind": kind, "path": path, "track": track, "start": start, "inp": 0.0, "dur": dur,
            "src_dur": src_dur, "name": name or (os.path.basename(path) if path else "Text"),
            "props": {k: {"v": v, "k": []} for k, v in DEFAULT_PROPS.items()},
            "blend": "normal", "effects": [],      # effects: ordered effect layers, see render/effects.py
            "text": "Your text", "font": "Segoe UI", "fsize": 96, "tcolor": "#ffffff", "bold": True,
            "stroke": 0, "scolor": "#000000", "mask": "None", "mask_feather": 0,
            "origin": [0.0, 0.0]}      # origin: the pivot of the media (turn / scale happen around it) as % of the media size from its centre; [0, 0] = the centre


def _migrate_text_shape(c):
    """Test versions kept Spacing / Slant / Curve on the clip itself; they are text effects now (keyframes included)."""
    for k, typ in (("tspace", "text_spacing"), ("tskew", "text_slant"), ("tcurve", "text_curve")):
        old = c.pop(k, None); pr = c.get("props", {}).pop(k, None) or {"v": old or 0, "k": []}
        if pr.get("v") or pr.get("k"):
            e = {"id": new_id(), "type": typ, "on": True, "spill": False, "p": {"amount": pr.get("v", 0)}}
            if pr.get("k"): e["keys"] = {"amount": pr["k"]}
            c.setdefault("effects", []).append(e)


def migrate_clip(c):
    """Older projects stored colour / chroma settings as fixed clip fields; turn them into effect layers (idempotent)."""
    if not isinstance(c, dict): return c
    for ch in c.get("children", []): migrate_clip(ch)
    if "effects" in c: return c
    fx = []
    if float(c.get("tint_amt", 0) or 0) > 0:
        fx.append({"id": new_id(), "type": "tint", "on": True, "p": {"color": c.get("tint", "#2f7bff"), "amount": float(c["tint_amt"])}})
    curve = c.get("curve")
    if isinstance(curve, dict) and any(curve.get(k, IDENT) != IDENT for k in "mrgb"):
        fx.append({"id": new_id(), "type": "curves", "on": True, "p": {"curve": copy.deepcopy(curve)}})
    if c.get("chroma_enabled"):
        fx.append({"id": new_id(), "type": "chroma", "on": True, "p": {"color": c.get("chroma_color", "#00ff00"), "tolerance": int(c.get("chroma_tolerance", 55))}})
    c["effects"] = fx
    for k in ("tint", "tint_amt", "curve", "chroma_enabled", "chroma_color", "chroma_tolerance"): c.pop(k, None)
    old = {"Rectangle": ("Rect", .94, .94), "Ellipse": ("Circle", 1.0, 1.0)}.get(c.get("mask"))      # the old "Alpha mask" drop-down
    if old: c["mask"] = old[0]; c["mask_shape"] = {"cx": .5, "cy": .5, "w": old[1], "h": old[2], "rot": 0.0, "round": 0.0, "invert": False, "pts": []}
    return c


def make_track(kind, name):
    return {"id": new_id(), "kind": kind, "name": name, "hidden": False, "muted": False, "locked": False}


class Project:
    def __init__(self, name="Untitled", w=1920, h=1080, fps=30):
        self.name, self.w, self.h, self.fps = name, int(w), int(h), int(fps)
        self.bg = "#000000"; self.path = None; self.media = []; self.clips = []; self.markers = []; self.marker_names = {}; self.marker_colors = {}; self.beat_grid = {"on": False, "show": True, "bpm": 120.0, "offset": 0.0, "div": 1.0}; self.graph = {"nodes": [], "links": [], "on": True}
        self.tracks = [make_track("video", "Video 1"), make_track("audio", "Audio 1")]
    def to_dict(self):
        return {"version": 2, "name": self.name, "w": self.w, "h": self.h, "fps": self.fps, "bg": self.bg,
                "media": self.media, "tracks": self.tracks, "clips": self.clips, "graph": self.graph, "markers": list(self.markers), "marker_names": dict(self.marker_names), "marker_colors": dict(self.marker_colors), "beat_grid": dict(self.beat_grid)}
    @staticmethod
    def from_dict(d):
        p = Project(d.get("name", "Untitled"), d.get("w", 1920), d.get("h", 1080), d.get("fps", 30))
        p.bg = d.get("bg", "#000000"); p.media = d.get("media", []); p.tracks = d.get("tracks") or p.tracks
        p.clips = d.get("clips", [])
        p.markers = sorted(round(float(x), 3) for x in (d.get("markers") or []) if isinstance(x, (int, float)))
        p.marker_names = {str(k): str(v) for k, v in (d.get("marker_names") or {}).items()}
        p.marker_colors = {str(k): str(v) for k, v in (d.get("marker_colors") or {}).items()}                 # Patch 44: mark colours + beat grid
        if isinstance(d.get("beat_grid"), dict): p.beat_grid.update({k: v for k, v in d["beat_grid"].items() if k in p.beat_grid})
        g = d.get("graph")
        if isinstance(g, dict): p.graph = {"nodes": list(g.get("nodes") or []), "links": list(g.get("links") or []), "on": g.get("on", True)}
        for t in p.tracks:
            for k, v in make_track(t.get("kind", "video"), "").items(): t.setdefault(k, v)
        for c in p.clips:
            migrate_clip(c)
            for k, v in make_clip(c.get("kind", "video"), c.get("path", ""), c.get("track"), 0, 1).items(): c.setdefault(k, v)
            _migrate_text_shape(c)
            for k, v in DEFAULT_PROPS.items(): c["props"].setdefault(k, {"v": v, "k": []})
        return p
    def duration(self): return max((c["start"] + c["dur"] for c in self.clips), default=0.0)
    def track(self, tid): return next((t for t in self.tracks if t["id"] == tid), None)
    def track_index(self, tid): return next((i for i, t in enumerate(self.tracks) if t["id"] == tid), 0)
    def add_track(self, kind, index=None):
        n = sum(1 for t in self.tracks if t["kind"] == kind) + 1
        tr = make_track(kind, f"{'Video' if kind == 'video' else 'Audio'} {n}")
        first_audio = next((i for i, t in enumerate(self.tracks) if t["kind"] == "audio"), len(self.tracks))
        if index is None: index = 0 if kind == "video" else len(self.tracks)
        index = min(index, first_audio) if kind == "video" else max(index, first_audio)
        self.tracks.insert(index, tr); return tr


def _shift_keys(clip, cut):
    for pr in clip["props"].values(): pr["k"] = [dict(k, t=k["t"] - cut) for k in pr["k"] if k["t"] >= cut]


SIZE_PRESETS = [("16:9  Landscape · 1920×1080", 1920, 1080), ("9:16  Vertical · 1080×1920", 1080, 1920), ("1:1  Square · 1080×1080", 1080, 1080),
           ("4:5  Portrait · 1080×1350", 1080, 1350), ("4:3  · 1440×1080", 1440, 1080), ("21:9  Cinema · 2560×1080", 2560, 1080),
           ("16:9  4K · 3840×2160", 3840, 2160), ("16:9  HD · 1280×720", 1280, 720)]


def _sel_clips(self):
    ids = set(getattr(self, "multi", set()) or ())
    if self.sel: ids.add(self.sel)
    return [c for c in self.proj.clips if c["id"] in ids] if self.proj else []


def _group_ids(app, c):
    g = c.get("group")
    return {o["id"] for o in app.proj.clips if g and o.get("group") == g} | {c["id"]}
