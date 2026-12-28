"""Which device renders: the share of each frame's render time spent in GPU calls vs everything else (CPU), and which device ran each effect.
Percent = contribution to the render time of the frame (smoothed), not utilisation. GPU time = time inside GPU draw / effect-chain calls
(upload, shaders, read-back); CPU time = the rest of the frame (decode, resize, CPU effects, compositing on the CPU)."""
import threading, time
from collections import deque

_TL = threading.local()
_lock = threading.Lock()
LAST = {"engine": "—", "cpu": 100.0, "gpu": 0.0, "frames": 0, "frame_ms": 0.0, "w": 0, "h": 0}
FX = {}                       # effect id (or type) -> (type, "GPU" | "CPU"): the last device that really ran it
FX_DETAIL = {}                # effect id (or type) -> {"ms": float, "cpu": float, "gpu": float, "dev": str}
_EMA = 0.25
HIST = deque(maxlen=240)        # (time, frame ms, gpu ms) of the latest rendered frames


def frame_begin():
    if getattr(_TL, "f", None) is not None: return 0.0
    _TL.f = {"gpu": 0.0, "engine": None, "w": 0, "h": 0}; return time.perf_counter()


def set_frame_size(w, h):
    f = getattr(_TL, "f", None)
    if f is not None: f["w"] = int(w); f["h"] = int(h)


def frame_end(t0):
    if not t0: return
    f = getattr(_TL, "f", None); _TL.f = None
    if f is None: return
    total = max(1e-6, (time.perf_counter() - t0) * 1000.0); g = min(total, f["gpu"]); gp = 100.0 * g / total
    with _lock:
        n = LAST["frames"]; LAST["gpu"] = gp if n == 0 else LAST["gpu"] + (gp - LAST["gpu"]) * _EMA; LAST["cpu"] = 100.0 - LAST["gpu"]
        LAST["frame_ms"] = total if n == 0 else LAST["frame_ms"] + (total - LAST["frame_ms"]) * _EMA
        if f["w"] and f["h"]: LAST["w"] = f["w"]; LAST["h"] = f["h"]
        LAST["frames"] = n + 1
        HIST.append((time.monotonic(), total, g))
        if f["engine"]: LAST["engine"] = f["engine"]


def gpu_begin(): return time.perf_counter()


def gpu_end(t0):
    f = getattr(_TL, "f", None)
    if f is not None and t0: f["gpu"] += (time.perf_counter() - t0) * 1000.0


def set_engine(label):
    f = getattr(_TL, "f", None)
    if f is not None: f["engine"] = label


def note(e, dev):
    """Effect dict e ran on dev ('GPU' / 'CPU')."""
    try:
        k = e.get("id") or e.get("type")
        if FX.get(k, (None, None))[1] != dev:
            with _lock:
                if len(FX) > 2000: FX.clear()
                FX[k] = (e.get("type"), dev)
    except Exception: pass


def note_detail(e, dev, ms, cpu_pct, gpu_pct):
    """Record per-effect draw time (ms) and CPU/GPU share (%) with EMA smoothing."""
    note(e, dev)
    try:
        k = e.get("id") or e.get("type")
        ms = max(0.0, float(ms)); cpu_pct = max(0.0, min(100.0, float(cpu_pct))); gpu_pct = max(0.0, min(100.0, float(gpu_pct)))
        with _lock:
            if len(FX_DETAIL) > 2000: FX_DETAIL.clear()
            prev = FX_DETAIL.get(k)
            if prev is None or prev["dev"] != dev:
                FX_DETAIL[k] = {"ms": ms, "cpu": cpu_pct, "gpu": gpu_pct, "dev": dev}
            else:
                prev["ms"] += (ms - prev["ms"]) * _EMA
                prev["cpu"] += (cpu_pct - prev["cpu"]) * _EMA
                prev["gpu"] += (gpu_pct - prev["gpu"]) * _EMA
    except Exception: pass


def device_of(e):
    r = FX.get(e.get("id") or e.get("type")); return r[1] if r else None


def detail_of(e):
    with _lock:
        d = FX_DETAIL.get(e.get("id") or e.get("type"))
        return dict(d) if d else None


def snapshot():
    with _lock: return dict(LAST)


def recent(seconds=2.0):
    now = time.monotonic()
    with _lock: return [(ms, g) for t, ms, g in HIST if now - t <= seconds]


def diagnose(frames, budget, fps, target, playing, slowest=None):
    """(state, lines). state: "idle" | "smooth" | "stutter". slowest = (effect name, ms) or None."""
    if not playing: return "idle", ["กด Play เพื่อตรวจการกระตุก"]
    if not frames: return "idle", ["ยังไม่มีเฟรมใหม่ให้วัด (อาจเล่นจาก cache)"]
    times = [ms for ms, _ in frames]; total = max(1e-6, sum(times)); avg = total / len(times); worst = max(times)
    over = sum(1 for ms in times if ms > budget); gpu = 100.0 * sum(g for _, g in frames) / total
    low = fps > 0 and fps < target * 0.9
    if not (low or over > len(times) * 0.1 or worst > budget * 2): return "smooth", ["ทุกอย่างทันเวลา"]
    out = []
    if avg > budget:
        out.append("เรนเดอร์เฉลี่ย %.1f ms เกินงบ %.1f ms" % (avg, budget))
        out.append("เวลาส่วนใหญ่อยู่ที่ GPU" if gpu >= 50 else "เวลาส่วนใหญ่อยู่ที่ CPU (ถอดรหัส ย่อขยาย หรือเอฟเฟกต์ CPU)")
    elif over:
        out.append("กระตุกเป็นช่วง: %d จาก %d เฟรมช้า สูงสุด %.0f ms" % (over, len(times), worst))
        out.append("อาจเกิดจากโหลดคลิปหรือเตรียมเอฟเฟกต์ครั้งแรก")
    else:
        out.append("เรนเดอร์ทันงบ แต่ภาพขึ้นจอได้ %.0f จาก %.0f FPS" % (fps, target))
        out.append("คอขวดอยู่นอกตัวเรนเดอร์ ยังวัดสาเหตุไม่ได้")
    if slowest and slowest[1] > budget * 0.25: out.append("เอฟเฟกต์ช้าสุด: %s %.1f ms" % slowest)
    return "stutter", out
