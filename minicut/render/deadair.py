"""Auto dead-air cut: find where somebody is really speaking (Silero VAD, a small speech detection model) and cut the
rest out of one clip. No Qt here. Times are seconds of the FILE unless a name says otherwise."""
import copy, math
from ..shared.deps import *
from ..shared.core import *
from .nodegraph import clone_clip_nodes
from .fxkeys import cut_keys
from .noisecal import HOP, levels_db

MODEL = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "silero_vad.onnx")
VAD_SR, WIN, CTX = 16000, 512, 64
FRAME = WIN / VAD_SR                       # 32 ms: one speech probability

DEFAULTS = {"noise_db": -45.0, "speech": 50, "min_silence": 0.45, "min_speech": 0.20, "pad_before": 0.12, "pad_after": 0.18}


def resample_16k(mono, sr=SR):
    """Low-pass (so nothing folds back) then linear interpolation."""
    mono = np.asarray(mono, np.float32)
    n = np.arange(-48, 49); fc = 7600.0 / sr
    h = (2 * fc * np.sinc(2 * fc * n) * np.hamming(len(n))).astype(np.float32); h /= h.sum()
    block = sr * 30; out = []
    total = int(len(mono) * VAD_SR / sr)
    low = np.empty_like(mono)
    for i in range(0, len(mono), block):                      # in pieces: a long file does not need one huge buffer
        a = max(0, i - 48); b = min(len(mono), i + block + 48)
        seg = np.convolve(mono[a:b], h, mode="full")[48:48 + (b - a)]
        low[i:min(len(mono), i + block)] = seg[i - a:i - a + min(block, len(mono) - i)]
    for i in range(0, total, VAD_SR * 30):
        t = np.arange(i, min(total, i + VAD_SR * 30), dtype=np.float64) * (sr / VAD_SR)
        lo = int(t[0]); hi = min(len(low), int(t[-1]) + 2)
        out.append(np.interp(t - lo, np.arange(hi - lo), low[lo:hi]).astype(np.float32))
    return np.concatenate(out) if out else np.zeros(0, np.float32)


def speech_probs(mono, sr=SR, progress=None, cancelled=None):
    """One probability of 'this is a voice' for every 32 ms. Loudness does not matter to the model, the sound of it does."""
    import onnxruntime as ort                                  # imported here: the editor still starts without it
    opt = ort.SessionOptions(); opt.intra_op_num_threads = 1; opt.inter_op_num_threads = 1; opt.log_severity_level = 3
    sess = ort.InferenceSession(MODEL, sess_options=opt, providers=["CPUExecutionProvider"])
    x = resample_16k(mono, sr); n = int(math.ceil(len(x) / WIN))
    x = np.concatenate([np.zeros(CTX, np.float32), x, np.zeros(n * WIN - len(x), np.float32)])
    state = np.zeros((2, 1, 128), np.float32); rate = np.array(VAD_SR, np.int64); out = np.zeros(n, np.float32)
    for i in range(n):
        if i % 200 == 0:
            if cancelled and cancelled(): return None
            if progress: progress(i / max(1, n))
        p, state = sess.run(None, {"input": x[i * WIN: i * WIN + CTX + WIN][None, :], "state": state, "sr": rate})
        out[i] = p[0, 0]
    return out


def frame_levels(db, n):
    """The loudest 10 ms level inside each 32 ms model frame."""
    if not len(db): return np.full(n, -90.0)
    out = np.empty(n)
    for i in range(n):
        a = min(len(db) - 1, int(i * FRAME * SR / HOP)); b = max(a + 1, int(math.ceil((i + 1) * FRAME * SR / HOP)))
        out[i] = db[a:b].max()
    return out


def guess_noise(db):
    return float(np.clip(round(np.percentile(db, 10) + 3), -80, -20)) if len(db) else DEFAULTS["noise_db"]


def _runs(mask):
    d = np.diff(np.concatenate(([0], mask.astype(np.int8), [0])))
    return list(zip(np.nonzero(d == 1)[0], np.nonzero(d == -1)[0]))


def find_segments(probs, levels, total, s):
    """-> [[start, end, keep], ...] covering 0..total.
    A frame is speech when the model hears a voice AND it is louder than the noise line."""
    on = min(0.95, max(0.05, 1.0 - s["speech"] / 100.0)); off = max(0.02, on - 0.15)
    mask = np.zeros(len(probs), bool); inside = False
    for i, p in enumerate(probs):                              # two levels, so a word is not chopped where it gets softer
        loud = levels[i] >= s["noise_db"]
        inside = loud and (p >= on or (inside and p >= off))
        mask[i] = inside
    spans = [[a * FRAME, b * FRAME] for a, b in _runs(mask)]
    merged = []
    for a, b in spans:
        if merged and a - merged[-1][1] < s["min_silence"]: merged[-1][1] = b
        else: merged.append([a, b])
    keep = []
    for a, b in merged:
        if b - a < s["min_speech"]: continue
        a = max(0.0, a - s["pad_before"]); b = min(total, b + s["pad_after"])
        if keep and a <= keep[-1][1]: keep[-1][1] = max(keep[-1][1], b)
        elif b > a: keep.append([a, b])
    out = []; t = 0.0
    for a, b in keep:
        if a > t + 1e-6: out.append([t, a, False])
        out.append([a, b, True]); t = b
    if total > t + 1e-6: out.append([t, total, False])
    return out


def apply_overrides(segs, overrides):
    """overrides: [(time, keep)] - the segments the user switched by hand stay switched after the settings change."""
    for t, keep in overrides:
        for g in segs:
            if g[0] <= t < g[1]: g[2] = keep; break
    return segs


def noise_only(probs, levels, s):
    """Spans that are above the noise line but are not a voice (loud noise), for the preview."""
    on = min(0.95, max(0.05, 1.0 - s["speech"] / 100.0))
    return [(a * FRAME, b * FRAME) for a, b in _runs((levels >= s["noise_db"]) & (probs < max(0.02, on - 0.15)))]


# ───────────────────────── cutting the clip ─────────────────────────
def local_keep(c, segs, fps):
    """Kept segments (seconds from the clip's start point in the file) -> (start, end) in the clip's own time, on whole frames."""
    lts = np.linspace(0.0, c["dur"], max(2, int(c["dur"] * 100) + 1))
    src = src_time_arr(c, lts) - c["inp"]                      # follows the clip's speed, also a keyframed one
    out = []
    for a, b, keep in segs:
        if not keep: continue
        la, lb = float(np.interp(a, src, lts)), float(np.interp(b, src, lts))
        if b >= src[-1] - 0.02: lb = c["dur"]
        else: lb = min(c["dur"], math.ceil(lb * fps - 1e-6) / fps)
        la = max(0.0, math.floor(la * fps + 1e-6) / fps)
        if lb - la < 1.0 / fps - 1e-6: continue
        if out and la <= out[-1][1] + 1e-6: out[-1][1] = max(out[-1][1], lb)
        else: out.append([la, lb])
    return out


def _piece(c, a, b):
    p = copy.deepcopy(c)
    p["inp"] = c["inp"] + src_delta(c, a); p["dur"] = b - a
    cut_keys(p, a, b)
    return p


def cut_clip(proj, clip_id, keep):
    """Replace the clip with its kept pieces, side by side, and pull the later clips of the SAME track left by the time
    removed (gaps that were already there stay). Returns the ids of the pieces, or [] when there is nothing to do."""
    c = next((x for x in proj.clips if x["id"] == clip_id), None)
    if c is None or not keep: return []
    removed = c["dur"] - sum(b - a for a, b in keep)
    if removed <= 0.5 / max(1, proj.fps): return []
    end = c["start"] + c["dur"]; t = c["start"]; pieces = []
    for i, (a, b) in enumerate(keep):
        p = _piece(c, a, b); p["start"] = t; t += p["dur"]
        if i:
            p["id"] = new_id(); p.pop("group", None)
            clone_clip_nodes(proj, c["id"], p["id"])
        pieces.append(p)
    for o in proj.clips:
        if o["id"] != c["id"] and o["track"] == c["track"] and o["start"] >= end - 1e-6:
            o["start"] = max(0.0, o["start"] - removed)
    i = proj.clips.index(c); proj.clips[i:i + 1] = pieces
    return [p["id"] for p in pieces]
