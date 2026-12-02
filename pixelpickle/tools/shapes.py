"""Shape tools: rectangle, ellipse, symmetric and preset shapes."""
import math

from PySide6.QtCore import QPointF, QRect, QRectF, Qt
from PySide6.QtGui import QBrush, QImage, QPainter, QPainterPath, QPen, QPolygonF

from ..document import paint_layer
from .base import LB, SHIFT, Tool, check, combo, spin
from .selection import star_path


class ShapeBase(Tool):
    snaps = True  # align points to grid and guides (when enabled)
    """Teken een vorm op de actieve laag. Rand: voorgrondkleur, vulling: achtergrondkleur."""
    tip = "Sleep om te tekenen. Rand: voorgrondkleur, vulling: achtergrondkleur. Shift: gelijke zijden"
    from_center = False

    def __init__(self, main):
        super().__init__(main)
        self.a = None

    vector_ok = True

    def common(self):
        m = self.main
        return (spin(m, "line_width", "Lijnbreedte:", 0, 200) + check(m, "antialias", "Anti-alias")
                + check(m, "shape_vector", "Op vector maken"))

    def options(self):
        return self.common()

    def press(self, cv, pt, ev):
        if ev.button() != LB:
            return
        d = cv.doc
        d.push_undo(self.name)
        self.a = pt
        self.base = QImage(d.layer().image)
        self.prev_rect = QRect()

    def constrain(self, b, ev):
        if ev.modifiers() & SHIFT:
            s = max(abs(b.x() - self.a.x()), abs(b.y() - self.a.y()))
            return QPointF(self.a.x() + math.copysign(s, b.x() - self.a.x()), self.a.y() + math.copysign(s, b.y() - self.a.y()))
        return b

    def path(self, a, b):
        return QPainterPath()

    def move(self, cv, pt, ev):
        if self.a is None or not (ev.buttons() & LB):
            return
        b = self.constrain(pt, ev)
        path = self.path(self.a, b)
        d = cv.doc
        lw = self.o["line_width"]
        bound = path.boundingRect().adjusted(-lw - 2, -lw - 2, lw + 2, lw + 2).toAlignedRect()
        r = bound.united(self.prev_rect).intersected(d.rect())
        self.prev_rect = bound
        if r.isEmpty():
            return
        local = self.base.copy(r)
        p = QPainter(local)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, self.o["antialias"])
        p.translate(-r.x(), -r.y())
        span = path.boundingRect().toAlignedRect()  # gradient runs over the shape
        if (not self.main.fg_none or not self.fillable) and lw > 0:
            pen = QPen(self.main.material_brush(True, span) or QBrush(self.main.fg), lw)
            pen.setJoinStyle(Qt.PenJoinStyle.MiterJoin)
            p.setPen(pen)
        else:
            p.setPen(Qt.PenStyle.NoPen)
        if not self.main.bg_none and self.fillable:
            p.setBrush(self.main.material_brush(False, span) or QBrush(self.main.bg))
        else:
            p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(path)
        p.end()
        paint_layer(d.layer(), r, local, d.sel)
        d.changed.emit(r)
        self.last_path = path

    fillable = True
    last_path = None

    def release(self, cv, pt, ev):
        if self.a is None:
            return
        d = cv.doc
        if self.prev_rect.isEmpty():
            d.drop_last_undo()
        elif self.last_path is not None and (d.layer().vector is not None or self.o["shape_vector"]):
            # as an editable vector object: remove the preview pixels and make an object
            from .. import vectorlayer as V
            d.layer().image = self.base
            layer = d.layer() if d.layer().vector is not None else d.new_vector_layer(undo=False)
            lw = self.o["line_width"]
            stroke = V.color_list(self.main.fg, (self.main.fg_none and self.fillable) or lw <= 0)
            fill = V.color_list(self.main.bg, self.main.bg_none or not self.fillable)
            for nodes, closed in V.path_to_nodes(self.last_path):
                layer.vector.append(V.make_object(nodes, closed, stroke, fill, lw, 0, 0, 15, self.o["antialias"]))
            d.render_vector(layer)
            d.changed.emit(QRect())
        self.a = None
        self.base = None
        self.last_path = None
        d.structureChanged.emit()


class RectangleTool(ShapeBase):
    cid, glyph = 0xd102, "▭"

    def options(self):
        return spin(self.main, "radius", "Hoekradius:", 0, 500) + self.common()

    def path(self, a, b):
        p = QPainterPath()
        r = QRectF(a, b).normalized()
        rad = self.o["radius"]
        p.addRoundedRect(r, rad, rad) if rad else p.addRect(r)
        return p


class EllipseTool(ShapeBase):
    cid, glyph = 0xd103, "⬭"

    def path(self, a, b):
        p = QPainterPath()
        p.addEllipse(QRectF(a, b).normalized())
        return p


class SymmetricShapeTool(ShapeBase):
    cid, glyph = 0xd104, "✶"
    tip = "Sleep vanuit het midden. Rand: voorgrondkleur, vulling: achtergrondkleur"

    def options(self):
        m = self.main
        return (spin(m, "sym_sides", "Aantal zijden:", 3, 100) + check(m, "sym_star", "Ster")
                + spin(m, "sym_inner", "Straal binnen:", 1, 99) + self.common())

    def constrain(self, b, ev):
        return b

    def path(self, a, b):
        R = math.hypot(b.x() - a.x(), b.y() - a.y())
        rot = math.atan2(b.y() - a.y(), b.x() - a.x())
        n = self.o["sym_sides"]
        if self.o["sym_star"]:
            return star_path(a.x(), a.y(), R, R, n, self.o["sym_inner"] / 100, rot)
        p = QPainterPath()
        p.addPolygon(QPolygonF([QPointF(a.x() + R * math.cos(rot + i * 2 * math.pi / n),
                                        a.y() + R * math.sin(rot + i * 2 * math.pi / n)) for i in range(n)]))
        p.closeSubpath()
        return p


class PresetShapeTool(ShapeBase):
    cid, glyph = 0xd101, "💬"
    SHAPES = ["Pijl rechts", "Pijl links", "Pijl omhoog", "Pijl omlaag", "Ster", "Hart", "Tekstballon",
              "Gedachtewolk", "Bliksem", "Kruis", "Zeshoek", "Starburst"]

    def options(self):
        from .. import userdata
        return combo(self.main, "preset", "Vorm:", self.SHAPES + userdata.shape_names()) + self.common()

    def path(self, a, b):
        r = QRectF(a, b).normalized()
        x, y, w, h = r.x(), r.y(), r.width(), r.height()
        if self.o["preset"] >= len(self.SHAPES):  # custom shape (Bestand > Exporteren > Vorm)
            from .. import userdata
            names = userdata.shape_names()
            k = self.o["preset"] - len(self.SHAPES)
            p = userdata.shape_path(names[k], x, y, w, h) if k < len(names) else None
            if p is not None:
                return p

        def poly(pts):
            p = QPainterPath()
            p.addPolygon(QPolygonF([QPointF(x + px * w, y + py * h) for px, py in pts]))
            p.closeSubpath()
            return p
        k = self.o["preset"]
        arrow = [(0, .3), (.6, .3), (.6, 0), (1, .5), (.6, 1), (.6, .7), (0, .7)]
        if k == 0:
            return poly(arrow)
        if k == 1:
            return poly([(1 - px, py) for px, py in arrow])
        if k == 2:
            return poly([(py, 1 - px) for px, py in arrow])
        if k == 3:
            return poly([(py, px) for px, py in arrow])
        if k == 4:
            return star_path(r.center().x(), r.center().y(), w / 2, h / 2, 5, 0.4)
        if k == 5:
            p = QPainterPath(QPointF(x + w / 2, y + h))
            p.cubicTo(x - w * 0.1, y + h * 0.55, x + w * 0.05, y - h * 0.15, x + w / 2, y + h * 0.25)
            p.cubicTo(x + w * 0.95, y - h * 0.15, x + w * 1.1, y + h * 0.55, x + w / 2, y + h)
            return p
        if k == 6:
            p = QPainterPath()
            p.addRoundedRect(QRectF(x, y, w, h * 0.75), w * 0.12, h * 0.12)
            t = QPainterPath()
            t.addPolygon(QPolygonF([QPointF(x + w * .2, y + h * .7), QPointF(x + w * .4, y + h * .7), QPointF(x + w * .15, y + h)]))
            return p.united(t)
        if k == 7:
            p = QPainterPath()
            for cx, cy, rr in [(.3, .4, .22), (.5, .3, .25), (.7, .4, .22), (.5, .55, .25), (.35, .55, .18), (.65, .55, .18)]:
                p.addEllipse(QPointF(x + cx * w, y + cy * h * 0.85), rr * w, rr * h * 0.8)
            p = p.simplified()
            for cx, cy, rr in [(.2, .88, .06), (.1, .97, .035)]:
                p.addEllipse(QPointF(x + cx * w, y + cy * h), rr * w, rr * h)
            return p
        if k == 8:
            return poly([(.55, 0), (.15, .55), (.45, .55), (.3, 1), (.85, .4), (.55, .4), (.75, 0)])
        if k == 9:
            return poly([(.35, 0), (.65, 0), (.65, .35), (1, .35), (1, .65), (.65, .65), (.65, 1), (.35, 1),
                         (.35, .65), (0, .65), (0, .35), (.35, .35)])
        if k == 10:
            return poly([(.25, 0), (.75, 0), (1, .5), (.75, 1), (.25, 1), (0, .5)])
        return star_path(r.center().x(), r.center().y(), w / 2, h / 2, 16, 0.7)
