"""79 Standard Shader Nodes across 9 categories for the GPU Uber-Shader Graph Compiler.

Socket types:
  - "float" : scalar float
  - "vec2"  : 2D vector / UV
  - "vec3"  : 3D vector / RGB
  - "color" : RGBA vec4 (Linear color space inside graph)
  - "image" : image / buffer (evaluated as vec4 at UV or sampler2D pass boundary)
"""

SHADER_CAT_ORDER = [
    "Input & Context",
    "Math & Logic",
    "UV & Coordinates",
    "Generators & SDF",
    "Color & Tone",
    "Spatial Filters",
    "Compositing",
    "Temporal & Multi-pass",
    "Output & Utility",
]

SHADER_CAT_COLORS = {
    "Input & Context":       "#22c55e",
    "Math & Logic":          "#3b82f6",
    "UV & Coordinates":      "#a855f7",
    "Generators & SDF":      "#f59e0b",
    "Color & Tone":          "#eab308",
    "Spatial Filters":       "#06b6d4",
    "Compositing":           "#ec4899",
    "Temporal & Multi-pass": "#f97316",
    "Output & Utility":      "#64748b",
}


def _n(cat, title, ins, outs, params, out_type, **kw):
    d = {
        "cat": cat,
        "title": title,
        "ins": ins,
        "outs": outs,
        "params": params,
        "out_type": out_type,
        "shader": True,
    }
    d.update(kw)
    return d


SHADER_NODE_TYPES = {
    # ══════════════════════════════════════════════════════════════════════════
    # 1. Input & Timeline Context (8 Nodes)
    # ══════════════════════════════════════════════════════════════════════════
    "fx_input": _n(
        "Input & Context", "Video Source",
        [("UV", "vec2")], ["Image"],
        [("track", "Track", "choice", "current", [("current", "Current Track"), ("bg", "Background")])],
        "image",
    ),
    "sh_image_tex": _n(
        "Input & Context", "Image / Texture",
        [("UV", "vec2")], ["Image"],
        [("path", "File", "text", "")],
        "image",
    ),
    "sh_uv": _n(
        "Input & Context", "UV Coordinates",
        [], ["UV", "Aspect UV"],
        [],
        "vec2",
        out_types=["vec2", "vec2"],
    ),
    "sh_time": _n(
        "Input & Context", "Time / Frame",
        [], ["Seconds", "Frame", "Progress"],
        [("speed", "Speed", "float", 1.0, -20.0, 20.0)],
        "float",
        out_types=["float", "float", "float"],
    ),
    "sh_resolution": _n(
        "Input & Context", "Resolution",
        [], ["Size (px)", "Aspect"],
        [],
        "vec2",
        out_types=["vec2", "float"],
    ),
    "sh_audio_fft": _n(
        "Input & Context", "Audio Spectrum (FFT)",
        [], ["Level"],
        [("band", "Band", "choice", "bass", [("bass", "Bass"), ("mid", "Mid"), ("treble", "Treble"), ("all", "Full Mix")]),
         ("gain", "Gain", "float", 1.0, 0.0, 10.0)],
        "float",
    ),
    "sh_angle2d": _n(
        "Input & Context", "Angle (2D)",
        [], ["Degrees", "Radians"],
        [("angle", "Angle", "float", 0.0, -180.0, 180.0)],
        "float",
    ),
    "sh_angle3d": _n(
        "Input & Context", "Angle (3D)",
        [], ["X", "Y", "Z"],
        [("rx", "Tilt x", "float", 0.0, -180.0, 180.0),
         ("ry", "Turn y", "float", 0.0, -180.0, 180.0),
         ("rz", "Roll", "float", 0.0, -180.0, 180.0)],
        "float",
    ),
    "sh_value": _n(
        "Input & Context", "Value (Scalar)",
        [], ["Value"],
        [("value", "Value", "float", 0.5, -1000.0, 1000.0)],
        "float",
    ),
    "sh_color": _n(
        "Input & Context", "Color Constant",
        [], ["Color"],
        [("color", "Color", "color", "#ffffff"),
         ("hdr", "HDR Gain", "float", 1.0, 0.0, 10.0)],
        "color",
    ),

    # ══════════════════════════════════════════════════════════════════════════
    # 2. Math & Logic (14 Nodes)
    # ══════════════════════════════════════════════════════════════════════════
    "sh_math": _n(
        "Math & Logic", "Math",
        [("A", "float", "a"), ("B", "float", "b")], ["Result"],
        [("op", "Operation", "choice", "add", [
            ("add", "Add (+)"), ("sub", "Subtract (-)"), ("mul", "Multiply (*)"),
            ("div", "Divide (/)"), ("pow", "Power (^)"), ("mod", "Modulo (%)"),
            ("min", "Min"), ("max", "Max"),
        ]),
         ("a", "A", "float", 0.0, -10000.0, 10000.0),
         ("b", "B", "float", 1.0, -10000.0, 10000.0)],
        "float",
    ),
    "sh_trig": _n(
        "Math & Logic", "Trigonometry",
        [("X", "float", "x"), ("Y", "float", "y")], ["Result"],
        [("op", "Function", "choice", "sin", [("sin", "Sin"), ("cos", "Cos"), ("tan", "Tan"), ("atan2", "Atan2(Y,X)")]),
         ("x", "X", "float", 0.0, -1000.0, 1000.0),
         ("y", "Y", "float", 1.0, -1000.0, 1000.0)],
        "float",
    ),
    "sh_vec_math": _n(
        "Math & Logic", "Vector Math",
        [("A", "vec3"), ("B", "vec3")], ["Vector", "Value"],
        [("op", "Operation", "choice", "add", [
            ("add", "Add"), ("sub", "Subtract"), ("mul", "Multiply"),
            ("dot", "Dot Product"), ("cross", "Cross Product"),
            ("norm", "Normalize"), ("len", "Length"), ("dist", "Distance"),
        ])],
        "vec3",
        out_types=["vec3", "float"],
    ),
    "sh_map_range": _n(
        "Math & Logic", "Map Range",
        [("Value", "float", "val")], ["Result"],
        [("val", "Value", "float", 0.5, -1000.0, 1000.0),
         ("in_min", "In Min", "float", 0.0, -1000.0, 1000.0),
         ("in_max", "In Max", "float", 1.0, -1000.0, 1000.0),
         ("out_min", "Out Min", "float", 0.0, -1000.0, 1000.0),
         ("out_max", "Out Max", "float", 1.0, -1000.0, 1000.0),
         ("clamp", "Clamp", "bool", True)],
        "float",
    ),
    "sh_clamp": _n(
        "Math & Logic", "Clamp",
        [("Value", "float", "val")], ["Result"],
        [("val", "Value", "float", 0.5, -1000.0, 1000.0),
         ("min", "Min", "float", 0.0, -1000.0, 1000.0),
         ("max", "Max", "float", 1.0, -1000.0, 1000.0)],
        "float",
    ),
    "sh_smoothstep": _n(
        "Math & Logic", "Smoothstep",
        [("Value", "float", "val"), ("Edge0", "float", "e0"), ("Edge1", "float", "e1")], ["Result"],
        [("val", "Value", "float", 0.5, -1000.0, 1000.0),
         ("e0", "Edge 0", "float", 0.0, -1000.0, 1000.0),
         ("e1", "Edge 1", "float", 1.0, -1000.0, 1000.0)],
        "float",
    ),
    "sh_mix": _n(
        "Math & Logic", "Mix / Lerp",
        [("A", "color"), ("B", "color"), ("Factor", "float", "fac")], ["Result"],
        [("fac", "Factor", "float", 0.5, 0.0, 1.0)],
        "color",
    ),
    "sh_compare": _n(
        "Math & Logic", "Compare",
        [("A", "float", "a"), ("B", "float", "b")], ["Mask"],
        [("op", "Condition", "choice", "gt", [
            ("gt", ">"), ("lt", "<"), ("ge", ">="), ("le", "<="), ("eq", "=="), ("ne", "!="),
        ]),
         ("a", "A", "float", 0.5, -1000.0, 1000.0),
         ("b", "B", "float", 0.5, -1000.0, 1000.0),
         ("eps", "Epsilon", "float", 0.001, 0.0, 1.0)],
        "float",
    ),
    "sh_bool": _n(
        "Math & Logic", "Boolean Logic",
        [("A", "float"), ("B", "float")], ["Result"],
        [("op", "Gate", "choice", "and", [("and", "AND"), ("or", "OR"), ("not", "NOT (A)"), ("xor", "XOR")])],
        "float",
    ),
    "sh_deriv": _n(
        "Math & Logic", "Derivative (dFdx/dFdy)",
        [("Value", "float")], ["Result"],
        [("op", "Mode", "choice", "fwidth", [("dfdx", "dFdx"), ("dfdy", "dFdy"), ("fwidth", "fwidth")])],
        "float",
    ),
    "sh_round": _n(
        "Math & Logic", "Rounding",
        [("Value", "float", "val")], ["Result"],
        [("op", "Mode", "choice", "fract", [("floor", "Floor"), ("ceil", "Ceil"), ("round", "Round"), ("fract", "Fract")]),
         ("val", "Value", "float", 0.0, -1000.0, 1000.0)],
        "float",
    ),
    "sh_abs_sign": _n(
        "Math & Logic", "Abs / Sign",
        [("Value", "float", "val")], ["Result"],
        [("op", "Mode", "choice", "abs", [("abs", "Abs"), ("sign", "Sign")]),
         ("val", "Value", "float", 0.0, -1000.0, 1000.0)],
        "float",
    ),
    "sh_matrix": _n(
        "Math & Logic", "Matrix Transform",
        [("Vector", "vec3")], ["Vector"],
        [("rx", "Rotate X", "float", 0.0, -360.0, 360.0),
         ("ry", "Rotate Y", "float", 0.0, -360.0, 360.0),
         ("rz", "Rotate Z", "float", 0.0, -360.0, 360.0),
         ("sx", "Scale X", "float", 1.0, -10.0, 10.0),
         ("sy", "Scale Y", "float", 1.0, -10.0, 10.0)],
        "vec3",
    ),
    "sh_switch": _n(
        "Math & Logic", "Switch / Branch",
        [("Condition", "float", "cond"), ("A (False)", "color"), ("B (True)", "color")], ["Result"],
        [("cond", "Condition", "float", 0.0, 0.0, 1.0)],
        "color",
    ),

    # ══════════════════════════════════════════════════════════════════════════
    # 3. UV & Coordinate Manipulation (9 Nodes)
    # ══════════════════════════════════════════════════════════════════════════
    "sh_transform_2d": _n(
        "UV & Coordinates", "Transform 2D",
        [("UV", "vec2"), ("Angle", "float", "angle"), ("Scale", "float", "scale")], ["UV"],
        [("tx", "Translate X", "float", 0.0, -2.0, 2.0),
         ("ty", "Translate Y", "float", 0.0, -2.0, 2.0),
         ("angle", "Rotate (deg)", "float", 0.0, -360.0, 360.0),
         ("scale", "Scale", "float", 1.0, 0.01, 20.0)],
        "vec2",
    ),
    "sh_polar": _n(
        "UV & Coordinates", "Polar Coordinates",
        [("UV", "vec2")], ["Polar UV"],
        [("mode", "Direction", "choice", "to_polar", [("to_polar", "Cartesian -> Polar"), ("to_cart", "Polar -> Cartesian")])],
        "vec2",
    ),
    "sh_tile": _n(
        "UV & Coordinates", "Tile / Repeat",
        [("UV", "vec2"), ("Scale X", "float", "sx"), ("Scale Y", "float", "sy")], ["UV"],
        [("sx", "Repeat X", "float", 2.0, 0.1, 100.0),
         ("sy", "Repeat Y", "float", 2.0, 0.1, 100.0),
         ("mirror", "Mirror Tile", "bool", False)],
        "vec2",
    ),
    "sh_mirror": _n(
        "UV & Coordinates", "Mirror / Flip",
        [("UV", "vec2")], ["UV"],
        [("mode", "Mode", "choice", "x", [("x", "Mirror X"), ("y", "Mirror Y"), ("xy", "Mirror XY"), ("flip_x", "Flip X"), ("flip_y", "Flip Y")])],
        "vec2",
    ),
    "sh_kaleidoscope": _n(
        "UV & Coordinates", "Kaleidoscope",
        [("UV", "vec2"), ("Segments", "float", "segs"), ("Angle", "float", "angle")], ["UV"],
        [("segs", "Segments", "float", 6.0, 2.0, 32.0),
         ("angle", "Rotation", "float", 0.0, -360.0, 360.0)],
        "vec2",
    ),
    "sh_uv_displace": _n(
        "UV & Coordinates", "UV Displace",
        [("Image", "image"), ("UV", "vec2"), ("Offset", "vec2"), ("Strength", "float", "strength")], ["Image"],
        [("strength", "Strength", "float", 0.05, -1.0, 1.0)],
        "image",
    ),
    "sh_spherize": _n(
        "UV & Coordinates", "Spherize / Fisheye",
        [("UV", "vec2"), ("Amount", "float", "amount")], ["UV"],
        [("amount", "Amount", "float", 0.5, -2.0, 2.0),
         ("radius", "Radius", "float", 0.5, 0.05, 2.0)],
        "vec2",
    ),
    "sh_twirl": _n(
        "UV & Coordinates", "Twirl / Swirl",
        [("UV", "vec2"), ("Angle", "float", "angle"), ("Radius", "float", "radius")], ["UV"],
        [("angle", "Angle (rad)", "float", 3.0, -20.0, 20.0),
         ("radius", "Radius", "float", 0.5, 0.05, 2.0)],
        "vec2",
    ),
    "sh_pixelate": _n(
        "UV & Coordinates", "Pixelate / Quantize",
        [("UV", "vec2"), ("Blocks", "float", "blocks")], ["UV"],
        [("blocks", "Blocks", "float", 64.0, 2.0, 512.0)],
        "vec2",
    ),

    # ══════════════════════════════════════════════════════════════════════════
    # 4. Procedural Generators & SDF (10 Nodes)
    # ══════════════════════════════════════════════════════════════════════════
    "sh_simplex": _n(
        "Generators & SDF", "Perlin / Simplex Noise",
        [("UV", "vec2"), ("Scale", "float", "scale"), ("Seed", "float", "seed")], ["Value"],
        [("scale", "Scale", "float", 6.0, 0.1, 100.0),
         ("seed", "Seed", "float", 0.0, -1000.0, 1000.0)],
        "float",
    ),
    "sh_voronoi": _n(
        "Generators & SDF", "Voronoi / Cellular",
        [("UV", "vec2"), ("Scale", "float", "scale"), ("Jitter", "float", "jitter")], ["Distance", "Cell ID"],
        [("scale", "Scale", "float", 6.0, 0.1, 100.0),
         ("jitter", "Jitter", "float", 1.0, 0.0, 1.0)],
        "float",
        out_types=["float", "float"],
    ),
    "sh_fbm": _n(
        "Generators & SDF", "Fractal Noise (fBm)",
        [("UV", "vec2"), ("Scale", "float", "scale"), ("Detail", "float", "octaves")], ["Value"],
        [("scale", "Scale", "float", 4.0, 0.1, 100.0),
         ("octaves", "Octaves", "int", 4, 1, 8),
         ("roughness", "Roughness", "float", 0.5, 0.1, 0.9)],
        "float",
    ),
    "sh_wave": _n(
        "Generators & SDF", "Wave Pattern",
        [("UV", "vec2"), ("Scale", "float", "scale"), ("Phase", "float", "phase")], ["Value"],
        [("shape", "Wave", "choice", "sine", [("sine", "Sine"), ("rings", "Rings"), ("saw", "Sawtooth")]),
         ("scale", "Scale", "float", 10.0, 0.1, 100.0),
         ("phase", "Phase", "float", 0.0, -100.0, 100.0)],
        "float",
    ),
    "sh_gradient": _n(
        "Generators & SDF", "Gradient",
        [("UV", "vec2")], ["Color", "Factor"],
        [("mode", "Type", "choice", "linear", [("linear", "Linear"), ("radial", "Radial"), ("angular", "Angular")]),
         ("col_a", "Color A", "color", "#000000"),
         ("col_b", "Color B", "color", "#ffffff")],
        "color",
        out_types=["color", "float"],
    ),
    "sh_gradient_multi": _n(
        "Generators & SDF", "Gradient (multi-stop)",
        [("UV", "vec2")], ["Color", "Factor"],
        [("mode", "Type", "choice", "linear", [("linear", "Linear"), ("radial", "Radial"), ("angular", "Angular")]),
         ("stops", "Colors", "text", "0:#000000,0.5:#2f7bff,1:#ffffff")],
        "color",
        out_types=["color", "float"],
    ),
    "sh_area": _n(
        "Generators & SDF", "Area",
        [("UV", "vec2")], ["Mask"],
        [("cx", "X", "float", 0.5, 0.0, 1.0), ("cy", "Y", "float", 0.5, 0.0, 1.0),
         ("w", "Width", "float", 0.5, 0.01, 2.0), ("h", "Height", "float", 0.5, 0.01, 2.0)],
        "float",
    ),
    "sh_checker": _n(
        "Generators & SDF", "Checkerboard",
        [("UV", "vec2"), ("Scale", "float", "scale")], ["Color", "Mask"],
        [("scale", "Scale", "float", 8.0, 1.0, 128.0),
         ("col_a", "Color A", "color", "#20242c"),
         ("col_b", "Color B", "color", "#d8dee9")],
        "color",
        out_types=["color", "float"],
    ),
    "sh_grid": _n(
        "Generators & SDF", "Grid / Brick",
        [("UV", "vec2"), ("Scale", "float", "scale"), ("Width", "float", "width")], ["Mask"],
        [("mode", "Mode", "choice", "grid", [("grid", "Grid"), ("brick", "Brick")]),
         ("scale", "Scale", "float", 8.0, 1.0, 128.0),
         ("width", "Line Width", "float", 0.06, 0.005, 0.5)],
        "float",
    ),
    "sh_white_noise": _n(
        "Generators & SDF", "White Noise",
        [("UV", "vec2"), ("Seed", "float", "seed")], ["Value"],
        [("seed", "Seed", "float", 0.0, -1000.0, 1000.0)],
        "float",
    ),
    "sh_shape_sdf": _n(
        "Generators & SDF", "Shape SDF",
        [("UV", "vec2"), ("Size", "float", "size"), ("Feather", "float", "feather")], ["Mask", "Distance"],
        [("shape", "Shape", "choice", "circle", [("circle", "Circle"), ("box", "Rounded Box"), ("star", "Star"), ("poly", "Polygon")]),
         ("size", "Size", "float", 0.3, 0.01, 1.5),
         ("round", "Roundness", "float", 0.05, 0.0, 0.5),
         ("feather", "Feather", "float", 0.01, 0.0, 0.5)],
        "float",
        out_types=["float", "float"],
    ),
    "sh_sdf_bool": _n(
        "Generators & SDF", "SDF Boolean",
        [("A", "float"), ("B", "float"), ("Smooth", "float", "k")], ["Distance"],
        [("op", "Operation", "choice", "smin", [("union", "Union"), ("sub", "Subtract"), ("isect", "Intersect"), ("smin", "Smooth Union")]),
         ("k", "Smoothness", "float", 0.1, 0.001, 1.0)],
        "float",
    ),

    # ══════════════════════════════════════════════════════════════════════════
    # 5. Color & Tone Grading (12 Nodes)
    # ══════════════════════════════════════════════════════════════════════════
    "sh_color_ramp": _n(
        "Color & Tone", "Color Ramp",
        [("Factor", "float", "fac")], ["Color"],
        [("fac", "Factor", "float", 0.5, 0.0, 1.0),
         ("pos_a", "Stop A", "float", 0.0, 0.0, 1.0),
         ("col_a", "Color A", "color", "#000000"),
         ("pos_b", "Stop B", "float", 1.0, 0.0, 1.0),
         ("col_b", "Color B", "color", "#ffffff")],
        "color",
    ),
    "sh_rgb_curves": _n(
        "Color & Tone", "RGB Curves",
        [("Color", "color")], ["Color"],
        [("master", "Master", "float", 1.0, 0.1, 4.0),
         ("r", "Red", "float", 1.0, 0.1, 4.0),
         ("g", "Green", "float", 1.0, 0.1, 4.0),
         ("b", "Blue", "float", 1.0, 0.1, 4.0)],
        "color",
    ),
    "sh_hsv_adjust": _n(
        "Color & Tone", "HSV Adjust",
        [("Color", "color"), ("Hue", "float", "hue"), ("Sat", "float", "sat"), ("Val", "float", "val")], ["Color"],
        [("hue", "Hue", "float", 0.0, -180.0, 180.0),
         ("sat", "Saturation", "float", 1.0, 0.0, 3.0),
         ("val", "Value", "float", 1.0, 0.0, 3.0)],
        "color",
    ),
    "sh_brightness_contrast": _n(
        "Color & Tone", "Brightness / Contrast",
        [("Color", "color"), ("Bright", "float", "bright"), ("Contrast", "float", "contrast")], ["Color"],
        [("bright", "Brightness", "float", 0.0, -1.0, 1.0),
         ("contrast", "Contrast", "float", 1.0, 0.0, 4.0)],
        "color",
    ),
    "sh_exposure_gamma": _n(
        "Color & Tone", "Exposure / Gamma",
        [("Color", "color"), ("Exposure", "float", "exposure"), ("Gamma", "float", "gamma")], ["Color"],
        [("exposure", "Exposure (EV)", "float", 0.0, -5.0, 5.0),
         ("gamma", "Gamma", "float", 1.0, 0.1, 4.0)],
        "color",
    ),
    "sh_color_balance": _n(
        "Color & Tone", "Color Balance",
        [("Color", "color")], ["Color"],
        [("lift", "Lift (Shadows)", "color", "#808080"),
         ("gamma", "Gamma (Mids)", "color", "#808080"),
         ("gain", "Gain (Highs)", "color", "#808080")],
        "color",
    ),
    "sh_invert": _n(
        "Color & Tone", "Invert",
        [("Color", "color"), ("Amount", "float", "amount")], ["Color"],
        [("amount", "Amount", "float", 1.0, 0.0, 1.0)],
        "color",
    ),
    "sh_posterize": _n(
        "Color & Tone", "Posterize",
        [("Color", "color"), ("Steps", "float", "steps")], ["Color"],
        [("steps", "Steps", "float", 6.0, 2.0, 64.0)],
        "color",
    ),
    "sh_threshold": _n(
        "Color & Tone", "Threshold",
        [("Value", "color"), ("Level", "float", "level")], ["Mask"],
        [("level", "Level", "float", 0.5, 0.0, 1.0),
         ("soft", "Softness", "float", 0.02, 0.0, 0.5)],
        "float",
    ),
    "sh_chroma_key": _n(
        "Color & Tone", "Chroma Key",
        [("Image", "color")], ["Image", "Alpha"],
        [("key", "Key Color", "color", "#00ff00"),
         ("tol", "Tolerance", "float", 0.25, 0.01, 1.0),
         ("soft", "Softness", "float", 0.1, 0.0, 0.5),
         ("spill", "Spill Suppress", "float", 0.5, 0.0, 1.0)],
        "color",
        out_types=["color", "float"],
    ),
    "sh_lut_3d": _n(
        "Color & Tone", "3D LUT Loader",
        [("Color", "color"), ("Mix", "float", "mix")], ["Color"],
        [("cube", ".cube File", "text", ""),
         ("mix", "Mix", "float", 1.0, 0.0, 1.0)],
        "color",
    ),
    "sh_channel_sc": _n(
        "Color & Tone", "Channel Split / Combine",
        [("Color", "color"), ("R/H/Y", "float", "c0"), ("G/S/U", "float", "c1"), ("B/V/V", "float", "c2"), ("A", "float", "c3")],
        ["Color", "C0", "C1", "C2", "A"],
        [("space", "Space", "choice", "rgba", [("rgba", "RGBA"), ("hsva", "HSVA"), ("yuv", "YUV")]),
         ("mode", "Mode", "choice", "split", [("split", "Split"), ("combine", "Combine")]),
         ("c0", "C0", "float", 0.0, 0.0, 1.0),
         ("c1", "C1", "float", 0.0, 0.0, 1.0),
         ("c2", "C2", "float", 0.0, 0.0, 1.0),
         ("c3", "A", "float", 1.0, 0.0, 1.0)],
        "color",
        out_types=["color", "float", "float", "float", "float"],
    ),

    # ══════════════════════════════════════════════════════════════════════════
    # 6. Spatial Filters & Convolution (9 Nodes)
    # ══════════════════════════════════════════════════════════════════════════
    "sh_gaussian_blur": _n(
        "Spatial Filters", "Gaussian Blur",
        [("Image", "image"), ("Radius", "float", "radius")], ["Image"],
        [("radius", "Radius (px)", "float", 10.0, 0.0, 100.0)],
        "image",
        multipass="gaussian",
    ),
    "sh_box_blur": _n(
        "Spatial Filters", "Box Blur",
        [("Image", "image"), ("Radius", "float", "radius")], ["Image"],
        [("radius", "Radius (px)", "float", 6.0, 0.0, 60.0)],
        "image",
        multipass="box",
    ),
    "sh_dir_blur": _n(
        "Spatial Filters", "Directional / Motion Blur",
        [("Image", "image"), ("Direction", "vec2"), ("Amount", "float", "amount")], ["Image"],
        [("amount", "Amount (px)", "float", 15.0, 0.0, 100.0),
         ("angle", "Angle (deg)", "float", 0.0, -180.0, 180.0)],
        "image",
        multipass="dir_blur",
    ),
    "sh_radial_blur": _n(
        "Spatial Filters", "Radial / Zoom Blur",
        [("Image", "image"), ("Amount", "float", "amount")], ["Image"],
        [("amount", "Amount", "float", 0.15, 0.0, 1.0),
         ("cx", "Center X", "float", 0.5, 0.0, 1.0),
         ("cy", "Center Y", "float", 0.5, 0.0, 1.0)],
        "image",
        multipass="radial_blur",
    ),
    "sh_sharpen": _n(
        "Spatial Filters", "Sharpen / Unsharp Mask",
        [("Image", "image"), ("Amount", "float", "amount")], ["Image"],
        [("amount", "Amount", "float", 1.0, 0.0, 5.0),
         ("radius", "Radius", "float", 1.5, 0.5, 5.0)],
        "image",
        multipass="sharpen",
    ),
    "sh_edge_detect": _n(
        "Spatial Filters", "Edge Detection",
        [("Image", "image"), ("Gain", "float", "gain")], ["Image"],
        [("op", "Operator", "choice", "sobel", [("sobel", "Sobel"), ("prewitt", "Prewitt")]),
         ("gain", "Gain", "float", 1.5, 0.1, 10.0)],
        "image",
        multipass="edge",
    ),
    "sh_morphology": _n(
        "Spatial Filters", "Morphology (Erode/Dilate)",
        [("Image", "image"), ("Radius", "float", "radius")], ["Image"],
        [("op", "Mode", "choice", "dilate", [("dilate", "Dilate (Max)"), ("erode", "Erode (Min)")]),
         ("radius", "Radius (px)", "float", 2.0, 1.0, 8.0)],
        "image",
        multipass="morph",
    ),
    "sh_custom_kernel": _n(
        "Spatial Filters", "Custom Kernel (3x3 / 5x5)",
        [("Image", "image")], ["Image"],
        [("kernel", "3x3 Matrix", "text", "0,-1,0,-1,5,-1,0,-1,0")],
        "image",
        multipass="kernel",
    ),
    "sh_median": _n(
        "Spatial Filters", "Median Filter",
        [("Image", "image")], ["Image"],
        [("radius", "Radius", "int", 1, 1, 2)],
        "image",
        multipass="median",
    ),

    # ══════════════════════════════════════════════════════════════════════════
    # 7. Compositing & Blending (6 Nodes)
    # ══════════════════════════════════════════════════════════════════════════
    "sh_blend": _n(
        "Compositing", "Blend Mode",
        [("Base", "color"), ("Blend", "color"), ("Opacity", "float", "opacity")], ["Result"],
        [("mode", "Mode", "choice", "screen", [
            ("normal", "Normal"), ("add", "Add"), ("mul", "Multiply"),
            ("screen", "Screen"), ("overlay", "Overlay"), ("soft", "Soft Light"),
            ("diff", "Difference"), ("darken", "Darken"), ("lighten", "Lighten"),
        ]),
         ("opacity", "Opacity", "float", 1.0, 0.0, 1.0)],
        "color",
    ),
    "sh_alpha_over": _n(
        "Compositing", "Alpha Over",
        [("Top (A)", "color"), ("Bottom (B)", "color"), ("Opacity", "float", "opacity")], ["Result"],
        [("opacity", "Opacity", "float", 1.0, 0.0, 1.0)],
        "color",
    ),
    "sh_premul": _n(
        "Compositing", "Premultiply / Unpremultiply",
        [("Color", "color")], ["Color"],
        [("mode", "Mode", "choice", "premul", [("premul", "Premultiply"), ("unpremul", "Unpremultiply")])],
        "color",
    ),
    "sh_mask": _n(
        "Compositing", "Mask / Stencil",
        [("Image", "color"), ("Mask", "float")], ["Image"],
        [("invert", "Invert Mask", "bool", False)],
        "color",
    ),
    "sh_chromab": _n(
        "Compositing", "Chromatic Aberration",
        [("Image", "image"), ("UV", "vec2"), ("Amount", "float", "amount")], ["Image"],
        [("amount", "Amount", "float", 0.01, -0.2, 0.2),
         ("radial", "Radial", "bool", True)],
        "image",
    ),
    "sh_channel_copy": _n(
        "Compositing", "Channel Copy",
        [("Target", "color"), ("Source", "color")], ["Color"],
        [("src", "Source Ch", "choice", "lum", [("r", "R"), ("g", "G"), ("b", "B"), ("a", "A"), ("lum", "Luminance")]),
         ("dst", "Target Ch", "choice", "a", [("r", "R"), ("g", "G"), ("b", "B"), ("a", "A")])],
        "color",
    ),

    # ══════════════════════════════════════════════════════════════════════════
    # 8. Temporal & Multi-pass Effects (6 Nodes)
    # ══════════════════════════════════════════════════════════════════════════
    "sh_frame_delay": _n(
        "Temporal & Multi-pass", "Frame Delay / Echo",
        [("Image", "image"), ("Mix", "float", "mix")], ["Image"],
        [("frames", "Delay Frames", "int", 2, 1, 16),
         ("mix", "Mix", "float", 0.5, 0.0, 1.0)],
        "image",
        temporal="delay",
    ),
    "sh_feedback": _n(
        "Temporal & Multi-pass", "Feedback Loop",
        [("Image", "image"), ("Decay", "float", "decay")], ["Image"],
        [("decay", "Decay", "float", 0.85, 0.0, 0.99)],
        "image",
        temporal="feedback",
    ),
    "sh_optical_flow": _n(
        "Temporal & Multi-pass", "Optical Flow",
        [("Image", "image")], ["Flow (Vec2)"],
        [("scale", "Sensitivity", "float", 4.0, 0.1, 30.0)],
        "vec2",
        temporal="flow",
    ),
    "sh_temporal_acc": _n(
        "Temporal & Multi-pass", "Temporal Accumulate",
        [("Image", "image"), ("Blend", "float", "blend")], ["Image"],
        [("blend", "Persistence", "float", 0.75, 0.0, 0.98)],
        "image",
        temporal="accum",
    ),
    "sh_time_remap": _n(
        "Temporal & Multi-pass", "Time Remap",
        [("Image", "image"), ("Offset", "float", "offset")], ["Image"],
        [("offset", "Frame Offset", "float", 0.0, -30.0, 30.0)],
        "image",
        temporal="remap",
    ),
    "sh_pixel_trail": _n(
        "Temporal & Multi-pass", "Pixel Trail",
        [("Image", "image"), ("Decay", "float", "decay")], ["Image"],
        [("decay", "Trail Decay", "float", 0.9, 0.0, 0.99),
         ("thresh", "Threshold", "float", 0.3, 0.0, 1.0)],
        "image",
        temporal="trail",
    ),

    # ══════════════════════════════════════════════════════════════════════════
    # 9. Output & Utility (5 Nodes)
    # ══════════════════════════════════════════════════════════════════════════
    "fx_output": _n(
        "Output & Utility", "Final Output",
        [("Color", "color")], [],
        [],
        None,
    ),
    "sh_viewer": _n(
        "Output & Utility", "Viewer / Preview",
        [("Input", "color")], ["Pass-through"],
        [("active", "Active Preview", "bool", False)],
        "color",
    ),
    "sh_subgraph": _n(
        "Output & Utility", "Sub-Graph (Node Group)",
        [("In", "color"), ("Param", "float", "p0")], ["Out"],
        [("name", "Group Name", "text", "Group"),
         ("p0", "Param", "float", 1.0, -100.0, 100.0)],
        "color",
    ),
    "sh_custom_code": _n(
        "Output & Utility", "Custom Code Node",
        [("A", "color"), ("B", "float", "b"), ("UV", "vec2")], ["Out"],
        [("code", "GLSL Expr", "text", "A * b"),
         ("b", "B", "float", 1.0, -100.0, 100.0)],
        "color",
    ),
    "sh_reroute": _n(
        "Output & Utility", "Reroute / Frame",
        [("In", "color")], ["Out"],
        [("label", "Frame Label", "text", "")],
        "color",
    ),
}
