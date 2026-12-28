"""Automatic subtitles with whisper.cpp (pywhispercpp): model download, speech to text, line breaking, SRT. No Qt here."""
import os, unicodedata, urllib.request
import numpy as np
from ..shared.core import APP_DIR

MODEL_DIR = os.path.join(APP_DIR, "whisper")
URL = "https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-%s.bin"
# (id, label). The first one is the default.
MODELS = [("base", "base – เล็ก เร็ว (ประมาณ 150 MB)"), ("tiny", "tiny – เล็กสุด แม่นน้อย (ประมาณ 80 MB)"),
          ("small", "small – แม่นขึ้น ช้าลง (ประมาณ 490 MB)"), ("medium-q5_0", "medium – แม่นกว่า ช้ามากบน CPU (ประมาณ 540 MB)"),
          ("large-v3-turbo-q5_0", "large-v3-turbo – แม่นสุดในรายการ (ประมาณ 575 MB)")]


def model_path(name): return os.path.join(MODEL_DIR, "ggml-%s.bin" % name)


def download_model(name, progress=None, cancelled=None):
    """Downloads once. Written to a .part file first: a broken download is never mistaken for a model."""
    dest = model_path(name)
    if os.path.isfile(dest): return dest
    os.makedirs(MODEL_DIR, exist_ok=True); tmp = dest + ".part"
    try:
        with urllib.request.urlopen(URL % name, timeout=30) as r, open(tmp, "wb") as f:
            total = int(r.headers.get("Content-Length") or 0); got = 0
            while True:
                if cancelled and cancelled(): return None
                chunk = r.read(1 << 18)
                if not chunk: break
                f.write(chunk); got += len(chunk)
                if progress and total: progress(got / total)
        if total and got != total: raise IOError("ดาวน์โหลดโมเดลไม่ครบ ลองใหม่อีกครั้ง")
        os.replace(tmp, dest)
        return dest
    finally:
        if os.path.exists(tmp):
            try: os.remove(tmp)
            except OSError: pass


def chunks(speech, total, limit=28.0):
    """Speech spans -> pieces of at most `limit` seconds for the model (Whisper works in 30 s windows)."""
    if speech is None: speech = [(0.0, total)]
    out = []
    for a, b in speech:
        while b - a > limit: out.append([a, a + limit]); a += limit
        if out and b - out[-1][0] <= limit and a - out[-1][1] < 0.6: out[-1][1] = b
        else: out.append([a, b])
    return out


def visible_len(s):
    """Characters that take room (Thai vowels and tone marks sit above / below their letter)."""
    return sum(1 for ch in s if unicodedata.category(ch) != "Mn")


def words_of(text):
    try:
        from pythainlp.tokenize import word_tokenize
        return word_tokenize(text, engine="newmm", keep_whitespace=True)
    except ImportError:
        import re
        return re.findall(r"\S+|\s+", text)


def split_lines(text, t0, t1, max_chars=28):
    """One recognised sentence -> [[start, end, line]]. Breaks between words; time is shared by the length of the lines."""
    text = " ".join(text.replace("\ufffd", "").split())
    if not text: return []
    lines = [""]
    for w in words_of(text):
        if lines[-1].strip() and visible_len((lines[-1] + w).strip()) > max_chars: lines.append("")
        lines[-1] += w
    lines = [l.strip() for l in lines if l.strip()]
    total = sum(max(1, visible_len(l)) for l in lines); out = []; t = t0
    for l in lines:
        d = (t1 - t0) * max(1, visible_len(l)) / total
        out.append([t, t + d, l]); t += d
    return out


def transcribe(audio16k, path, language="th", speech=None, max_chars=28, progress=None, cancelled=None):
    """audio16k: float32 mono at 16 kHz. speech: [(start, end)] in seconds, or None for everything."""
    from pywhispercpp.model import Model              # imported here: the editor still starts without it
    model = Model(path, redirect_whispercpp_logs_to=None, print_progress=False, print_realtime=False,
                  n_threads=max(1, (os.cpu_count() or 4) // 2))
    total = len(audio16k) / 16000.0; parts = chunks(speech, total); out = []
    for i, (a, b) in enumerate(parts):
        if cancelled and cancelled(): return None
        seg = np.ascontiguousarray(audio16k[int(a * 16000):int(b * 16000)], np.float32)
        if len(seg) < 17600: seg = np.concatenate([seg, np.zeros(17600 - len(seg), np.float32)])     # whisper.cpp skips under 1 s
        for s in model.transcribe(seg, language=language):
            s0 = a + max(0.0, s.t0 / 100.0); s1 = min(b, a + s.t1 / 100.0)
            if s1 > s0: out += split_lines(s.text, s0, s1, max_chars)
        if progress: progress((i + 1) / len(parts))
    return out


def srt_time(t):
    ms = int(round(max(0.0, t) * 1000))
    return "%02d:%02d:%02d,%03d" % (ms // 3600000, ms // 60000 % 60, ms // 1000 % 60, ms % 1000)


def to_srt(rows):
    return "".join("%d\n%s --> %s\n%s\n\n" % (i + 1, srt_time(a), srt_time(b), text) for i, (a, b, text) in enumerate(rows))
