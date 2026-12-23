"""Stroke base class and the Paint Brush, Airbrush and Eraser tools."""
import math

import numpy as np
from PySide6.QtCore import QPointF, QRect, QRectF, Qt, QTimer
from PySide6.QtGui import QBrush, QColor, QImage, QPainter, QPen, QRadialGradient
from PySide6.QtWidgets import QApplication

from .. import imageops as ops
from ..document import CM, TOOL_BLEND_MODES, blend_onto, new_image, paint_layer
from .base import CTRL, LB, RB, SHIFT, Tool, combo, spin, tool_cursor


class StrokeTool(Tool):
    """Base for all brushes: stamps at equal distances along the mouse movement."""
    wants_cursor_overlay = True

    def __init__(self, main):
        super().__init__(main)
        self.active = False
        self.last_pt = None

    def brush_options(self, opacity=True, blend=False):
        m = self.main
        from .. import userdata
        w = (combo(m, "brush_shape", "Vorm:", ["Rond", "Vierkant"] + userdata.brush_names()) + spin(m, "size", "Grootte:", 1, 999)
             + spin(m, "hardness", "Hardheid:", 0, 100) + spin(m, "step", "Stap:", 1, 200)
             + spin(m, "density", "Dichtheid:", 1, 100) + spin(m, "thickness", "Dikte:", 1, 100)
             + spin(m, "rotation", "Rotatie:", 0, 359))
        if opacity:
            w += spin(m, "opacity", "Dekking:", 1, 100)
        if blend:
            w += combo(m, "blend", "Mengmodus:", [b[0] for b in TOOL_BLEND_MODES])
        return w

    def options(self):
        return self.brush_options()

    # -- stamp
    def make_stamp(self, color=QColor(255, 255, 255)):
        o = self.o
        size = o["size"]
        s = int(math.ceil(size)) + 2
        img = new_image(s, s)
        p = QPainter(img)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.translate(s / 2, s / 2)
        p.rotate(o["rotation"])
        p.scale(1, o["thickness"] / 100)
        r = size / 2
        hard = o["hardness"] / 100
        p.setPen(Qt.PenStyle.NoPen)
        tip = self._custom_tip(o["brush_shape"])
        if tip is not None:  # custom brush: the brush tip scaled to the size (aspect ratio is kept)
            th, tw = tip.shape
            k = size / max(th, tw)
            g = np.ascontiguousarray(np.clip(tip * 255, 0, 255).astype(np.uint8))
            mask = QImage(g.data, tw, th, g.strides[0], QImage.Format.Format_Alpha8).copy()
            col = QImage(tw, th, QImage.Format.Format_ARGB32_Premultiplied)
            col.fill(color)
            q = QPainter(col)
            q.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationIn)
            q.drawImage(0, 0, mask)
            q.end()
            p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            p.drawImage(QRectF(-tw * k / 2, -th * k / 2, tw * k, th * k), col)
        elif o["brush_shape"] == 1:
            p.fillRect(QRectF(-r, -r, size, size), color)
        elif hard >= 0.99 or size <= 2:
            p.setBrush(color)
            p.drawEllipse(QPointF(0, 0), max(r, 0.5), max(r, 0.5))
        else:
            g = QRadialGradient(QPointF(0, 0), r)
            c1 = QColor(color)
            c1.setAlpha(0)
            g.setColorAt(0, color)
            g.setColorAt(hard, color)
            g.setColorAt(1, c1)
            p.setBrush(QBrush(g))
            p.drawEllipse(QPointF(0, 0), r, r)
        p.end()
        self.stamp = img
        self.stamp_size = s
        self.weights = ops.qimage_to_rgba(img)[..., 3].astype(np.float32) / 255

    def _custom_tip(self, index):
        """Brush tip of a custom brush (shape 2 and up), or None."""
        if index < 2:
            return None
        from .. import userdata
        names = userdata.brush_names()
        if index - 2 >= len(names):
            return None
        cache = self.__dict__.setdefault("_tips", {})
        if names[index - 2] not in cache:
            cache[names[index - 2]] = userdata.load_brush(names[index - 2])
        return cache[names[index - 2]]

    def stamp_rect(self, c):
        s = self.stamp_size
        return QRect(int(round(c.x() - s / 2)), int(round(c.y() - s / 2)), s, s)

    def dab_weights(self, rect, full):
        """Weights (0..1) for the part of the stamp that falls inside the image."""
        w = self.weights[rect.y() - full.y(): rect.y() - full.y() + rect.height(),
                         rect.x() - full.x(): rect.x() - full.x() + rect.width()]
        if self.o["density"] < 100:
            w = w * (np.random.rand(*w.shape) < self.o["density"] / 100)
        return w

    # -- course of a stroke
    # Ctrl held: temporarily an eyedropper (left foreground color, right background color), as is customary
    ctrl_picks = False

    def hover_cursor(self, cv, pt):
        if self.ctrl_picks and QApplication.keyboardModifiers() & CTRL:
            return tool_cursor("💧")
        return None

    def press(self, cv, pt, ev):
        if ev.button() not in (LB, RB):
            return
        if self.ctrl_picks and ev.modifiers() & CTRL:
            self.main.tools[0xd030].pick(cv, pt, ev.button() == LB)
            return
        self.right = ev.button() == RB
        self.cv = cv
        cv.doc.push_undo(self.name)
        self.active = True
        self._stroke_size = cv.doc.layer().image.size()
        self.dirty = QRect()
        self.begin(cv, pt)
        start = self.last_pt if (ev.modifiers() & SHIFT and self.last_pt is not None) else pt
        self.prev = start
        self.carry = 0.0
        self.dab(cv, start)
        if start is not pt:
            self.line(cv, start, pt)
        self.flush(cv)

    def move(self, cv, pt, ev):
        if not self.active:
            return
        if cv is not getattr(self, "cv", None) or cv.doc.layer().image.size() != self._stroke_size:
            # other image or layer of a different size (e.g. after switching or undoing): stop the stroke
            self.active = False
            self.end(cv)
            return
        if ev.buttons() & (LB | RB):
            self.line(cv, self.prev, pt)
            self.flush(cv)

    def release(self, cv, pt, ev):
        if not self.active:
            return
        self.active = False
        self.last_pt = self.prev
        self.end(cv)
        (self.cv or cv).doc.structureChanged.emit()

    def deactivate(self):
        if self.active:  # the release of the mouse button will go to another tool or image
            self.release(self.cv, self.prev, None)

    leave_image = deactivate

    def line(self, cv, a, b):
        spacing = max(0.5, self.o["size"] * self.o["step"] / 100)
        dx, dy = b.x() - a.x(), b.y() - a.y()
        dist = math.hypot(dx, dy)
        t = spacing - self.carry
        while t <= dist:
            self.dab(cv, QPointF(a.x() + dx * t / dist, a.y() + dy * t / dist))
            t += spacing
        self.carry = dist - (t - spacing)
        self.prev = b

    def flush(self, cv):
        if not self.dirty.isEmpty():
            cv.doc.changed.emit(self.dirty)
            self.dirty = QRect()

    def begin(self, cv, pt): pass
    def dab(self, cv, c): pass
    def end(self, cv): pass

    def overlay(self, cv, p):
        if cv.mouse_doc is None:
            return
        c = cv.to_widget(cv.mouse_doc)
        r = self.o["size"] * cv.zoom / 2
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.save()
        p.translate(c)
        p.rotate(self.o["rotation"])
        p.scale(1, self.o["thickness"] / 100)
        for col, rr in ((QColor(0, 0, 0, 160), r + 0.5), (QColor(255, 255, 255, 160), r - 0.5)):
            p.setPen(QPen(col, 0))
            if self.o["brush_shape"] == 1:
                p.drawRect(QRectF(-rr, -rr, 2 * rr, 2 * rr))
            else:
                p.drawEllipse(QPointF(0, 0), rr, rr)
        p.restore()


class PaintBrushTool(StrokeTool):
    cid, glyph = 0xd091, "🖌"
    ctrl_picks = True
    tip = "Schilder met de voorgrondkleur (rechts: achtergrondkleur). Shift+klik: rechte lijn vanaf vorige punt"
    erase = False

    def options(self):
        return self.brush_options(blend=not self.erase)

    def begin(self, cv, pt):
        d = cv.doc
        color = QColor(self.main.bg if self.right else self.main.fg)
        self.make_stamp(color)
        self.base = QImage(d.layer().image)
        self.stroke = new_image(d.w, d.h)
        self.mat_img = None if self.erase else self.material_layer(cv)

    def _variance(self):
        """Brush variance (palette): (scale, opacity, rotation, shift x, y) for this stamp, or None."""
        m = self.main.opts
        vs, vo, vr, vp = (m.get(k, 0) for k in ("var_size", "var_opacity", "var_rotation", "var_spread"))
        if not (vs or vo or vr or vp):
            return None
        import random
        size = self.o["size"]
        return (max(0.05, 1 - random.random() * vs / 100), 1 - random.random() * vo / 100,
                (random.random() * 2 - 1) * 180 * vr / 100,
                (random.random() * 2 - 1) * size * vp / 100, (random.random() * 2 - 1) * size * vp / 100)

    def dab(self, cv, c):
        var = self._variance() if self.o["density"] >= 100 else None
        if var is not None:  # stamp with random deviation
            sc, op, rot, dx, dy = var
            cc = QPointF(c.x() + dx, c.y() + dy)
            s = self.stamp_size
            reach = int(s * 0.75) + 2  # rotated, the stamp can reach a bit further
            r = QRect(int(cc.x()) - reach, int(cc.y()) - reach, 2 * reach, 2 * reach).intersected(cv.doc.rect())
            if r.isEmpty():
                return
            p = QPainter(self.stroke)
            p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            p.translate(cc)
            p.rotate(rot)
            p.scale(sc, sc)
            p.setOpacity(op)
            p.drawImage(QPointF(-s / 2, -s / 2), self.stamp)
            p.end()
            self.compose(cv, r)
            return
        full = self.stamp_rect(c)
        r = full.intersected(cv.doc.rect())
        if r.isEmpty():
            return
        p = QPainter(self.stroke)
        if self.o["density"] < 100:
            st = self.stamp.copy(r.translated(-full.x(), -full.y()))
            m = (np.random.rand(r.height(), r.width()) < self.o["density"] / 100).astype(np.uint8) * 255
            q = QPainter(st)
            q.setCompositionMode(CM.CompositionMode_DestinationIn)
            q.drawImage(0, 0, ops.mask_to_qimage(m))
            q.end()
            p.drawImage(r.topLeft(), st)
        else:
            p.drawImage(full.topLeft(), self.stamp)
        p.end()
        self.compose(cv, r)

    def compose(self, cv, r):
        d = cv.doc
        local = self.base.copy(r)
        if self.erase:
            p = QPainter(local)
            p.setCompositionMode(CM.CompositionMode_DestinationOut)
            p.setOpacity(self.o["opacity"] / 100)
            p.drawImage(QPointF(0, 0), self.stroke, QRectF(r))
            p.end()
        elif self.mat_img is not None:
            blend_onto(local, self.colored(self.stroke.copy(r), r), self.o["blend"], self.o["opacity"] / 100,
                       None, r.topLeft())
        else:
            blend_onto(local, self.stroke, self.o["blend"], self.o["opacity"] / 100, r, r.topLeft())
        paint_layer(d.layer(), r, local, d.sel)
        self.dirty = self.dirty.united(r)

    def end(self, cv):
        self.base = self.stroke = self.mat_img = None

    mat_img = None

    def material_layer(self, cv):
        """Gradient/pattern for this stroke, over the selection or otherwise the whole image."""
        d = cv.doc
        fg = not self.right
        if self.main.material(fg) is None:
            return None
        span = d.selection_bbox() if d.sel is not None else d.rect()
        return self.main.material_image(fg, d.rect(), span)

    def colored(self, alpha_img, r):
        """The material at area r, with the opacity of alpha_img (same size as r)."""
        out = self.mat_img.copy(r)
        p = QPainter(out)
        p.setCompositionMode(CM.CompositionMode_DestinationIn)
        p.drawImage(0, 0, alpha_img)
        p.end()
        return out


class AirbrushTool(PaintBrushTool):
    cid, glyph = 0xd092, "💨"
    tip = "Spuit verf: hoe langer je op één plek blijft, hoe meer verf. Rechts: achtergrondkleur"

    def options(self):
        return self.brush_options(blend=True) + spin(self.main, "rate", "Snelheid:", 0, 50)

    def begin(self, cv, pt):
        color = QColor(self.main.bg if self.right else self.main.fg)
        self.make_stamp(color)
        self.mat_img = self.material_layer(cv)
        self.timer = QTimer()
        self.timer.timeout.connect(self._tick)
        if self.o["rate"] > 0:
            self.timer.start(max(15, 600 // self.o["rate"]))

    def _tick(self):
        if self.active:
            self.dab(self.cv, self.prev)
            self.flush(self.cv)

    def dab(self, cv, c):
        d = cv.doc
        full = self.stamp_rect(c)
        r = full.intersected(d.rect())
        if r.isEmpty():
            return
        local = d.layer().image.copy(r)
        src = new_image(r.width(), r.height())
        p = QPainter(src)
        p.drawImage(QPointF(full.x() - r.x(), full.y() - r.y()), self.stamp)
        p.end()
        if self.mat_img is not None:
            src = self.colored(src, r)
        blend_onto(local, src, self.o["blend"], self.o["opacity"] / 100 * 0.35, None, r.topLeft())
        paint_layer(d.layer(), r, local, d.sel)
        self.dirty = self.dirty.united(r)

    def end(self, cv):
        self.timer.stop()
        self.mat_img = None


class EraserTool(PaintBrushTool):
    cid, glyph = 0xd0b0, "⌫"
    ctrl_picks = False  # the eraser has no color
    tip = "Wis pixels naar transparant"
    erase = True
