"""The effect's card exactly as the program draws it (it calls the program's own card builder), plus a drag handle per control."""
from ..shared.deps import *
from ..shared.ui import *
from ..render.effects import FX
from .effects_panel import EffectsPanel
from .fx_layout import arrange
from .fx_tiles import TileArea
from . import fx_controls

_TEMP = "custom:__card_preview__"


def default_rows(params):
    """The rows the program uses when nothing was arranged (angles that follow each other share one row)."""
    rows = []
    for item in fx_controls.plan(_TEMP, params):
        if item[0] == "std": rows.append([item[1][0]])
        else: rows.append([p[0] for cell in item[2] for p in fx_controls.cell_params(cell)])
    return rows


class _Host:
    """What EffectsPanel._card needs from its panel. Changes go to `changed`; the clip buttons do nothing here."""
    _card = EffectsPanel.__dict__["_card"]
    _curve_row = EffectsPanel.__dict__["_curve_row"]
    _color_changed = EffectsPanel.__dict__["_color_changed"]
    _track_of = staticmethod(EffectsPanel._track_of)

    def __init__(self, app, pixmap, changed, grip, rows):
        self.app, self.pixmap, self.changed, self.grip, self.ui = app, pixmap, changed, grip, rows
        self.cards, self._area_id, self.loading, self.cells = {}, None, False, {}

    def wrap_cell(self, key, column):
        tile = QFrame(); tile.setObjectName("FxTile")
        tile.setStyleSheet("QFrame#FxTile{background:rgba(255,255,255,10);border:1px solid rgba(255,255,255,22);border-radius:8px;}")
        box = QVBoxLayout(tile); box.setContentsMargins(8, 2, 8, 6); box.setSpacing(2)
        box.addWidget(self.grip(key)); box.addLayout(column, 1); self.cells[key] = tile

    def place_tiles(self, v):
        rows = arrange(list(self.cells), self.ui); self.ui = rows
        self.area = TileArea(self.cells, rows); v.addWidget(self.area)

    def _thumb_pm(self, e): return self.pixmap
    def _dev_tag(self, e): return ""
    def _edit(self, eid, key, val): self.changed(key, val)
    def _toggle(self, *a): pass
    def _move(self, *a): pass
    def _delete(self, *a): pass
    def _key_all_one(self, *a): pass
    def _set_spill(self, *a): pass
    def _toggle_param_key(self, *a): pass
    def _edit_area(self, *a): pass


class _App:
    t = 0.0
    def sel_clip(self): return None


def build(title, help_text, specs, values, rows, pixmap, changed, grip, graph=None, image=None, proj=None):
    """-> (card widget, host). host.cells: {key: widget}; host.cards["preview"]["set"]: {key: (setter, default)}."""
    params = [tuple(s) for s in specs]
    rows = arrange([p[0] for p in params], rows or default_rows(params))
    host = _Host(_App(), pixmap, changed, grip, rows)
    host.graph, host.area_image, host.app.proj = graph or {}, image, proj
    FX[_TEMP] = {"title": title, "params": params, "area": False, "help": help_text}
    try: card = host._card({"id": "preview", "type": _TEMP, "p": dict(values), "on": True, "keys": {}}, 0, 1)
    finally: FX.pop(_TEMP, None)
    return card, host
