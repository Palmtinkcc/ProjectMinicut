"""FX Library Manager — Patch 50
Manage, organise, import and export custom effects.
Built-in effects are shown read-only; only custom effects can be edited/deleted.
"""
from ..shared.deps import *
from ..shared.widgets import *
from ..shared.ui import Btn
from .preview_widgets import pal
from ..render.effects import FX
from ..render.fxpack.custom import (
    CUSTOM_REGISTRY, CUSTOM_FX_DIR, delete_effect, export_effect,
    import_effect, load_all as reload_custom_fx,
    get_categories, save_categories, _mcfx_path,
)
import os, json, shutil, zipfile


class FxLibraryPanel(QWidget):
    """Side panel showing all effects with search, category filter, edit/delete for custom ones."""

    open_editor = Signal(str)   # emit effect id (without "custom:" prefix) to open in FxNodeEditor

    def __init__(self, app):
        super().__init__(); self.app = app
        self.setMinimumWidth(320)
        c = pal()
        self.setStyleSheet(
            "QWidget{background:%(card)s;color:%(text)s;font-size:13px;}"
            "QLineEdit,QComboBox{background:%(field)s;border:1px solid %(line)s;border-radius:8px;padding:6px 10px;}"
            "QListWidget{background:transparent;border:none;outline:none;}"
            "QListWidget::item{background:%(field)s;border-radius:8px;padding:10px;margin-bottom:6px;}"
            "QListWidget::item:selected{background:%(accent)s;color:#06121a;}" % c)
        root = QVBoxLayout(self); root.setContentsMargins(16, 16, 16, 16); root.setSpacing(10)

        title = QLabel("My effects"); title.setStyleSheet("font-size:18px;font-weight:700;"); root.addWidget(title)
        hint = QLabel("Make your own effect, or open one you already have."); hint.setStyleSheet("color:%s;" % c["dim"]); root.addWidget(hint)
        root.addWidget(Btn("Create a new effect", "plus", "accent", "Open the node editor", lambda: self.open_editor.emit(""), h=44))

        sf = QHBoxLayout(); sf.setSpacing(6)
        self.search = QLineEdit(); self.search.setPlaceholderText("Search…"); self.search.textChanged.connect(self._refresh)
        self.cat_filter = QComboBox(); self.cat_filter.currentTextChanged.connect(self._refresh)
        self.show_builtin = QCheckBox("Show built-in"); self.show_builtin.toggled.connect(self._refresh)
        sf.addWidget(self.search, 1); sf.addWidget(self.cat_filter); sf.addWidget(self.show_builtin)
        root.addLayout(sf)

        self.list_w = QListWidget(); self.list_w.itemDoubleClicked.connect(self._on_dbl_click); root.addWidget(self.list_w, 1)
        self.empty = QLabel("No effects here yet.\nPress “Create a new effect” to start."); self.empty.setAlignment(Qt.AlignCenter)
        self.empty.setStyleSheet("color:%s;" % c["dim"]); root.addWidget(self.empty, 1)

        # shown only while one of your own effects is picked
        act = QHBoxLayout(); act.setSpacing(6)
        self.edit_btn = Btn("Edit", None, "soft", "Open in the node editor", self._on_edit, h=32)
        self.exp_btn = Btn("Share as file", "share_file", "soft", "Save as a .mcfx file", self._on_export, h=32)
        self.del_btn = Btn("Delete", "delete", "danger", "Delete this effect", self._on_delete, h=32)
        for w in (self.edit_btn, self.exp_btn, self.del_btn): w.hide(); act.addWidget(w)
        root.addLayout(act)

        # rarely needed: one quiet row at the bottom
        more = QHBoxLayout(); more.setSpacing(6)
        for text, fn in (("Import file", self._on_import), ("Categories", self._on_manage_cats), ("Export category", self._on_export_category)):
            more.addWidget(Btn(text, None, "soft", text, fn, h=32))
        more.addStretch(); root.addLayout(more)

        self.list_w.currentItemChanged.connect(self._on_sel_changed)
        self.reload()

    # ── Data ───────────────────────────────────────────────────────────────
    def reload(self):
        reload_custom_fx()
        # Rebuild category filter
        cats = sorted(set(
            [FX[k].get("cat","") for k in FX] +
            [CUSTOM_REGISTRY[k]["meta"].get("category","Custom") for k in CUSTOM_REGISTRY if CUSTOM_REGISTRY[k]["fn"]]
        ))
        cur = self.cat_filter.currentText()
        self.cat_filter.blockSignals(True)
        self.cat_filter.clear(); self.cat_filter.addItem("All categories")
        for c in cats: self.cat_filter.addItem(c)
        idx = self.cat_filter.findText(cur)
        self.cat_filter.setCurrentIndex(max(0, idx))
        self.cat_filter.blockSignals(False)
        self._refresh()

    def _refresh(self):
        q = self.search.text().lower(); cat_f = self.cat_filter.currentText(); show_bi = self.show_builtin.isChecked()
        self.list_w.clear()

        # Built-in effects
        if show_bi:
            for eid, spec in FX.items():
                if eid.startswith("custom:"): continue
                cat = spec.get("cat","")
                if cat_f != "All categories" and cat != cat_f: continue
                if q and q not in spec.get("title","").lower() and q not in cat.lower(): continue
                item = QListWidgetItem("  %s" % spec.get("title", eid))
                item.setData(Qt.UserRole, ("builtin", eid))
                item.setForeground(QColor(pal()["dim"]))
                item.setToolTip("Built-in effect · %s" % cat)
                self.list_w.addItem(item)

        # Custom effects
        for eid, reg in CUSTOM_REGISTRY.items():
            meta = reg.get("meta", {}); err = reg.get("error")
            cat = meta.get("category", "Custom")
            if cat_f != "All categories" and cat != cat_f: continue
            name = meta.get("name", eid)
            if q and q not in name.lower() and q not in cat.lower(): continue
            icon = "⚠ " if err else "✦ "
            item = QListWidgetItem("  %s%s" % (icon, name))
            item.setData(Qt.UserRole, ("custom", meta.get("id", eid)))
            item.setForeground(QColor("#ff8060") if err else QColor(pal()["text"]))
            item.setToolTip(("ERROR: " + err) if err else "%s · %s" % (cat, meta.get("description","")))
            self.list_w.addItem(item)

        has = self.list_w.count() > 0
        self.list_w.setVisible(has); self.empty.setVisible(not has); self._on_sel_changed()

    def _current_entry(self):
        it = self.list_w.currentItem()
        return it.data(Qt.UserRole) if it else None

    def _on_sel_changed(self):
        e = self._current_entry()
        is_custom = e and e[0] == "custom"
        for w in (self.edit_btn, self.exp_btn, self.del_btn): w.setVisible(bool(is_custom))

    def _on_dbl_click(self, item):
        e = item.data(Qt.UserRole)
        if e and e[0] == "custom": self.open_editor.emit(e[1])

    def _on_edit(self):
        e = self._current_entry()
        if e and e[0] == "custom": self.open_editor.emit(e[1])

    def _on_delete(self):
        e = self._current_entry()
        if not e or e[0] != "custom": return
        eid = e[1]
        name = CUSTOM_REGISTRY.get("custom:"+eid, {}).get("meta",{}).get("name", eid)
        if QMessageBox.question(self, "Delete effect",
                                "Delete \"%s\"? This cannot be undone." % name,
                                QMessageBox.Yes | QMessageBox.No) != QMessageBox.Yes: return
        delete_effect(eid); self.reload()
        if hasattr(self.app, "on_changed"): self.app.on_changed()

    def _on_export(self):
        e = self._current_entry()
        if not e or e[0] != "custom": return
        eid = e[1]
        name = CUSTOM_REGISTRY.get("custom:"+eid, {}).get("meta",{}).get("name", eid)
        path, _ = QFileDialog.getSaveFileName(self, "Export effect", name+".mcfx", "MiniCut Effect (*.mcfx)")
        if path:
            try: export_effect(eid, path); QMessageBox.information(self,"Exported","Saved to "+path)
            except Exception as ex: QMessageBox.warning(self,"Export failed",str(ex))

    def _on_import(self):
        paths, _ = QFileDialog.getOpenFileNames(self, "Import effects", "", "MiniCut Effect (*.mcfx);;ZIP bundle (*.zip)")
        imported = []
        for p in paths:
            if p.endswith(".zip"):
                imported += self._import_zip(p)
            else:
                eid = import_effect(p)
                if eid: imported.append(eid)
        if imported:
            self.reload()
            if hasattr(self.app, "on_changed"): self.app.on_changed()
            QMessageBox.information(self, "Imported", "Imported %d effect(s)." % len(imported))
        else:
            QMessageBox.warning(self, "Import failed", "No valid effects found.")

    def _import_zip(self, path: str) -> list:
        imported = []
        import tempfile
        with zipfile.ZipFile(path) as z:
            with tempfile.TemporaryDirectory() as tmp:
                z.extractall(tmp)
                for fname in os.listdir(tmp):
                    if fname.endswith(".mcfx"):
                        eid = import_effect(os.path.join(tmp, fname))
                        if eid: imported.append(eid)
        return imported

    def _on_export_category(self):
        cats = sorted(set(CUSTOM_REGISTRY[k]["meta"].get("category","Custom")
                          for k in CUSTOM_REGISTRY if CUSTOM_REGISTRY[k]["fn"]))
        if not cats: QMessageBox.information(self,"No custom effects","No custom effects to export."); return
        cat, ok = QInputDialog.getItem(self, "Export category", "Select category to export as ZIP:", cats, 0, False)
        if not ok: return
        ids = [CUSTOM_REGISTRY[k]["meta"]["id"] for k in CUSTOM_REGISTRY
               if CUSTOM_REGISTRY[k]["fn"] and CUSTOM_REGISTRY[k]["meta"].get("category")==cat]
        if not ids: return
        safe = re.sub(r"[^a-z0-9_]","_", cat.lower())
        path, _ = QFileDialog.getSaveFileName(self,"Export category",safe+".zip","ZIP bundle (*.zip)")
        if not path: return
        try:
            with zipfile.ZipFile(path,"w",zipfile.ZIP_DEFLATED) as z:
                for eid in ids: z.write(_mcfx_path(eid), eid+".mcfx")
            QMessageBox.information(self,"Exported","%d effect(s) saved to %s"%(len(ids),path))
        except Exception as ex: QMessageBox.warning(self,"Export failed",str(ex))

    def _on_manage_cats(self):
        dlg = CategoryDialog(self)
        dlg.exec()
        self.reload()


class CategoryDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent); self.setWindowTitle("Manage Categories")
        self.setMinimumSize(320, 280)
        self.setStyleSheet("background:#0d1f1f;color:#d0fff6;")
        lay = QVBoxLayout(self); lay.setSpacing(8)
        lay.addWidget(QLabel("User-defined categories (built-in categories cannot be removed):"))
        self.lst = QListWidget()
        self.lst.setStyleSheet("QListWidget{background:#0a1a1a;border:1px solid #1a4040;}")
        for cat in get_categories(): self.lst.addItem(cat)
        lay.addWidget(self.lst, 1)
        row = QHBoxLayout(); self.new_edit = QLineEdit(); self.new_edit.setPlaceholderText("New category name…")
        self.new_edit.setStyleSheet("QLineEdit{background:#112828;color:#d0fff6;border:1px solid #1a4040;border-radius:3px;padding:3px 6px;}")
        add_btn = QPushButton("Add")
        add_btn.setStyleSheet("QPushButton{background:#006655;color:#d0fff6;border:none;border-radius:4px;padding:4px 12px;}")
        add_btn.clicked.connect(self._add)
        del_btn = QPushButton("Remove selected")
        del_btn.setStyleSheet("QPushButton{background:#3a0d0d;color:#ff8060;border:1px solid #5a1a1a;border-radius:4px;padding:4px 10px;}")
        del_btn.clicked.connect(self._remove)
        row.addWidget(self.new_edit,1); row.addWidget(add_btn); row.addWidget(del_btn)
        lay.addLayout(row)
        ok = QPushButton("Done")
        ok.setStyleSheet("QPushButton{background:#004a40;color:#80ffe8;border:1px solid #1a4040;border-radius:4px;padding:5px 16px;}")
        ok.clicked.connect(self.accept); lay.addWidget(ok, 0, Qt.AlignRight)

    def _add(self):
        name = self.new_edit.text().strip()
        if name and not self.lst.findItems(name, Qt.MatchExactly):
            self.lst.addItem(name); self.new_edit.clear(); self._save()

    def _remove(self):
        r = self.lst.currentRow()
        if r >= 0: self.lst.takeItem(r); self._save()

    def _save(self):
        save_categories([self.lst.item(i).text() for i in range(self.lst.count())])
