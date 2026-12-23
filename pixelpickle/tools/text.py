"""Text tool."""
from PySide6.QtCore import QRect, QRectF, Qt
from PySide6.QtGui import QColor, QPainterPath
from PySide6.QtWidgets import QFontComboBox, QLabel

from ..document import Layer, new_image
from ..textlayer import qfont
from .base import LB, Tool, check, combo, draw_dashed, spin


class TextTool(Tool):
    snaps = True  # align points to grid and guides (when enabled)
    context_menu = True
    cid, glyph = 0xd0f0, "A"
    tip = ("Klik om tekst te maken, of klik op bestaande tekst om die te bewerken. "
           "Vulling: achtergrondkleur, rand: voorgrondkleur")
    cursor = Qt.CursorShape.IBeamCursor
    edits_pixels = False  # works with text layers itself

    def __init__(self, main):
        super().__init__(main)
        self.dlg = None
        self.layer = None

    def options(self):
        m = self.main
        f = QFontComboBox()
        f.setCurrentFont(qfont(m.opts["font"]))
        f.currentFontChanged.connect(lambda font: (m.opts.__setitem__("font", font.family()), self.refresh()))
        out = [QLabel("Lettertype:"), f]
        for part in (spin(m, "font_size", "Grootte:", 1, 2000), combo(m, "text_units", "Eenheden:", ["Punten", "Pixels"]),
                     check(m, "bold", "Vet"), check(m, "italic", "Cursief"), check(m, "underline", "Onderstreept"),
                     combo(m, "text_align", "Uitlijning:", ["Links", "Midden", "Rechts"]),
                     spin(m, "text_stroke", "Lijnbreedte:", 0, 100), spin(m, "leading", "Regelafstand:", -100, 300),
                     spin(m, "tracking", "Spatiëring:", -50, 200), check(m, "antialias", "Anti-alias")):
            for w in part:
                for sig in ("valueChanged", "toggled", "currentIndexChanged"):
                    if hasattr(w, sig):
                        getattr(w, sig).connect(lambda *_: self.refresh())
                        break
            out += part
        return out

    def hit(self, d, pt):
        """Topmost visible text layer under the mouse (the active layer takes precedence)."""
        from ..textlayer import bounds
        cands = [d.layer()] + list(reversed(d.layers))
        for l in cands:
            if l.text is not None and l.visible:
                r = bounds(l.text, d.px_per_pt).adjusted(-4, -4, 4, 4)
                if r.contains(pt):
                    return l
        return None

    def hover_cursor(self, cv, pt):
        return Qt.CursorShape.IBeamCursor

    def _load_opts(self, t):
        o = self.o
        first = t if ("family" in t or not t.get("runs")) else t["runs"][0][0]  # own text: base is in t
        o["font"] = first.get("family", o["font"])
        o["font_size"] = max(1, round(first.get("size", o["font_size"])))
        o["text_units"] = 0 if first.get("units", "pt") == "pt" else 1
        o["bold"] = first.get("bold", first.get("weight", 400) >= 600)
        o["italic"] = first.get("italic", False)
        o["underline"] = first.get("underline", False)
        o["text_align"] = t.get("align", 0)
        o["text_stroke"] = int(round(t.get("stroke_width", 1))) if t.get("stroke") or (t.get("runs") and t["runs"][0][1]) else 0
        o["leading"] = int(t.get("leading", 0))
        o["tracking"] = int(first.get("tracking", 0))
        o["antialias"] = t.get("antialias", True)
        fill = t.get("fill") if ("fill" in t or not t.get("runs")) else t["runs"][0][2]
        stroke = t.get("stroke") if ("stroke" in t or not t.get("runs")) else t["runs"][0][1]
        if fill is not None:
            self.main.bg = QColor(*fill)
        if stroke is not None:
            self.main.fg = QColor(*stroke)
        self.main.bg_none = fill is None
        self.main.fg_none = False  # no outline = line width 0 in the option bar
        from ..textlayer import mat_dict
        if t.get("mat_fg") and (t.get("fill_mat") or t.get("stroke_mat")):
            self.main.fg, self.main.bg = QColor(*t["mat_fg"]), QColor(*t["mat_bg"])
        self.main.fg_mat = mat_dict(t.get("stroke_mat"))
        self.main.bg_mat = mat_dict(t.get("fill_mat"))
        self.main.materials.refresh()

    def press(self, cv, pt, ev):
        if ev.button() != LB or self.dlg is not None:
            return
        from ..dialogs import TextEntryDialog
        from ..textlayer import copy_text, new_text
        d = cv.doc
        self.cv = cv
        target = self.hit(d, pt)
        if target is not None:  # edit existing text
            d.active = d.layers.index(target)
            self.layer, self.new = target, False
            self.orig = copy_text(target.text)
            self._load_opts(target.text)
            self.main.select_tool(self)  # option bar with the values of this text
            d.push_undo("Tekst bewerken")
            text = target.text["text"]
            self.anchor = (target.text["x"], target.text["y"])
        else:
            self.anchor = (pt.x(), pt.y())
            layer = Layer("Tekst", new_image(d.w, d.h))
            layer.text = new_text("", pt.x(), pt.y(), self.o, self.main.fg, self.main.bg,
                                  self.main.fg_none, self.main.bg_none, self.main.material(True), self.main.material(False))
            d.add_layer(layer, label="Tekst")
            self.layer, self.new = layer, True
            self.orig = None
        self.step = d.undo_stack[-1][1]
        if self.new:
            remember = self.main.settings.value("remember_text") == "true"
            text = self.main.settings.value("last_text", "") if remember else ""
        d.structureChanged.emit()
        self.dlg = TextEntryDialog(self.main, text, None if self.new else self.orig)
        self.dlg.textChanged.connect(self.refresh)
        self.dlg.finished.connect(self._done)
        self.dlg.show()
        self.refresh()

    def _find_layer(self):
        """The text layer as it is in the image now (undo replaces the layer objects), or None when it is gone."""
        found = next((l for l in self.cv.doc.layers if self.layer is not None and l.uid == self.layer.uid), None)
        self.layer = found or self.layer
        return found

    def refresh(self):
        if self.dlg is None or self.layer is None:
            return
        from ..textlayer import new_text
        d = self.cv.doc
        self._find_layer()
        old = self.layer.text
        t = new_text(self.dlg.text(), self.anchor[0], self.anchor[1], self.o, self.main.fg, self.main.bg,
                     self.main.fg_none, self.main.bg_none, self.main.material(True), self.main.material(False))
        if old is not None:
            t["matrix"] = old.get("matrix", t["matrix"])
            for k in ("on_path", "path_offset"):  # text on a path stays on the path
                if k in old:
                    t[k] = old[k]
        self.dlg.set_base(t)
        runs = self.dlg.runs(t)  # words with their own formatting
        if runs:
            t["runs"] = runs
        self.layer.text = t
        d.render_text(self.layer)
        d.changed.emit(QRect())
        self.cv.update()

    def overlay(self, cv, p):
        if self.dlg is None or self.layer is None or self.layer.text is None:
            return
        from ..textlayer import bounds
        r = bounds(self.layer.text, cv.doc.px_per_pt)
        if r.isNull():
            return
        path = QPainterPath()
        path.addRect(QRectF(cv.to_widget(r.topLeft()), cv.to_widget(r.bottomRight())))
        draw_dashed(p, path)

    def deactivate(self):
        if self.dlg is not None:
            self.dlg.accept()

    def _done(self, result):
        d = self.cv.doc
        text = self.dlg.text()
        self.main.settings.setValue("remember_text", "true" if self.dlg.remember() else "false")
        if self.dlg.remember():
            self.main.settings.setValue("last_text", text)
        self.dlg = None
        present = self._find_layer() is not None
        layer, self.layer = self.layer, None
        own_step = bool(d.undo_stack) and d.undo_stack[-1][1] is self.step  # nothing else happened meanwhile
        self.step = None
        if result and text.strip():
            if not present:  # removed or undone meanwhile
                d.add_layer(layer, label="Tekst")
            layer.name = text.strip().split("\n")[0][:30]
            d.structureChanged.emit()
        elif not present:
            pass
        elif self.new and own_step:  # nothing entered: remove the new layer again
            d.undo()
            d.redo_stack.clear()
            d.historyChanged.emit()
        elif self.new and len(d.layers) > 1:  # keep the other changes: only take out the layer
            d.push_undo("Tekst")
            keep = d.layer()
            d.layers.remove(layer)
            d.active = d.layers.index(keep) if keep in d.layers else min(d.active, len(d.layers) - 1)
            d.structureChanged.emit()
            d.changed.emit(QRect())
        elif self.orig is not None:  # editing cancelled: restore old text
            layer.text = self.orig
            d.render_text(layer)
            if own_step:
                d.drop_last_undo()
            d.changed.emit(QRect())
            d.structureChanged.emit()
        self.cv.update()
