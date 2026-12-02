"""Warp Brush and Mesh Warp tools."""
import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen, QPolygonF, QTransform

from .. import imageops as ops
from ..document import new_image, paint_layer
from .base import CTRL, LB, SHIFT, Tool, button, combo, spin
from .paint import StrokeTool


class _WarpBase:
    """Shared by "Penseel Verwringen" (Warp Brush) and "Maasvormig verwringen" (Mesh Warp): the layer as it was
    (source) and a displacement field; result(x) = source(x + field(x)). As long as nobody else changes the layer,
    this is kept, so you can keep working or (with the brush) smooth things out."""

    def _warp_state(self, d):
        layer = d.layer()
        key = (id(d), id(layer), layer.image.cacheKey(), d.w, d.h)
        if getattr(self, "_wkey", None) != key:
            self.src = ops.qimage_to_rgba(layer.image)
            self.fx = np.zeros((d.h, d.w), np.float32)
            self.fy = np.zeros((d.h, d.w), np.float32)
            self._wkey = key
            self.on_new_source(d)
        return layer

    def on_new_source(self, d):
        pass

    def _render(self, d, r):
        """Rebuild area r from the source with the field."""
        from ..effects.common import remap
        layer = d.layer()
        yy, xx = np.mgrid[r.y():r.bottom() + 1, r.x():r.right() + 1].astype(np.float32)
        mx = xx + self.fx[r.y():r.bottom() + 1, r.x():r.right() + 1]
        my = yy + self.fy[r.y():r.bottom() + 1, r.x():r.right() + 1]
        edge = ["clamp", "fill", "wrap", "mirror"][self.o.get("warp_edge", 0)]
        out = remap(self.src, mx, my, edge=edge)
        paint_layer(layer, r, ops.rgba_to_qimage(out), d.sel)
        self._wkey = (id(d), id(layer), layer.image.cacheKey(), d.w, d.h)


class WarpBrushTool(_WarpBase, StrokeTool):
    """Warp Brush: push, bloat, shrink, twist or restore pixels."""
    cid, glyph = 0xd121, "warp"
    MODES = ["Duwen", "Uitzetten", "Samentrekken", "Rechtsom draaien", "Linksom draaien", "Ruis", "Gladstrijken"]

    @property
    def tip(self):
        from ..i18n import tr
        return tr("Penseel Verwringen ({}): sleep over de afbeelding. Gladstrijken zet verwrongen pixels terug").format(
            tr(self.MODES[self.o["warp_mode"]]))

    def options(self):
        m = self.main
        return (combo(m, "warp_mode", "Modus:", self.MODES) + spin(m, "size", "Grootte:", 1, 999)
                + spin(m, "hardness", "Hardheid:", 0, 100) + spin(m, "warp_strength", "Sterkte:", 1, 100)
                + combo(m, "warp_edge", "Randmodus:", ["Herhalen", "Transparant", "Tegelen", "Spiegelen"]))

    def begin(self, cv, pt):
        self._warp_state(cv.doc)
        self.make_stamp()
        self.weights = self.warp_weights(self.stamp_size, self.o["size"] / 2, self.o["hardness"])
        self.last_dab = QPointF(pt)

    @staticmethod
    def warp_weights(n, radius, hardness):
        """Effect per pixel (0..1): always smoothly falling off toward the edge, even at hardness 100.
        A hard edge would make the displacement stop abruptly and tear the image.
        Hardness only determines how large the full center is (up to 60% of the radius)."""
        yy, xx = np.mgrid[0:n, 0:n].astype(np.float32) + 0.5 - n / 2
        dist = np.hypot(xx, yy) / max(radius, 0.5)
        inner = 0.6 * hardness / 100
        t = np.clip((dist - inner) / max(1 - inner, 1e-3), 0, 1)
        return (0.5 + 0.5 * np.cos(t * np.pi)).astype(np.float32) * (dist < 1)

    def dab(self, cv, c):
        d = cv.doc
        full = self.stamp_rect(c)
        r = full.intersected(d.rect())
        if r.isEmpty():
            return
        w = self.weights[r.y() - full.y(): r.y() - full.y() + r.height(),
                         r.x() - full.x(): r.x() - full.x() + r.width()]
        s = self.o["warp_strength"] / 100
        mode = self.o["warp_mode"]
        ys, xs = slice(r.y(), r.bottom() + 1), slice(r.x(), r.right() + 1)
        yy, xx = np.mgrid[r.y():r.bottom() + 1, r.x():r.right() + 1].astype(np.float32)
        ox, oy = xx + 0.5 - c.x(), yy + 0.5 - c.y()
        k = w * s
        if mode == 6:  # smooth out: back to the original
            self.fx[ys, xs] *= 1 - k * 0.5
            self.fy[ys, xs] *= 1 - k * 0.5
        else:
            if mode == 0:  # push: content follows the movement
                vx, vy = c.x() - self.last_dab.x(), c.y() - self.last_dab.y()
                dx, dy = -vx * k, -vy * k
            elif mode in (1, 2):  # expand / contract
                f = -0.12 if mode == 1 else 0.12
                dx, dy = ox * k * f, oy * k * f
            elif mode in (3, 4):  # twist
                f = 0.08 if mode == 3 else -0.08
                dx, dy = -oy * k * f, ox * k * f
            else:  # noise
                amp = self.o["size"] * 0.05
                dx = (np.random.rand(*k.shape).astype(np.float32) - 0.5) * k * amp
                dy = (np.random.rand(*k.shape).astype(np.float32) - 0.5) * k * amp
            # compose: this stamp acts on the already warped image, so the old field is read at the
            # displaced position. Adding would make the image fold over with many stamps (streaks).
            ofx = self._sample(self.fx, xx + dx, yy + dy)
            ofy = self._sample(self.fy, xx + dx, yy + dy)
            self.fx[ys, xs] = dx + ofx
            self.fy[ys, xs] = dy + ofy
        self.last_dab = QPointF(c)
        self._render(d, r)
        self.dirty = self.dirty.united(r)


    @staticmethod
    def _sample(f, x, y):
        """Bilinear lookup of a field at (fractional) positions, with the edge repeated."""
        h, w = f.shape
        x = np.clip(x, 0, w - 1)
        y = np.clip(y, 0, h - 1)
        x0 = np.minimum(np.floor(x).astype(np.int64), w - 2) if w > 1 else np.zeros(x.shape, np.int64)
        y0 = np.minimum(np.floor(y).astype(np.int64), h - 2) if h > 1 else np.zeros(y.shape, np.int64)
        tx, ty = x - x0, y - y0
        x1, y1 = np.minimum(x0 + 1, w - 1), np.minimum(y0 + 1, h - 1)
        top = f[y0, x0] * (1 - tx) + f[y0, x1] * tx
        bot = f[y1, x0] * (1 - tx) + f[y1, x1] * tx
        return (top * (1 - ty) + bot * ty).astype(np.float32)


class MeshWarpTool(_WarpBase, Tool):
    """Mesh warp: a grid over the image; drag the nodes and the image bends along.
    Shift + drag moves the whole row, Ctrl + drag the whole column."""
    cid, glyph = 0xd122, "mesh"
    edits_pixels = True
    context_menu = True
    tip = ("Versleep de knooppunten van het raster; de afbeelding buigt mee. Shift: hele rij, Ctrl: hele kolom. "
           "Herstellen zet het raster terug")

    def __init__(self, main):
        super().__init__(main)
        self.nodes = None
        self.drag = None

    def options(self):
        m = self.main
        return (spin(m, "mesh_cols", "Kolommen:", 1, 50) + spin(m, "mesh_rows", "Rijen:", 1, 50)
                + button("Herstellen", lambda: self.reset(m.canvas()))
                + button("Toepassen", lambda: self.finish(m.canvas())))

    def _grid0(self, d):
        cols, rows = self.o["mesh_cols"], self.o["mesh_rows"]
        xs = np.linspace(0, d.w, cols + 2)
        ys = np.linspace(0, d.h, rows + 2)
        return np.stack(np.meshgrid(xs, ys), axis=-1).astype(np.float32)  # (rows+2, columns+2, 2)

    def on_new_source(self, d):
        self.base = self._grid0(d)
        self.nodes = self.base.copy()

    def _ensure(self, cv):
        d = cv.doc
        self._warp_state(d)
        if self.nodes is None or self.nodes.shape != self._grid0(d).shape:
            self.on_new_source(d)

    def reset(self, cv):
        if cv is None:
            return
        self._ensure(cv)
        if np.any(self.nodes != self.base):
            cv.doc.push_undo("Maasvormig verwringen")
            self.nodes = self.base.copy()
            self._apply_mesh(cv.doc)
        cv.update()

    def finish(self, cv):
        """The current result becomes the new starting point (new, straight grid)."""
        if cv is None:
            return
        self._wkey = None
        self._ensure(cv)
        cv.update()

    def _hit(self, cv, pt):
        tol = 7 / cv.zoom
        d = np.hypot(self.nodes[..., 0] - pt.x(), self.nodes[..., 1] - pt.y())
        i, j = np.unravel_index(np.argmin(d), d.shape)
        return (i, j) if d[i, j] <= tol else None

    def press(self, cv, pt, ev):
        if ev.button() != LB:
            return
        self._ensure(cv)
        hit = self._hit(cv, pt)
        if hit is None:
            return
        cv.doc.push_undo("Maasvormig verwringen")
        self.drag = (hit, QPointF(pt), self.nodes.copy(), ev.modifiers())

    def move(self, cv, pt, ev):
        if not self.drag or not (ev.buttons() & LB):
            return
        (i, j), start, n0, mods = self.drag
        dx, dy = pt.x() - start.x(), pt.y() - start.y()
        self.nodes = n0.copy()
        if mods & SHIFT:
            self.nodes[i, :, 0] += dx
            self.nodes[i, :, 1] += dy
        elif mods & CTRL:
            self.nodes[:, j, 0] += dx
            self.nodes[:, j, 1] += dy
        else:
            self.nodes[i, j] += (dx, dy)
        cv.update()

    def release(self, cv, pt, ev):
        if not self.drag:
            return
        self.drag = None
        self._apply_mesh(cv.doc)
        cv.update()

    def _apply_mesh(self, d):
        """Draw each grid cell from its original rectangle to its new quadrilateral."""
        from PySide6.QtGui import QPainterPath, QPolygonF
        src = ops.rgba_to_qimage(self.src)
        out = new_image(d.w, d.h)
        p = QPainter(out)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        # each cell in sub-cells; their corners are distributed bilinearly over the cell, so that points along
        # a shared edge lie in the same place for both cells and lines run on smoothly
        S = 8
        b, n = self.base, self.nodes
        R, C = n.shape[:2]

        def bil(q, u, v):
            return (q[0] * (1 - u) + q[1] * u) * (1 - v) + (q[3] * (1 - u) + q[2] * u) * v

        for i in range(R - 1):
            for j in range(C - 1):
                c0 = [b[i, j], b[i, j + 1], b[i + 1, j + 1], b[i + 1, j]]
                c1 = [n[i, j], n[i, j + 1], n[i + 1, j + 1], n[i + 1, j]]
                if all(np.allclose(a_, b_) for a_, b_ in zip(c0, c1)):
                    r = QRectF(QPointF(*map(float, c0[0])), QPointF(*map(float, c0[2])))
                    p.drawImage(r, src, r)  # unchanged cell: directly
                    continue
                for si in range(S):
                    for sj in range(S):
                        uv = [(sj / S, si / S), ((sj + 1) / S, si / S), ((sj + 1) / S, (si + 1) / S), (sj / S, (si + 1) / S)]
                        q0 = QPolygonF([QPointF(*map(float, bil(c0, u, v))) for u, v in uv])
                        q1 = QPolygonF([QPointF(*map(float, bil(c1, u, v))) for u, v in uv])
                        t = QTransform()
                        if not QTransform.quadToQuad(q0, q1, t):
                            continue
                        clip = QPainterPath()
                        clip.addPolygon(q1)
                        clip.closeSubpath()
                        p.save()
                        p.setClipPath(clip)
                        p.setTransform(t)
                        r = q0.boundingRect().adjusted(-1, -1, 1, 1)
                        p.drawImage(r, src, r)
                        p.restore()
        p.end()
        layer = d.layer()
        paint_layer(layer, d.rect(), out, d.sel)
        self._wkey = (id(d), id(layer), layer.image.cacheKey(), d.w, d.h)
        d.changed.emit(d.rect())
        d.structureChanged.emit()

    def double_click(self, cv, pt, ev):
        pass

    def context_actions(self, cv):
        return [("Raster herstellen", lambda: self.reset(cv)), ("Raster toepassen", lambda: self.finish(cv))]

    def hover_cursor(self, cv, pt):
        if self.nodes is not None and self._hit(cv, pt) is not None:
            return Qt.CursorShape.SizeAllCursor
        return None

    def overlay(self, cv, p):
        self._ensure(cv)
        n = self.nodes
        R, C = n.shape[:2]
        tw = lambda i, j: cv.to_widget(QPointF(float(n[i, j, 0]), float(n[i, j, 1])))
        for col, wd in ((QColor(0, 0, 0, 160), 2.5), (QColor(255, 255, 255, 220), 1)):
            p.setPen(QPen(col, wd))
            for i in range(R):
                p.drawPolyline(QPolygonF([tw(i, j) for j in range(C)]))
            for j in range(C):
                p.drawPolyline(QPolygonF([tw(i, j) for i in range(R)]))
        p.setPen(QPen(QColor(0, 0, 0), 1))
        p.setBrush(QColor(255, 255, 255))
        for i in range(R):
            for j in range(C):
                q = tw(i, j)
                p.drawRect(QRectF(q.x() - 3, q.y() - 3, 6, 6))

    def key(self, cv, ev):
        if ev.key() == Qt.Key.Key_Escape:
            self.reset(cv)
            return True
        if ev.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.finish(cv)
            return True
        return False

    def deactivate(self):
        self.drag = None
