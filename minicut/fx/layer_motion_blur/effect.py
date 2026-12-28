"""Layer Motion Blur: renderer handles shutter sub-frame averaging during placement, so image pass is a no-op."""
from ..pool.gl import Built

ID = "layer_motion_blur"


def build(p, c, w, h, opaque):
    return Built([])
