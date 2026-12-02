"""Selection tools: Selection, Freehand Selection and Magic Wand."""
import math

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath, QPolygonF
from PySide6.QtWidgets import QApplication

from .. import imageops as ops
from .base import CTRL, LB, RB, SHIFT, Tool, check, combo, draw_dashed, ipt, sel_mode_from, spin
from .move import LayerMover


def commit_shape(d, path, mode, feather, antialias, label="Selectie"):
    m = QImage(d.w, d.h, QImage.Format.Format_Alpha8)
    m.fill(QColor(0, 0, 0, 0))
    p = QPainter(m)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, antialias)
    p.fillPath(path, QColor(0, 0, 0, 255))
    p.end()
    d.push_undo(label)
    d.combine_selection(m, mode, feather)


class SelectionBase(Tool):
    context_menu = True
    edits_pixels = False
    """Gemeenschappelijk: binnen een bestaande selectie slepen verplaatst de pixels,
    rechts slepen verplaatst alleen het kader."""
    MODES = ["Vervangen", "Toevoegen", "Verwijderen"]

    def __init__(self, main):
        super().__init__(main)
        self.mover = None

    def common_options(self):
        return (combo(self.main, "sel_mode", "Modus:", self.MODES)
                + spin(self.main, "feather", "Doezelen:", 0, 200)
                + check(self.main, "antialias", "Anti-alias"))

    def _replace_mode(self, mods):
        """Only in the "Vervangen" (Replace) mode (without Shift/Ctrl) does dragging inside the selection move the
        pixels; with "Toevoegen" (Add) and "Verwijderen" (Remove) a click inside the selection simply starts
        a new shape."""
        return not mods & (SHIFT | CTRL) and self.o.get("sel_mode", 0) == 0

    def right_click(self, cv, pt):
        """With a selection tool, a right-click clears the selection."""
        if cv.doc.sel is None:
            return False
        self.main.run_command(0x80e2)  # "Niets selecteren" (Select None)
        return True

    def try_move(self, cv, pt, ev):
        d = cv.doc
        x, y = ipt(pt)
        if (d.sel is not None and self._replace_mode(ev.modifiers()) and d.rect().contains(x, y)
                and d.sel.pixelColor(x, y).alpha() > 127):
            if ev.button() != RB and not self.main.ensure_raster():
                return True
            self.mover = LayerMover(cv, pt, "marquee" if ev.button() == RB else "pixels")
            return True
        return False

    def hover_cursor(self, cv, pt):
        d = cv.doc
        x, y = ipt(pt)
        if (d.sel is not None and d.rect().contains(x, y) and d.sel.pixelColor(x, y).alpha() > 127
                and not getattr(self, "pts", None)):
            if self._replace_mode(QApplication.keyboardModifiers()):
                return Qt.CursorShape.SizeAllCursor
        return None

    def move_drag(self, cv, pt, ev):
        if self.mover:
            self.mover.move(pt)
            return True
        return False

    def end_drag(self):
        if self.mover:
            self.mover.finish()
            self.mover = None
            return True
        return False


class SelectTool(SelectionBase):
    snaps = True  # align points to grid and guides (when enabled)
    cid, glyph = 0xd021, "⬚"
    tip = "Sleep om te selecteren. Shift: toevoegen, Ctrl: verwijderen. Sleep binnen de selectie om te verplaatsen"
    SHAPES = ["Rechthoek", "Vierkant", "Afgeronde rechthoek", "Afgerond vierkant", "Ovaal", "Cirkel",
              "Driehoek", "Ster 1", "Ster 2", "Pijl rechts"]

    def __init__(self, main):
        super().__init__(main)
        self.a = self.b = None

    def options(self):
        return combo(self.main, "sel_shape", "Selectietype:", self.SHAPES) + self.common_options()

    def press(self, cv, pt, ev):
        if self.try_move(cv, pt, ev) or ev.button() != LB:
            return
        self.a = self.b = pt
        self.zoom = cv.zoom
        self.mode = sel_mode_from(ev, self.o["sel_mode"])

    def move(self, cv, pt, ev):
        if self.move_drag(cv, pt, ev):
            return
        if self.a is not None and ev.buttons() & LB:
            self.b = pt
            cv.update()

    def _grid(self):
        """Start and end point on the nearest pixel boundary, but at least one pixel wide and high: this way
        dragging within a single pixel column or row selects exactly that column or row, with sharp edges."""
        a, b = self.a, self.b

        def span(p, q):
            lo, hi = min(p, q), max(p, q)
            x0, x1 = round(lo), round(hi)
            if x1 <= x0:  # too narrow to round: the pixel under the start
                x0 = math.floor(lo)
                x1 = x0 + 1
            return x0, x1
        x0, x1 = span(a.x(), b.x())
        y0, y1 = span(a.y(), b.y())
        return QPointF(x0, y0), QPointF(x1, y1)

    def path(self):
        a, b = self._grid()
        return shape_path(self.o["sel_shape"], a, b, square_types=(1, 3, 5))

    def release(self, cv, pt, ev):
        if self.end_drag() or self.a is None:
            return
        d = cv.doc
        moved = math.hypot(self.b.x() - self.a.x(), self.b.y() - self.a.y()) * getattr(self, "zoom", 1.0)
        if moved < 3:  # a click without dragging: clear the selection
            if self.mode == "replace" and d.sel is not None:
                d.push_undo("Niets selecteren")
                d.set_selection(None)
        else:
            commit_shape(d, self.path(), self.mode, self.o["feather"], self.o["antialias"])
        self.a = None
        cv.update()

    def overlay(self, cv, p):
        if self.a is not None:
            p.setTransform(cv.transform())
            draw_dashed(p, self.path())
            p.resetTransform()

    def key(self, cv, ev):
        if ev.key() == Qt.Key.Key_Escape and self.a is not None:
            self.a = None
            cv.update()
            return True
        return False


def star_path(cx, cy, rx, ry, points, inner, rot=-math.pi / 2):
    path = QPainterPath()
    n = points * 2
    for i in range(n):
        r = 1.0 if i % 2 == 0 else inner
        ang = rot + i * math.pi / points
        q = QPointF(cx + math.cos(ang) * rx * r, cy + math.sin(ang) * ry * r)
        path.moveTo(q) if i == 0 else path.lineTo(q)
    path.closeSubpath()
    return path


def shape_path(kind, a, b, square_types=()):
    if kind in square_types:
        s = max(abs(b.x() - a.x()), abs(b.y() - a.y()))
        b = QPointF(a.x() + math.copysign(s, b.x() - a.x()), a.y() + math.copysign(s, b.y() - a.y()))
    r = QRectF(a, b).normalized()
    path = QPainterPath()
    cx, cy = r.center().x(), r.center().y()
    if kind in (0, 1):
        path.addRect(QRectF(QPointF(round(r.left()), round(r.top())), QPointF(round(r.right()), round(r.bottom()))))
    elif kind in (2, 3):
        rad = min(r.width(), r.height()) * 0.2
        path.addRoundedRect(r, rad, rad)
    elif kind in (4, 5):
        path.addEllipse(r)
    elif kind == 6:
        path.addPolygon(QPolygonF([QPointF(cx, r.top()), r.bottomRight(), r.bottomLeft()]))
        path.closeSubpath()
    elif kind == 7:
        path = star_path(cx, cy, r.width() / 2, r.height() / 2, 5, 0.4)
    elif kind == 8:
        path = star_path(cx, cy, r.width() / 2, r.height() / 2, 8, 0.6)
    else:
        w, h = r.width(), r.height()
        pts = [(0, .3), (.6, .3), (.6, 0), (1, .5), (.6, 1), (.6, .7), (0, .7)]
        path.addPolygon(QPolygonF([QPointF(r.left() + x * w, r.top() + y * h) for x, y in pts]))
        path.closeSubpath()
    return path


class LassoTool(SelectionBase):
    snaps = True  # align points to grid and guides (when enabled)
    cid, glyph = 0xd022, "➰"
    TYPES = ["Uit de vrije hand", "Punt tot punt", "Slimme rand", "Rand zoeken"]
    TIPS = ["Klik en teken om te selecteren.",
            "Klik punten aan; dubbelklik of rechtsklik om te sluiten.",
            "Klik punten rond een object; de lijn volgt de sterkste rand binnen het bereik. Dubbelklik of rechtsklik om te sluiten.",
            "Klik punten rond een object; de lijn zoekt de rand op. Dubbelklik of rechtsklik om te sluiten."]

    @property
    def autoscroll(self):
        # with point to point (and smart edge / edge seeker) the outline often runs off screen
        return self.o["lasso_type"] > 0

    def __init__(self, main):
        super().__init__(main)
        self.pts = None      # fixed points of the outline (doc coordinates)
        self.preview = []    # snapped piece from the last point to the mouse
        self.G = None

    @property
    def tip(self):
        return self.TIPS[self.o["lasso_type"]] + " Shift = selectie uitbreiden, Ctrl = selectie verkleinen"

    def options(self):
        m = self.main
        return (combo(m, "lasso_type", "Selectietype:", self.TYPES) + combo(m, "sel_mode", "Modus:", self.MODES)
                + spin(m, "feather", "Doezelen:", 0, 200) + spin(m, "lasso_range", "Bereik:", 1, 100)
                + spin(m, "lasso_smooth", "Vloeiend:", 0, 40) + check(m, "antialias", "Anti-alias")
                + check(m, "sample_merged", "Alle lagen gebruiken"))

    def _rng(self):
        return self.o["lasso_range"] * (2 if self.o["lasso_type"] == 3 else 1)

    def wants_context_menu(self, cv):
        return not self.pts

    def _anchor(self, pt):
        if self.o["lasso_type"] >= 2 and self.G is not None:
            x, y = ops.snap_point(self.G, pt.x(), pt.y(), self._rng())
            return QPointF(x, y)
        return pt

    def _segment(self, a, b):
        t = self.o["lasso_type"]
        if t >= 2 and self.G is not None:
            depth = 2 if t == 2 else 5
            return [QPointF(x, y) for x, y in ops.snap_path(self.G, (a.x(), a.y()), (b.x(), b.y()), self._rng(), depth)][1:]
        return [b]

    def press(self, cv, pt, ev):
        t = self.o["lasso_type"]
        if self.pts is None and self.try_move(cv, pt, ev):
            return
        if t == 0:
            if ev.button() == LB:
                self.pts = [pt]
                self.mode = sel_mode_from(ev, self.o["sel_mode"])
            return
        if ev.button() == RB and self.pts:
            self._commit(cv)
            return
        if ev.button() != LB:
            return
        if self.pts is None:
            self.pts = [pt]
            self.mode = sel_mode_from(ev, self.o["sel_mode"])
            if t >= 2:
                src = cv.cache if self.o["sample_merged"] else cv.doc.layer().image
                self.G = ops.edge_map(ops.qimage_to_rgba(src))
                self.pts = [self._anchor(pt)]
        else:
            self.pts += self._segment(self.pts[-1], self._anchor(pt))
        self.preview = []
        cv.update()

    def move(self, cv, pt, ev):
        if self.move_drag(cv, pt, ev):
            return
        if self.o["lasso_type"] == 0:
            if self.pts is not None and ev.buttons() & LB:
                self.pts.append(pt)
                cv.update()
        elif self.pts:
            self.preview = self._segment(self.pts[-1], self._anchor(pt))
            cv.update()

    def release(self, cv, pt, ev):
        if self.end_drag():
            return
        if self.o["lasso_type"] == 0 and self.pts is not None:
            self._commit(cv)

    def double_click(self, cv, pt, ev):
        if self.o["lasso_type"] > 0 and self.pts:
            self._commit(cv)

    def _commit(self, cv):
        if self.pts and len(self.pts) > 2:
            pts = list(self.pts)
            if self.o["lasso_type"] >= 2:
                pts += self._segment(pts[-1], pts[0])  # the closing line snaps too
            pts = [QPointF(x, y) for x, y in ops.smooth_points([(q.x(), q.y()) for q in pts], self.o["lasso_smooth"])]
            path = QPainterPath()
            path.addPolygon(QPolygonF(pts))
            path.closeSubpath()
            commit_shape(cv.doc, path, self.mode, self.o["feather"], self.o["antialias"])
        self.pts = None
        self.preview = []
        self.G = None
        cv.update()

    def key(self, cv, ev):
        if ev.key() == Qt.Key.Key_Escape and self.pts:
            self.pts = None
            self.preview = []
            cv.update()
            return True
        if ev.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and self.pts:
            self._commit(cv)
            return True
        if ev.key() == Qt.Key.Key_Backspace and self.pts and len(self.pts) > 1:
            self.pts.pop()
            cv.update()
            return True
        return False

    def overlay(self, cv, p):
        if not self.pts:
            return
        pts = list(self.pts) + list(self.preview)
        if len(pts) > 1:
            p.setTransform(cv.transform())
            path = QPainterPath()
            path.addPolygon(QPolygonF(pts))
            draw_dashed(p, path)
            p.resetTransform()

    def deactivate(self):
        self.pts = None
        self.preview = []


class WandTool(SelectionBase):
    cid, glyph = 0xd023, "✨"
    tip = "Klik voor selectie op basis van kleur, helderheid of dekking. Shift = selectie uitbreiden, Ctrl = verkleinen"

    def options(self):
        m = self.main
        return (combo(m, "sel_mode", "Modus:", self.MODES) + combo(m, "match_mode", "Overeenkomstmodus:", ops.MATCH_MODES)
                + spin(m, "tolerance", "Tolerantie:", 0, 200) + check(m, "sample_merged", "Alle lagen gebruiken")
                + check(m, "contiguous", "Aaneengesloten") + spin(m, "feather", "Doezelen:", 0, 200)
                + check(m, "antialias", "Anti-alias") + combo(m, "aa_where", "", ["Buiten", "Binnen"]))

    def press(self, cv, pt, ev):
        if self.try_move(cv, pt, ev):
            return
        d = cv.doc
        x, y = ipt(pt)
        if ev.button() != LB or not d.rect().contains(x, y):
            return
        src = cv.cache if self.o["sample_merged"] else d.layer().image
        mask = ops.region_mask2(ops.qimage_to_rgba(src), x, y, self.o["tolerance"], self.o["contiguous"], self.o["match_mode"])
        m8 = (ops.antialias_mask(mask, ["outside", "inside"][self.o["aa_where"]]) if self.o["antialias"]
              else mask.astype(np.uint8) * 255)
        d.push_undo("Toverstaf")
        d.combine_selection(ops.mask_to_qimage(m8), sel_mode_from(ev, self.o["sel_mode"]), self.o["feather"])

    def move(self, cv, pt, ev):
        self.move_drag(cv, pt, ev)

    def release(self, cv, pt, ev):
        self.end_drag()
