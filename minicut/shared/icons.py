"""Icons: Google Material Icons Round font bundled from the user's Material Icons archive.

All icons in the application are rendered directly from the local MaterialIconsRound-Regular.otf
font in minicut/fonts/ (extracted from Material_Icons*.zip), with zero external Feather/SVG fallbacks.
"""
from .deps import *

FONT_FILE = "MaterialIconsRound-Regular.otf"

try:
    from PySide6.QtGui import QFontDatabase
    HAS_SVG = True
except Exception:
    HAS_SVG = False


def _project_root():
    here = os.path.dirname(os.path.abspath(__file__))
    for _ in range(5):
        if os.path.isfile(os.path.join(here, "file.py")): return here
        here = os.path.dirname(here)
    return os.getcwd()


def _fonts_dir():
    return os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "fonts")


FONT_DIR = _fonts_dir()
FONT_PATH = os.path.join(FONT_DIR, FONT_FILE)


# ---- Material Icons codepoints verified in MaterialIconsRound-Regular.otf ----
GLYPHS = {
    'accessibility_new': 0xe92c,
    'account_tree': 0xe97a,
    'add': 0xe145,
    'add_circle': 0xe147,
    'add_photo_alternate': 0xe43e,
    'ads_click': 0xe762,
    'align_horizontal_center': 0xe00f,
    'animation': 0xe71c,
    'arrow_back': 0xe5c4,
    'aspect_ratio': 0xe85b,
    'audiotrack': 0xe3a1,
    'auto_awesome': 0xe65f,
    'auto_awesome_motion': 0xe661,
    'auto_fix_high': 0xe663,
    'auto_fix_normal': 0xe664,
    'backspace': 0xe14a,
    'balance': 0xeaf6,
    'blur_on': 0xe3a5,
    'bolt': 0xea0b,
    'bookmark': 0xe866,
    'brightness_6': 0xe3ab,
    'brush': 0xe3ae,
    'cable': 0xefe6,
    'call_split': 0xe0b6,
    'cancel': 0xe5c9,
    'center_focus_strong': 0xe3b4,
    'change_history': 0xe86b,
    'check': 0xe5ca,
    'check_circle': 0xe86c,
    'chevron_left': 0xe5cb,
    'chevron_right': 0xe5cc,
    'circle': 0xef4a,
    'close': 0xe5cd,
    'close_fullscreen': 0xf1cf,
    'closed_caption': 0xe01c,
    'content_copy': 0xe14d,
    'content_cut': 0xe14e,
    'content_paste': 0xe14f,
    'contrast': 0xeb37,
    'control_point_duplicate': 0xe3bb,
    'create_new_folder': 0xe2cc,
    'crop_16_9': 0xe3bc,
    'crop_free': 0xe3c2,
    'crop_square': 0xe3c6,
    'delete': 0xe872,
    'delete_outline': 0xe92e,
    'delete_sweep': 0xe16c,
    'developer_board': 0xe30d,
    'diamond': 0xead5,
    'done': 0xe876,
    'done_all': 0xe877,
    'download_done': 0xf091,
    'downloading': 0xf001,
    'drag_indicator': 0xe945,
    'drive_file_move': 0xe675,
    'edit': 0xe3c9,
    'expand_less': 0xe5ce,
    'expand_more': 0xe5cf,
    'fast_forward': 0xe01f,
    'fiber_manual_record': 0xe061,
    'file_download': 0xe2c4,
    'file_upload': 0xe2c6,
    'filter_center_focus': 0xe3dc,
    'find_replace': 0xe881,
    'first_page': 0xe5dc,
    'fit_screen': 0xea10,
    'fitness_center': 0xeb43,
    'flag': 0xe153,
    'flip': 0xe3e8,
    'flip_camera_android': 0xea37,
    'folder': 0xe2c7,
    'folder_open': 0xe2c8,
    'folder_special': 0xe617,
    'format_bold': 0xe238,
    'format_color_fill': 0xe23a,
    'format_paint': 0xe243,
    'fullscreen': 0xe5d0,
    'fullscreen_exit': 0xe5d1,
    'gif': 0xe908,
    'gps_fixed': 0xe1b3,
    'gradient': 0xe3e9,
    'graphic_eq': 0xe1b8,
    'grid_4x4': 0xf016,
    'grid_view': 0xe9b0,
    'group_work': 0xe886,
    'healing': 0xe3f3,
    'help_outline': 0xe8fd,
    'high_quality': 0xe024,
    'home': 0xe88a,
    'horizontal_rule': 0xf108,
    'hourglass_empty': 0xe88b,
    'hub': 0xe9f4,
    'image': 0xe3f4,
    'info': 0xe88e,
    'ios_share': 0xe6b8,
    'keyboard': 0xe312,
    'keyboard_arrow_down': 0xe313,
    'keyboard_arrow_left': 0xe314,
    'keyboard_arrow_right': 0xe315,
    'keyboard_arrow_up': 0xe316,
    'last_page': 0xe5dd,
    'layers': 0xe53b,
    'library_add': 0xe02e,
    'library_add_check': 0xe9b7,
    'library_music': 0xe030,
    'linear_scale': 0xe260,
    'link': 0xe157,
    'link_off': 0xe16f,
    'lock': 0xe897,
    'lock_clock': 0xef57,
    'lock_open': 0xe898,
    'loop': 0xe028,
    'memory': 0xe322,
    'merge_type': 0xe252,
    'mic': 0xe029,
    'monitor': 0xef5b,
    'more_horiz': 0xe5d3,
    'more_vert': 0xe5d4,
    'move_down': 0xeb61,
    'movie': 0xe02c,
    'music_note': 0xe405,
    'music_video': 0xe063,
    'opacity': 0xe91c,
    'open_in_full': 0xf1ce,
    'open_with': 0xe89f,
    'palette': 0xe40a,
    'pan_tool': 0xe925,
    'panorama_fish_eye': 0xe40c,
    'pause': 0xe034,
    'photo_library': 0xe413,
    'play_arrow': 0xe037,
    'play_circle': 0xe1c4,
    'playlist_add': 0xe03b,
    'queue': 0xe03c,
    'redo': 0xe15a,
    'refresh': 0xe5d5,
    'remove': 0xe15b,
    'restart_alt': 0xf053,
    'rocket_launch': 0xeb9b,
    'rotate_right': 0xe41a,
    'save': 0xe161,
    'schedule': 0xe8b5,
    'search': 0xe8b6,
    'select_all': 0xe162,
    'settings': 0xe8b8,
    'share': 0xe80d,
    'show_chart': 0xe6e1,
    'skip_next': 0xe044,
    'skip_previous': 0xe045,
    'slow_motion_video': 0xe068,
    'speed': 0xe9e4,
    'splitscreen': 0xf06d,
    'stop': 0xe047,
    'stop_circle': 0xef71,
    'storage': 0xe1db,
    'subtitles': 0xe048,
    'swap_vert': 0xe8d5,
    'task_alt': 0xe2e6,
    'text_fields': 0xe262,
    'timeline': 0xe922,
    'title': 0xe264,
    'tune': 0xe429,
    'undo': 0xe166,
    'vertical_align_center': 0xe259,
    'vertical_split': 0xe949,
    'videocam': 0xe04b,
    'vignette': 0xe435,
    'visibility': 0xe8f4,
    'visibility_off': 0xe8f5,
    'voice_over_off': 0xe94a,
    'volume_off': 0xe04f,
    'volume_up': 0xe050,
    'waves': 0xe176,
    'workspaces': 0xe1a0,
    'zoom_in': 0xe8ff,
    'zoom_out': 0xe900,
    'zoom_out_map': 0xe56b,
}


ICON_ALIASES = {
    "undo": "undo",
    "redo": "redo",
    "split": "content_cut",
    "cut": "content_cut",
    "trim_left": "first_page",
    "trim_right": "last_page",
    "duplicate": "control_point_duplicate",
    "copy": "content_copy",
    "paste": "content_paste",
    "delete": "delete",
    "delete_sweep": "delete_sweep",
    "clear": "backspace",
    "clear_all": "delete_sweep",
    "play": "play_arrow",
    "pause": "pause",
    "previous": "skip_previous",
    "next": "skip_next",
    "stop": "stop",
    "record": "fiber_manual_record",
    "mic": "mic",
    "folder": "folder",
    "folder_open": "folder_open",
    "new_folder": "create_new_folder",
    "refresh": "refresh",
    "import": "library_add",
    "plus": "add",
    "minus": "remove",
    "text": "title",
    "keyframe": "diamond",
    "keys": "animation",
    "curve": "show_chart",
    "all_segments": "linear_scale",
    "all_keys": "done_all",
    "zoom_fit": "fit_screen",
    "zoom_in": "zoom_in",
    "zoom_out": "zoom_out",
    "save": "save",
    "export": "file_upload",
    "settings": "settings",
    "video": "movie",
    "image": "image",
    "audio": "music_note",
    "gif": "gif",
    "search": "search",
    "close": "close",
    "add_audio": "library_music",
    "magnet": "align_horizontal_center",
    "snap": "align_horizontal_center",
    "group": "workspaces",
    "ungroup": "link_off",
    "group_modify": "library_add_check",
    "compound": "auto_awesome_motion",
    "extract": "graphic_eq",
    "replace": "find_replace",
    "mask": "vignette",
    "home": "home",
    "check": "check",
    "keyboard": "keyboard",
    "angle_left": "chevron_left",
    "angle_right": "chevron_right",
    "angle-up": "expand_less",
    "angle-down": "expand_more",
    "chevron_down": "expand_more",
    "nodes": "hub",
    "project": "movie",
    "project_info": "info",
    "hide": "visibility_off",
    "show": "visibility",
    "mute": "volume_off",
    "sound": "volume_up",
    "volume": "volume_up",
    "lock": "lock",
    "unlock": "lock_open",
    "effects": "auto_awesome",
    "adjust": "tune",
    "basic": "tune",
    "move": "open_with",
    "scale": "zoom_out_map",
    "rotate": "rotate_right",
    "opacity": "opacity",
    "flip": "flip",
    "reset": "restart_alt",
    "origin": "gps_fixed",
    "fit": "crop_free",
    "fill": "aspect_ratio",
    "center": "filter_center_focus",
    "cancel": "cancel",
    "done": "task_alt",
    "tasks": "downloading",
    "link": "link",
    "unlink": "link_off",
    "more": "more_horiz",
    "up": "keyboard_arrow_up",
    "down": "keyboard_arrow_down",
    "left": "keyboard_arrow_left",
    "right": "keyboard_arrow_right",
    "info": "info",
    "help": "help_outline",
    "expand": "open_in_full",
    "collapse": "close_fullscreen",
    "wait": "hourglass_empty",
    "track_add": "playlist_add",
    "all": "select_all",
    "select_all": "select_all",
    "inspector": "tune",
    "timeline": "timeline",
    "browse": "grid_view",
    "quarter": "grid_view",
    "back": "arrow_back",
    "share_file": "share",
    "rename": "edit",
    "edit": "edit",
    "style": "format_paint",
    "brush": "brush",
    "add_photo": "add_photo_alternate",
    "subtitle": "subtitles",
    "subtitle_style": "closed_caption",
    "dead_air": "voice_over_off",
    "beat_lock": "lock_clock",
    "quality": "high_quality",
    "fps": "slow_motion_video",
    "auto_weight": "fitness_center",
    "rest_pose": "accessibility_new",
    "smooth": "waves",
    "mesh": "grid_4x4",
    "fill_gaps": "healing",
    "auto_connect": "cable",
    "normalize": "balance",
    "assign": "ads_click",
    "to_children": "move_down",
    "organise": "drive_file_move",
    "colors": "palette",
    "optimize": "rocket_launch",
    "gfx_api": "developer_board",
    "storage": "storage",
    "gpu": "memory",
    "monitor": "monitor",
    "close_loop": "loop",
    "merge": "merge_type",
}


_ICON_CACHE = {}
_STATE = {"family": None, "tried": False}


def icon_family():
    """Name of the loaded Material Icons font from minicut/fonts/."""
    if _STATE["tried"]:
        return _STATE["family"]
    _STATE["tried"] = True
    try:
        if os.path.isfile(FONT_PATH):
            fid = QFontDatabase.addApplicationFont(FONT_PATH)
            fams = QFontDatabase.applicationFontFamilies(fid) if fid >= 0 else []
            if fams:
                _STATE["family"] = fams[0]
    except Exception as ex:
        print("[icons] could not load the icon font:", ex)
    return _STATE["family"]


def glyph_of(name):
    """The character (code point) of an icon name, or None."""
    mat = ICON_ALIASES.get(name, name)
    cp = GLYPHS.get(mat)
    return chr(cp) if cp else None


def glyph_font(px):
    f = QFont(icon_family() or "Material Icons Round")
    f.setPixelSize(int(px))
    f.setStyleStrategy(QFont.PreferAntialias)
    return f


def svg_pixmap(name, color="#ffffff", size=24, dpr=1.0):
    """The icon `name` as a square pixmap in `color`, rendered strictly from the bundled Material Icons font."""
    px = max(1, int(round(size * dpr)))
    pm = QPixmap(px, px)
    pm.fill(Qt.transparent)
    fam = icon_family()
    ch = glyph_of(name)
    if not fam or not ch:
        return pm
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.TextAntialiasing)
    p.setFont(glyph_font(px))
    p.setPen(QColor(color))
    p.drawText(QRectF(0, 0, px, px), Qt.AlignCenter, ch)
    p.end()
    pm.setDevicePixelRatio(dpr)
    return pm


def svg_icon(name, color="#dfe3ea", on="#22d3ee", off="#5d6476"):
    """QIcon: normal = color, checked = cyan, disabled = grey."""
    key = (name, color, on, off)
    if key in _ICON_CACHE:
        return _ICON_CACHE[key]
    ic = QIcon()
    for px in (16, 20, 24, 32, 48, 64):
        ic.addPixmap(svg_pixmap(name, color, px), QIcon.Normal, QIcon.Off)
        ic.addPixmap(svg_pixmap(name, on, px), QIcon.Normal, QIcon.On)
        ic.addPixmap(svg_pixmap(name, off, px), QIcon.Disabled, QIcon.Off)
    _ICON_CACHE[key] = ic
    return ic


def app_icon(name, color=None):
    """Icon used everywhere in the app."""
    return svg_icon(name, color) if color else svg_icon(name)


def icon_label(name, color="#9aa4b8", size=16):
    """A small QLabel that shows one icon."""
    l = QLabel()
    l.setPixmap(svg_pixmap(name, color, size))
    l.setFixedSize(size + 2, size + 2)
    l.setAlignment(Qt.AlignCenter)
    return l


def set_play_icon(btn, playing):
    if hasattr(btn, "setIconName"):
        btn.setIconName("pause" if playing else "play")
        return
    btn.setText("")
    btn.setIcon(app_icon("pause" if playing else "play"))
