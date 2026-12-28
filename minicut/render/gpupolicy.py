"""GPU is REQUIRED when the machine has one: every effect that has a GPU version runs on the GPU, never on the CPU by choice.
If the GPU cannot even be given the work (no context, self-test failed, a draw call failed), that is a CRITICAL error (red, FATAL in the error hub,
red banner on the preview). The program then keeps the picture alive on the CPU so the project is not lost, but says so loudly.
CPU is only used without an error when the user switched the GPU off on purpose (Settings, or MINICUT_NO_GLFX / MINICUT_NO_MESHGL) or moderngl is missing."""
import os, threading

STATE = {"critical": None, "n": 0}
_lock = threading.Lock()


def wanted():
    """True when this machine is expected to draw on the GPU."""
    if os.environ.get("MINICUT_NO_GLFX") or os.environ.get("MINICUT_NO_MESHGL"): return False
    try:
        import moderngl  # noqa: F401
    except Exception:
        return False
    try:
        from .gpu import GPU
        return GPU.mode != "off"
    except Exception:
        return True


def force_gl():
    """The CPU-or-GPU timing contest (glfx.Chooser) is off while this is True: the GPU always wins."""
    return wanted()


def critical(why, source="gpu.required"):
    """The GPU failed although it is wanted. Safe to call from any thread, any number of times."""
    if not wanted(): return
    with _lock:
        first = STATE["critical"] is None; STATE["critical"] = str(why); STATE["n"] += 1
    try:
        from .. import errors
        errors.report(source, "CRITICAL: the GPU cannot be used: %s" % (why,), severity=errors.FATAL,
                      fix="effects are drawn on the CPU only because the GPU failed (slow, not normal). Press Test GPU in Settings, or update the graphics driver")
    except Exception:
        pass
    if first:
        try: print("\033[91m[CRITICAL] GPU required but failed: %s\033[0m" % (why,))
        except Exception: pass


def clear():
    with _lock: STATE["critical"] = None


def critical_text():
    return STATE["critical"]
