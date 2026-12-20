"""Move and Pick tools, and the layer mover they share."""
import math

from PySide6.QtCore import QPointF, QRect, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath, QPen, QPolygonF, QTransform
from PySide6.QtWidgets import QInputDialog

from ..document import BG_NAMES, CM, layer_bounds, layer_source, new_image, set_transformed
from ..i18n import tr
from .base import LB, RB, SHIFT, Tool, draw_dashed


class LayerMover:
    """Moves the layer, the selected pixels or only the selection frame."""

    def __init__(self, cv, pt, what):
        d = cv.doc
        self.cv, self.start, self.what = cv, pt, what  # what: layer | pixels | marquee
        d.push_undo({"layer": "Verplaatsen", "pixels": "Selectie verplaatsen", "marquee": "Selectiekader verplaatsen"}[what])
        self.base = QImage(d.layer().image)
        act = d.layer()
        members = [l for l in d.subtree(act) if l.kind != "group"] if act.kind == "group" else [act]
        self.linked = [(l, layer_source(l)) for l in d.layers
                       if l in members or (act.link_set and l.link_set == act.link_set and l.adjust is None
                                           and l.kind != "group")]
        from ..textlayer import copy_text
        from ..vectorlayer import copy_vector
        self.text_base = {id(l): copy_text(l.text) for l, _ in self.linked if l.text is not None}
        self.vector_base = {id(l): copy_vector(l.vector) for l, _ in self.linked if l.vector is not None}
        self.sel = QImage(d.sel) if d.sel is not None else None
        self.lines = list(d.sel_lines)
        self.last = (0, 0)
        if what == "pixels":
            self.piece = QImage(self.base)
            p = QPainter(self.piece)
            p.setCompositionMode(CM.CompositionMode_DestinationIn)
            p.drawImage(0, 0, self.sel)
            p.end()
            self.hole = QImage(self.base)
            p = QPainter(self.hole)
            p.setCompositionMode(CM.CompositionMode_DestinationOut)
            p.drawImage(0, 0, self.sel)
            p.end()
            if d.active == 0 and d.layer().name in BG_NAMES:  # fill the hole with the background color
                bgfill = new_image(d.w, d.h, cv.main.bg)
                p = QPainter(bgfill)
                p.setCompositionMode(CM.CompositionMode_DestinationIn)
                p.drawImage(0, 0, self.sel)
                p.end()
                p = QPainter(self.hole)
                p.drawImage(0, 0, bgfill)
                p.end()

    def move(self, pt):
        dx, dy = round(pt.x() - self.start.x()), round(pt.y() - self.start.y())
        if (dx, dy) == self.last:
            return
        self.last = (dx, dy)
        d = self.cv.doc
        if self.what in ("pixels", "marquee") and self.sel is not None:
            m = QImage(d.w, d.h, QImage.Format.Format_Alpha8)
            m.fill(QColor(0, 0, 0, 0))
            p = QPainter(m)
            p.drawImage(dx, dy, self.sel)
            p.end()
            d.sel = m
            d.sel_lines = [l.translated(dx, dy) for l in self.lines]
        if self.what == "layer":
            from ..textlayer import copy_text, set_transform, transform
            for layer, base in self.linked:
                if id(layer) in self.text_base:  # text stays text
                    t = copy_text(self.text_base[id(layer)])
                    set_transform(t, transform(t) * QTransform.fromTranslate(dx, dy))
                    layer.text = t
                    d.render_text(layer)
                    continue
                if id(layer) in self.vector_base:  # vectors stay vectors
                    from .. import vectorlayer
                    v = vectorlayer.copy_vector(self.vector_base[id(layer)])
                    vectorlayer.transform(v, QTransform.fromTranslate(dx, dy))
                    layer.vector = v
                    d.render_vector(layer)
                    continue
                src, T0 = base
                T = T0 * QTransform.fromTranslate(dx, dy)
                out = new_image(d.w, d.h)
                p = QPainter(out)
                if T.isTranslating() and not T.isScaling() and not T.isRotating() and T0.isIdentity():
                    p.drawImage(dx, dy, src)
                else:
                    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
                    p.setRenderHint(QPainter.RenderHint.Antialiasing)
                    p.setTransform(T)
                    p.drawImage(0, 0, src)
                p.end()
                set_transformed(layer, out, src, T)
            d.changed.emit(QRect())
        elif self.what == "pixels":
            out = QImage(self.hole)
            p = QPainter(out)
            p.drawImage(dx, dy, self.piece)
            p.end()
            d.layer().image = out
            d.changed.emit(QRect())
        else:
            self.cv.update()

    def finish(self):
        d = self.cv.doc
        if self.last == (0, 0):
            d.drop_last_undo()
        elif self.sel is not None and self.what != "layer":
            # the moved frame is already known: do not recompute it from the mask (saves a lot of time
            # on large photos, especially with arrow keys that come in quick succession)
            d.set_selection(d.sel, d.sel_lines)
        d.structureChanged.emit()


def is_background(d, layer):
    return d.layers.index(layer) == 0 and layer.name in BG_NAMES


def activate_layer(cv, layer):
    """Make layer the active layer (click on it with Pick or Move)."""
    d = cv.doc
    d.active = d.layers.index(layer)
    if layer.vector is not None:
        d.vsel = []
    d.structureChanged.emit()
    cv.update()


class MoveTool(Tool):
    context_menu = True
    edits_pixels = False
    cid, glyph = 0xd012, "✥"
    tip = "Sleep om de laag te verplaatsen. Rechts slepen: alleen het selectiekader verplaatsen"
    cursor = Qt.CursorShape.SizeAllCursor

    def __init__(self, main):
        super().__init__(main)
        self.mover = None

    @staticmethod
    def _auto_layer(cv, pt):
        """Click on another layer's content: that layer becomes the active layer and moves right away.
        A click within the content of the active layer (or its group) keeps it, like Pick does."""
        d = cv.doc
        act = d.layer()
        if not is_background(d, act):
            members = PickTool._members(d) or [act]
            if act.link_set:  # linked layers move along, so they count as the active layer's content
                members = members + [l for l in d.layers if l.link_set == act.link_set and l is not act]
            box = QRectF()
            for l in members:
                if l.adjust is None:
                    box = box.united(layer_bounds(l))
            if box.contains(pt):
                return
        other = PickTool._layer_at(d, pt)
        if other is not None and other is not act:
            activate_layer(cv, other)

    def press(self, cv, pt, ev):
        what = "marquee" if ev.button() == RB and cv.doc.sel is not None else "layer"
        if what == "layer" and ev.button() == LB:
            self._auto_layer(cv, pt)
        self.mover = LayerMover(cv, pt, what)

    def move(self, cv, pt, ev):
        if self.mover and ev.buttons() & (LB | RB):
            self.mover.move(pt)

    def release(self, cv, pt, ev):
        if self.mover:
            self.mover.finish()
            self.mover = None


_ROT_CURSOR = None


def rotate_cursor():
    global _ROT_CURSOR
    if _ROT_CURSOR is None:
        from PySide6.QtGui import QCursor, QPixmap
        pm = QPixmap(24, 24)
        pm.fill(Qt.GlobalColor.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        for col, w in ((QColor(255, 255, 255), 4), (QColor(0, 0, 0), 2)):
            p.setPen(QPen(col, w))
            p.drawArc(QRectF(4, 4, 16, 16), 30 * 16, 280 * 16)
            p.drawLine(QPointF(17, 3), QPointF(19, 8))
            p.drawLine(QPointF(19, 8), QPointF(14, 9))
        p.end()
        _ROT_CURSOR = QCursor(pm, 12, 12)
    return _ROT_CURSOR


class PickTool(Tool):
    snaps = True  # align points to grid and guides (when enabled)
    context_menu = True
    edits_pixels = False
    cid, glyph = 0xd011, "➚"
    tip = "Selecteren: sleep de grepen om te schalen, de draaigreep om te roteren, binnen het kader om te verplaatsen. Shift: verhouding behouden"
    cursor = Qt.CursorShape.ArrowCursor
    HS = 5

    def __init__(self, main):
        super().__init__(main)
        self.box = None
        self.drag = None
        self.box_doc = None

    def _vector(self, d):
        return d.layer().vector is not None

    @staticmethod
    def _members(d):
        """With an active layer group: all layers in it (without the groups themselves), otherwise None."""
        act = d.layer()
        if act.kind != "group":
            return None
        return [l for l in d.subtree(act) if l.kind != "group"]

    def _bbox(self, d):
        members = self._members(d)
        if members is not None:  # layer group: the frame around the content of all layers in it
            r = QRectF()
            for l in members:
                if l.adjust is not None:
                    continue
                b = layer_bounds(l)
                if not b.isEmpty():
                    r = r.united(b)
            return r if not r.isEmpty() else None
        if self._vector(d):  # vector layer: the frame around the chosen objects
            from .. import vectorlayer as V
            sel = d.vsel
            r = V.bounds([d.layer().vector[i] for i in sel]) if sel else QRectF()
            return r if not r.isEmpty() else None
        r = layer_bounds(d.layer())
        return r if not r.isEmpty() else QRectF(d.rect())

    def _poly(self, cv):
        layer = cv.doc.layer()
        if (self.box_doc is not cv.doc or self.box is None or getattr(self, "box_layer", None) is not layer
                or (self.drag is None and self._stale)):
            self.box = self._bbox(cv.doc)
            self.box_doc = cv.doc
            self.box_layer = layer
            self.T = QTransform()
            self._stale = False
        if self.box is None:
            return QPolygonF()
        return self.T.map(QPolygonF(self.box))

    _stale = True

    def _handles(self, cv):
        poly = self._poly(cv)
        if poly.size() < 4:
            return None
        pts = [poly[0], poly[1], poly[2], poly[3]]
        mids = [(pts[i] + pts[(i + 1) % 4]) / 2 for i in range(4)]
        center = (pts[0] + pts[2]) / 2
        right = mids[1]
        rot = right + (right - center) * 0.25
        return pts, mids, center, rot

    def _hit(self, cv, pt):
        h = self._handles(cv)
        if h is None:
            return None
        pts, mids, center, rot = h
        tol = 7 / cv.zoom
        if math.hypot(rot.x() - pt.x(), rot.y() - pt.y()) < tol:
            return ("rot", None)
        for i, q in enumerate(pts):
            if math.hypot(q.x() - pt.x(), q.y() - pt.y()) < tol:
                return ("corner", i)
        for i, q in enumerate(mids):
            if math.hypot(q.x() - pt.x(), q.y() - pt.y()) < tol:
                return ("side", i)
        if self._poly(cv).containsPoint(pt, Qt.FillRule.OddEvenFill):
            return ("move", None)
        return None

    def _obj_at(self, d, pt, tol):
        from .. import vectorlayer as V
        objs = d.layer().vector or []
        for i in range(len(objs) - 1, -1, -1):  # topmost first
            if V.hit(objs[i], pt, tol):
                return i
        return None

    def hover_cursor(self, cv, pt):
        hit = self._hit(cv, pt)
        if hit is None and self._vector(cv.doc) and self._obj_at(cv.doc, pt, 4 / cv.zoom) is not None:
            return Qt.CursorShape.PointingHandCursor
        if hit is None:
            return Qt.CursorShape.ArrowCursor
        kind, i = hit
        if kind == "rot":
            return rotate_cursor()
        if kind == "corner":
            return Qt.CursorShape.SizeFDiagCursor if i in (0, 2) else Qt.CursorShape.SizeBDiagCursor
        if kind == "side":
            return Qt.CursorShape.SizeVerCursor if i in (0, 2) else Qt.CursorShape.SizeHorCursor
        return Qt.CursorShape.SizeAllCursor

    @staticmethod
    def _layer_at(d, pt):
        """The topmost visible layer with a (not fully transparent) pixel at pt, or None. The background layer
        does not count: you pick that in the layers palette."""
        x, y = int(math.floor(pt.x())), int(math.floor(pt.y()))
        if not (0 <= x < d.w and 0 <= y < d.h):
            return None
        for k in range(len(d.layers) - 1, -1, -1):
            l = d.layers[k]
            if l.kind == "group" or l.adjust is not None or l.role == "seledit":
                continue
            if k == 0 and l.name in BG_NAMES:
                continue
            p, shown = l, True
            while p is not None:
                shown = shown and p.visible
                p = p.group
            if shown and l.image.pixelColor(x, y).alpha() > 0:
                return l
        return None

    def _auto_layer(self, cv, pt):
        """Click outside the frame on another layer: that layer becomes the active layer
        (and can be dragged right away)."""
        d = cv.doc
        hit = self._hit(cv, pt)
        # the background fills the whole canvas: only its handles keep it, not a click inside its frame
        if hit is not None and not (hit[0] == "move" and is_background(d, d.layer())):
            return
        if self._vector(d) and self._obj_at(d, pt, 4 / cv.zoom) is not None:
            return
        other = self._layer_at(d, pt)
        if other is None or other is d.layer():
            return
        self._stale = True
        activate_layer(cv, other)

    def press(self, cv, pt, ev):
        if ev.button() != LB:
            return
        d = cv.doc
        self._auto_layer(cv, pt)
        self._stale = True
        if self._vector(d):
            from .. import vectorops as VO
            handle = self._hit(cv, pt)
            if handle is None or handle[0] == "move":
                i = self._obj_at(d, pt, 4 / cv.zoom)
                sel = d.vsel
                if i is None and handle is None:  # empty area: drag a frame to pick objects
                    if not ev.modifiers() & SHIFT:
                        d.vsel = []
                    self.rubber = (QPointF(pt), QPointF(pt))
                    self.drag = ("rubber", None)
                    cv.update()
                    return
                if i is not None:
                    if ev.modifiers() & SHIFT:  # add or remove
                        grp = VO.expand_groups(d.layer().vector, [i])
                        sel = [k for k in sel if k not in grp] if i in sel else sel + [k for k in grp if k not in sel]
                        d.vsel = sel
                        self._stale = True
                        cv.update()
                        return
                    if i not in sel:
                        d.vsel = VO.expand_groups(d.layer().vector, [i])
                self._stale = True
            if not d.vsel:
                cv.update()
                return
        h = self._handles(cv)
        if h is None:
            return
        pts, mids, center, rot = h
        tol = 7 / cv.zoom
        hit = None
        if math.hypot(rot.x() - pt.x(), rot.y() - pt.y()) < tol:
            hit = ("rot", None)
        for i, q in enumerate(pts):
            if math.hypot(q.x() - pt.x(), q.y() - pt.y()) < tol:
                hit = ("corner", i)
        for i, q in enumerate(mids):
            if hit is None and math.hypot(q.x() - pt.x(), q.y() - pt.y()) < tol:
                hit = ("side", i)
        if hit is None:
            hit = ("move", None)
        d.push_undo("Selecteren")
        from ..textlayer import copy_text
        from ..vectorlayer import copy_vector
        self.text_base = copy_text(d.layer().text)
        self.vector_base = copy_vector(d.layer().vector)
        members = self._members(d)
        self.group_base = None if members is None else [
            (l, layer_source(l), copy_text(l.text), copy_vector(l.vector)) for l in members]
        self.drag = hit
        self.start = pt
        self.base, self.base_T = layer_source(d.layer())
        self.box0 = QRectF(self.box)
        self.center = center
        self.changed_any = False

    def move(self, cv, pt, ev):
        if self.drag is None or not (ev.buttons() & LB):
            return
        kind, i = self.drag
        if kind == "rubber":
            self.rubber = (self.rubber[0], QPointF(pt))
            cv.update()
            return
        b = self.box0
        dx, dy = pt.x() - self.start.x(), pt.y() - self.start.y()
        if kind == "move":
            T = QTransform.fromTranslate(dx, dy)
        elif kind == "rot":
            c = self.center
            a0 = math.atan2(self.start.y() - c.y(), self.start.x() - c.x())
            a1 = math.atan2(pt.y() - c.y(), pt.x() - c.x())
            ang = math.degrees(a1 - a0)
            if ev.modifiers() & SHIFT:
                ang = round(ang / 15) * 15
            T = QTransform().translate(c.x(), c.y()).rotate(ang).translate(-c.x(), -c.y())
            self.main.statusBar().showMessage(f"Hoek: {ang:.1f}°")
        else:
            l, t, r, bt = b.left(), b.top(), b.right(), b.bottom()
            if kind == "corner":
                if i == 0: l, t = l + dx, t + dy
                elif i == 1: r, t = r + dx, t + dy
                elif i == 2: r, bt = r + dx, bt + dy
                else: l, bt = l + dx, bt + dy
            else:
                if i == 0: t += dy
                elif i == 1: r += dx
                elif i == 2: bt += dy
                else: l += dx
            sx = (r - l) / max(1e-6, b.width())
            sy = (bt - t) / max(1e-6, b.height())
            if kind == "corner" and ev.modifiers() & SHIFT:
                s = max(abs(sx), abs(sy))
                sx, sy = math.copysign(s, sx), math.copysign(s, sy)
                if i in (0, 3): l = r - b.width() * sx
                else: r = l + b.width() * sx
                if i in (0, 1): t = bt - b.height() * sy
                else: bt = t + b.height() * sy
            T = QTransform().translate(l, t).scale(sx, sy).translate(-b.left(), -b.top())
            self.main.statusBar().showMessage(f"Schaal X: {sx * 100:.1f}%  Schaal Y: {sy * 100:.1f}%")
        self.T = T
        d = cv.doc
        if getattr(self, "group_base", None):  # layer group: all layers in it as a whole
            from .. import vectorlayer as V
            from ..textlayer import copy_text, set_transform, transform
            for layer, img, text, vec in self.group_base:
                if text is not None:
                    t = copy_text(text)
                    set_transform(t, transform(t) * T)
                    layer.text = t
                    d.render_text(layer)
                elif vec is not None:
                    objs = V.copy_vector(vec)
                    V.transform(objs, T)
                    layer.vector = objs
                    d.render_vector(layer)
                else:
                    src, T0 = img
                    set_transformed(layer, self._transformed(d, src, T0 * T), src, T0 * T)
            self.changed_any = True
            d.changed.emit(QRect())
            return
        if getattr(self, "vector_base", None) is not None:  # vector layer: only the chosen objects
            from .. import vectorlayer as V
            objs = V.copy_vector(self.vector_base)
            V.transform([objs[k] for k in d.vsel], T)
            d.layer().vector = objs
            d.render_vector(d.layer())
            self.changed_any = True
            d.changed.emit(QRect())
            return
        if self.text_base is not None:  # text layer: store the transformation in the text
            from ..textlayer import copy_text, set_transform, transform
            t = copy_text(self.text_base)
            set_transform(t, transform(t) * T)
            d.layer().text = t
            d.render_text(d.layer())
            self.changed_any = True
            d.changed.emit(QRect())
            return
        set_transformed(d.layer(), self._transformed(d, self.base, self.base_T * T), self.base, self.base_T * T)
        self.changed_any = True
        d.changed.emit(QRect())

    @staticmethod
    def _transformed(d, img, T):
        out = new_image(d.w, d.h)
        p = QPainter(out)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setTransform(T)
        p.drawImage(0, 0, img)
        p.end()
        return out

    def release(self, cv, pt, ev):
        if self.drag is None:
            return
        if self.drag[0] == "rubber":
            from .. import vectorlayer as V, vectorops as VO
            r = QRectF(*self.rubber).normalized()
            d = cv.doc
            objs = d.layer().vector or []
            got = [k for k, o in enumerate(objs) if r.intersects(V.qpath(o).boundingRect())]
            d.vsel = VO.expand_groups(objs, d.vsel + [k for k in got if k not in d.vsel])
            self.drag, self.rubber = None, None
            self._stale = True
            cv.update()
            return
        self.drag = None
        if not self.changed_any:
            cv.doc.drop_last_undo()
        self._stale = True
        self.base = None
        self.group_base = None
        cv.doc.structureChanged.emit()
        cv.update()

    def overlay(self, cv, p):
        if cv.doc is None:
            return
        if getattr(self, "rubber", None):
            path = QPainterPath()
            path.addRect(QRectF(cv.to_widget(self.rubber[0]), cv.to_widget(self.rubber[1])).normalized())
            draw_dashed(p, path)
        h = self._handles(cv)
        if h is None:
            return
        pts, mids, center, rot = h
        W = [cv.to_widget(q) for q in pts]
        p.setBrush(Qt.BrushStyle.NoBrush)
        path = QPainterPath()
        path.addPolygon(QPolygonF(W + [W[0]]))
        draw_dashed(p, path)
        rc, rr = cv.to_widget(mids[1]), cv.to_widget(rot)
        p.setPen(QPen(QColor(60, 60, 60), 1))
        p.drawLine(rc, rr)
        p.setBrush(QColor(255, 255, 255))
        for q in W + [cv.to_widget(m) for m in mids]:
            p.drawRect(QRectF(q.x() - self.HS / 2 - 1, q.y() - self.HS / 2 - 1, self.HS + 2, self.HS + 2))
        p.setBrush(QColor(140, 140, 140))
        p.drawEllipse(rr, 4, 4)

    def deactivate(self):
        self._stale = True

    # ---------------------------------------------------------------- vector objects (context menu)
    clipboard = []  # copied vector objects
    OBJECT_MENUS = [("&Uitlijnen", [0x8163, 0x815e, 0x8160, 0x815f, 0x8161, 0x8162, None, 0x8172, 0x816e, 0x8170]),
                    ("&Verdelen", [0x816c, 0x8164, 0x8166, 0x8165, 0x8168, 0x8167, 0x816f, 0x8171]),
                    ("Even groot &maken", [0x8169, 0x816a, 0x816b]),
                    ("Schi&kken", [0x8139, 0x813a, 0x813b, 0x813c])]

    def object_edit(self, name, cv):
        from .. import vectorlayer as V
        d = cv.doc
        layer = d.layer()
        sel = d.vsel
        if name == "copy":
            PickTool.clipboard = V.copy_vector([layer.vector[i] for i in sel])
            return
        if name == "select_all":
            d.vsel = list(range(len(layer.vector)))
        elif name == "select_none":
            d.vsel = []
        elif name in ("cut", "delete"):
            if name == "cut":
                PickTool.clipboard = V.copy_vector([layer.vector[i] for i in sel])
            d.push_undo("Knippen" if name == "cut" else "Wissen")
            layer.vector = [o for i, o in enumerate(layer.vector) if i not in set(sel)]
            d.vsel = []
        elif name == "paste":
            if not PickTool.clipboard:
                return
            d.push_undo("Plakken")
            start = len(layer.vector)
            layer.vector.extend(V.copy_vector(PickTool.clipboard))
            d.vsel = list(range(start, len(layer.vector)))
        elif name == "rename":
            if len(sel) != 1:
                return
            obj = layer.vector[sel[0]]
            text, ok = QInputDialog.getText(self.main, tr("Naam wijzigen"), tr("Naam:"), text=obj.get("name", ""))
            if not ok:
                return
            d.push_undo("Naam wijzigen")
            if text.strip():
                obj["name"] = text.strip()
            else:
                obj.pop("name", None)
        elif name == "raster_selection":
            m = QImage(d.w, d.h, QImage.Format.Format_Alpha8)
            m.fill(QColor(0, 0, 0, 0))
            p = QPainter(m)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            for i in sel:
                o = layer.vector[i]
                path = V.qpath(o)
                if V.is_closed(o):
                    p.fillPath(path, QColor(0, 0, 0, 255))
                if o.get("stroke") is not None and o["width"] > 0:
                    p.strokePath(path, QPen(QColor(0, 0, 0, 255), o["width"]))
            p.end()
            d.push_undo("Rasterselectie maken")
            d.set_selection(m)
            return
        d.render_vector(layer)
        d.changed.emit(QRect())
        d.structureChanged.emit()
        self._stale = True
        cv.update()

    def build_context_menu(self, cv, m):
        """Context menu for vector objects, when objects are chosen on a vector layer."""
        d = cv.doc
        if d.layer().vector is None or (not d.vsel and not PickTool.clipboard):
            return False
        n = len(d.vsel)
        run = lambda name: (lambda: self.main._run(lambda: self.object_edit(name, cv)))  # noqa: E731

        def add(text, name, ok=True):
            a = m.addAction(tr(text), run(name))
            a.setEnabled(bool(ok))
        add("Knippen", "cut", n)
        add("Kopiëren", "copy", n)
        add("Plakken", "paste", PickTool.clipboard)
        add("Wissen", "delete", n)
        m.addSeparator()
        add("Alles selecteren", "select_all", d.layer().vector)
        add("Niets selecteren", "select_none", n)
        m.addSeparator()
        add("Naam wijzigen...", "rename", n == 1)
        acts = self.main.actions_by_id
        if 0x81e6 in acts:
            m.addAction(acts[0x81e6])
        m.addSeparator()
        # same submenus and commands as the main menu "Objecten" (Objects) (same words and translations)
        def submenu(title, ids):
            sub = m.addMenu(tr(title))
            for cid in ids:
                if cid is None:
                    sub.addSeparator()
                elif cid in acts:
                    sub.addAction(acts[cid])
        for title, ids in self.OBJECT_MENUS:
            submenu(title, ids)
        for cid in (0x8154, 0x8156, None, 0x813d, 0x1793):
            if cid is None:
                m.addSeparator()
            elif cid in acts:
                m.addAction(acts[cid])
        submenu("Tekst omzetten in &curven", [0x814c, 0x814d])
        m.addSeparator()
        add("Rasterselectie maken", "raster_selection", n)
        return True
