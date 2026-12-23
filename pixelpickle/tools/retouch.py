"""Retouch brushes, Scratch Remover and Clone Brush."""
import math

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPen, QPolygonF

from .. import imageops as ops
from ..document import paint_layer
from .base import LB, RB, Tool, check, combo, ipt, spin
from .paint import StrokeTool


class ScratchRemoverTool(Tool):
    """Scratch remover: drag a narrow frame over a scratch, hair or speck. On release the
    frame is filled with a smooth transition between the pixels on either side of the frame."""
    cid, glyph = 0xd082, "〰"
    tip = "Sleep een kader over een kras of haar; bij loslaten wordt het opgevuld vanuit de pixels ernaast"

    def __init__(self, main):
        super().__init__(main)
        self.a = self.b = None

    def options(self):
        m = self.main
        return (spin(m, "scratch_width", "Breedte:", 2, 100)
                + combo(m, "scratch_ends", "Uiteinden:", ["Recht", "Puntig"]))

    def press(self, cv, pt, ev):
        if ev.button() == LB:
            self.a = self.b = QPointF(pt)
            cv.update()

    def move(self, cv, pt, ev):
        if self.a is not None and ev.buttons() & LB:
            self.b = QPointF(pt)
            cv.update()

    def release(self, cv, pt, ev):
        if self.a is None:
            return
        self.b = QPointF(pt)
        a, b = self.a, self.b
        self.a = self.b = None
        if math.hypot(b.x() - a.x(), b.y() - a.y()) >= 1:
            self.remove(cv.doc, a, b)
        cv.update()

    def _frame(self, a, b):
        """Four corner points of the frame (for drawing)."""
        L = max(math.hypot(b.x() - a.x(), b.y() - a.y()), 1e-6)
        dx, dy = (b.x() - a.x()) / L, (b.y() - a.y()) / L
        nx, ny = -dy, dx
        h = self.o["scratch_width"] / 2
        if self.o["scratch_ends"] == 1:
            k = min(h, L / 2)
            return [a, QPointF(a.x() + dx * k + nx * h, a.y() + dy * k + ny * h),
                    QPointF(b.x() - dx * k + nx * h, b.y() - dy * k + ny * h), b,
                    QPointF(b.x() - dx * k - nx * h, b.y() - dy * k - ny * h),
                    QPointF(a.x() + dx * k - nx * h, a.y() + dy * k - ny * h)]
        return [QPointF(a.x() + nx * h, a.y() + ny * h), QPointF(b.x() + nx * h, b.y() + ny * h),
                QPointF(b.x() - nx * h, b.y() - ny * h), QPointF(a.x() - nx * h, a.y() - ny * h)]

    def remove(self, d, a, b):
        from ..effects.common import remap
        layer = d.layer()
        if layer.kind == "group" or layer.adjust is not None:
            return
        W = self.o["scratch_width"]
        h = W / 2
        L = math.hypot(b.x() - a.x(), b.y() - a.y())
        dx, dy = (b.x() - a.x()) / L, (b.y() - a.y()) / L
        nx, ny = -dy, dx
        pad = int(h + 4)
        r = QRectF(a, b).normalized().adjusted(-pad, -pad, pad, pad).toAlignedRect().intersected(d.rect())
        if r.isEmpty():
            return
        full = ops.qimage_to_rgba(layer.image)
        yy, xx = np.mgrid[r.y():r.bottom() + 1, r.x():r.right() + 1].astype(np.float32)
        px, py = xx + 0.5 - a.x(), yy + 0.5 - a.y()
        u = px * dx + py * dy               # along the scratch
        v = px * nx + py * ny               # across the scratch
        half = np.full_like(u, h)
        if self.o["scratch_ends"] == 1:     # pointed ends: the frame narrows toward the tips
            half = h * np.clip(np.minimum(u, L - u) / max(min(h, L / 2), 1e-6), 0, 1)
        inside = np.clip(half - np.abs(v) + 0.5, 0, 1) * ((u >= -0.5) & (u <= L + 0.5))
        if not inside.any():
            return
        # samples just outside the frame on either side, at the same spot along the scratch
        off = half + 1.5
        lx, ly = xx + (-off - v) * nx, yy + (-off - v) * ny
        rx, ry = xx + (off - v) * nx, yy + (off - v) * ny
        left = remap(full, lx, ly).astype(np.float32)
        right = remap(full, rx, ry).astype(np.float32)
        t = np.clip((v + off) / np.maximum(2 * off, 1e-6), 0, 1)[..., None]
        fillv = left * (1 - t) + right * t
        cur = full[r.y():r.bottom() + 1, r.x():r.right() + 1].astype(np.float32)
        out = cur + (fillv - cur) * inside[..., None]
        d.push_undo("Krasjes verwijderen")
        paint_layer(layer, r, ops.rgba_to_qimage(np.clip(np.rint(out), 0, 255)), d.sel)
        d.changed.emit(r)
        d.structureChanged.emit()

    def overlay(self, cv, p):
        if self.a is None or self.b is None or self.a == self.b:
            return
        pts = [cv.to_widget(q) for q in self._frame(self.a, self.b)]
        poly = QPolygonF(pts + [pts[0]])
        p.setBrush(Qt.BrushStyle.NoBrush)
        for col, wd in ((QColor(0, 0, 0), 3), (QColor(255, 255, 255), 1)):
            p.setPen(QPen(col, wd))
            p.drawPolyline(poly)

    def deactivate(self):
        self.a = self.b = None

    leave_image = deactivate


# ---------------------------------------------------------------- pixel brushes
class PixelBrush(StrokeTool):
    """Brush that edits pixels per stamp with NumPy (retouching, cloning, erasers)."""
    keep_alpha = True
    snapshot = False  # effect computed on the layer as it was at the start of the stroke (see below)
    pad = 0           # extra margin around the stamp for filters that need neighbors

    def options(self):
        w = self.brush_options()
        if self.snapshot:
            w += check(self.main, "continuous", "Doorlopend")
        return w

    def begin(self, cv, pt):
        self.make_stamp()
        if self.snapshot:
            # like the original: without "Doorlopend" (Continuous) the effect works once per stroke; going back
            # and forth does not stack it (otherwise filters such as sharpen would blow themselves up)
            self.snap = ops.qimage_to_rgba(cv.doc.layer().image)
            self.wmax = np.zeros(self.snap.shape[:2], np.float32)

    def end(self, cv):
        self.snap = self.wmax = None

    snap = wmax = None

    def _filtered(self, src_img, r, full, c, d):
        """Effect on area r, computed with a margin around it so filters are correct at the edge."""
        rp = r.adjusted(-self.pad, -self.pad, self.pad, self.pad).intersected(d.rect())
        if isinstance(src_img, np.ndarray):
            region = src_img[rp.y():rp.bottom() + 1, rp.x():rp.right() + 1].astype(np.float32)
        else:
            region = ops.qimage_to_rgba(src_img.copy(rp)).astype(np.float32)
        new = self.op(region, rp, full, c)
        if new is None:
            return None
        ox, oy = r.x() - rp.x(), r.y() - rp.y()
        return new[oy:oy + r.height(), ox:ox + r.width()]

    def dab(self, cv, c):
        d = cv.doc
        full = self.stamp_rect(c)
        r = full.intersected(d.rect())
        if r.isEmpty():
            return
        w = self.dab_weights(r, full) * (self.o["opacity"] / 100)
        if not w.any():
            return
        layer = d.layer()
        if self.snap is not None and self.snap.shape[:2] != (d.h, d.w):
            self.snap = self.wmax = None  # layer changed size during the stroke
        if self.snapshot and not self.o.get("continuous", False) and self.snap is not None:
            base = self.snap[r.y():r.bottom() + 1, r.x():r.right() + 1].astype(np.float32)
            new = self._filtered(self.snap, r, full, c, d)
            if new is None:
                return
            wm = np.maximum(self.wmax[r.y():r.bottom() + 1, r.x():r.right() + 1], w)
            self.wmax[r.y():r.bottom() + 1, r.x():r.right() + 1] = wm
            out = self._mix(base, new, wm[..., None])
            paint_layer(layer, r, ops.rgba_to_qimage(np.clip(np.rint(out), 0, 255)), d.sel)
            self.dirty = self.dirty.united(r)
            return
        arr = ops.qimage_to_rgba(layer.image.copy(r))
        new = self._filtered(layer.image, r, full, c, d) if self.snapshot else self.op(arr.astype(np.float32), r, full, c)
        if new is None:
            return
        if self.snapshot:  # "Doorlopend" (Continuous): builds up gradually with each stamp
            w = w * 0.25
        out = self._mix(arr, new, w[..., None])
        paint_layer(layer, r, ops.rgba_to_qimage(np.clip(np.rint(out), 0, 255)), d.sel)
        self.dirty = self.dirty.united(r)

    def _mix(self, old, new, w):
        """From old to new by weight w (0..1)."""
        if self.keep_alpha:
            out = old + (new - old) * w
            out[..., 3] = old[..., 3]
            return out
        # the opacity changes too: weigh the colors by it, so the color of a transparent pixel does not show
        a0, a1 = old[..., 3:4] * (1 - w), new[..., 3:4] * w
        alpha = a0 + a1
        rgb = (old[..., :3] * a0 + new[..., :3] * a1) / np.maximum(alpha, 1e-6)
        return np.concatenate([np.where(alpha > 1e-6, rgb, old[..., :3]), alpha], axis=-1)

    def op(self, arr, r, full, c):
        return None


def _hsl_op(arr, fn):
    h, s, l = ops.rgb_to_hsl(arr[..., :3])
    h, s, l = fn(h, s, l)
    out = arr.copy()
    out[..., :3] = ops.hsl_to_rgb(h, np.clip(s, 0, 1), np.clip(l, 0, 1))
    return out


class LightenDarkenTool(PixelBrush):
    snapshot = True
    cid, glyph = 0xd0a1, "◐"
    tip = "Slepen: lichter maken, rechts slepen: donkerder maken"

    def op(self, a, *_):
        k = -0.2 if self.right else 0.2  # per stroke (without "Doorlopend" it does not stack up)
        return _hsl_op(a, lambda h, s, l: (h, s, l + k))


class DodgeTool(PixelBrush):
    snapshot = True
    cid, glyph = 0xd0a2, "◯"
    tip = "Tegenhouden: lichtere details naar voren halen. Rechts: doordrukken"

    def op(self, a, *_):
        g = 1.4 if self.right else 0.7
        out = a.copy()
        out[..., :3] = 255 * (a[..., :3] / 255) ** g
        return out


class BurnTool(DodgeTool):
    cid, glyph = 0xd0a3, "●"
    tip = "Doordrukken: gebieden donkerder maken. Rechts: tegenhouden"

    def op(self, a, *_):
        self.right = not self.right
        try:
            return super().op(a)
        finally:
            self.right = not self.right


class SmudgeTool(PixelBrush):
    cid, glyph = 0xd0a4, "☝"
    tip = "Uitsmeren: neemt kleuren mee terwijl je sleept. Rechts: verspreiden zonder nieuwe kleur op te nemen"
    pickup = True

    def begin(self, cv, pt):
        super().begin(cv, pt)
        self.load = None

    def op(self, a, r, full, c):
        pick = self.pickup != self.right
        if self.load is None or self.load.shape != a.shape:
            self.load = a.copy()
            return None
        out = self.load.copy()
        if pick:
            self.load = self.load * 0.5 + a * 0.5
        return out

    def dab(self, cv, c):
        super().dab(cv, c)
        if self.load is not None and self.pickup != self.right:
            # take up the new pixels for the next stamp
            r = self.stamp_rect(c).intersected(cv.doc.rect())
            cur = ops.qimage_to_rgba(cv.doc.layer().image.copy(r)).astype(np.float32)
            if cur.shape == self.load.shape:
                self.load = self.load * 0.6 + cur * 0.4


class PushTool(SmudgeTool):
    cid, glyph = 0xd0a5, "👉"
    tip = "Verspreiden: duwt pixels zonder nieuwe kleuren op te nemen. Rechts: uitsmeren"
    pickup = False


class SoftenTool(PixelBrush):
    snapshot = True
    pad = 3
    cid, glyph = 0xd0a6, "◌"
    tip = "Verzachten bij slepen, rechts slepen: verscherpen"
    sharpen = False

    def op(self, a, *_):
        al = a[..., 3:4]
        weight = ops.box_blur(al, 1, passes=1)  # transparent neighbors do not count
        blur = np.where(weight > 1e-6, ops.box_blur(a * al, 1, passes=1) / np.maximum(weight, 1e-6), a)
        if self.sharpen != self.right:
            out = a + (a - blur) * 1.0
            out[..., 3] = a[..., 3]
            return np.clip(out, 0, 255)
        return blur


class SharpenTool(SoftenTool):
    cid, glyph = 0xd0a7, "◉"
    tip = "Verscherpen bij slepen, rechts slepen: verzachten"
    sharpen = True


class EmbossTool(PixelBrush):
    cid, glyph = 0xd0a8, "▦"
    tip = "Bosseleren: reliëfeffect waar je sleept"
    snapshot = True
    pad = 2

    def op(self, a, *_):
        # per channel (like the original): gray relief with colored edges where the channels differ
        p = np.pad(a[..., :3], ((1, 1), (1, 1), (0, 0)), mode="edge")
        out = a.copy()
        out[..., :3] = np.clip(128 + (p[2:, 2:] - p[:-2, :-2]), 0, 255)
        return out


class SaturationTool(PixelBrush):
    snapshot = True
    cid, glyph = 0xd0a9, "🌈"
    tip = "Slepen: kleuren levendiger, rechts slepen: minder levendig"

    def op(self, a, *_):
        k = -0.3 if self.right else 0.3
        return _hsl_op(a, lambda h, s, l: (h, s + k, l))


class HueTool(PixelBrush):
    snapshot = True
    cid, glyph = 0xd0aa, "🎨"
    tip = "Slepen: kleurtoon omhoog, rechts slepen: kleurtoon omlaag"

    def op(self, a, *_):
        k = -0.06 if self.right else 0.06
        return _hsl_op(a, lambda h, s, l: (h + k, s, l))


class _NoBuildUp:
    """Does not build up even across multiple strokes: as long as nobody else changes the layer, subsequent
    strokes start from the same original pixels (and their highest strength so far)."""

    def begin(self, cv, pt):
        layer = cv.doc.layer()
        keep = getattr(self, "_keep", None)
        if (not self.o.get("continuous", False) and keep is not None
                and keep[0] == (id(cv.doc), id(layer), layer.image.cacheKey())):
            self.make_stamp()
            self.snap, self.wmax = keep[1], keep[2]
            return
        super().begin(cv, pt)

    def end(self, cv):
        layer = cv.doc.layer()
        if self.snap is not None:
            self._keep = ((id(cv.doc), id(layer), layer.image.cacheKey()), self.snap, self.wmax)
        super().end(cv)


class ChangeToTargetTool(_NoBuildUp, PixelBrush):
    snapshot = True
    ctrl_picks = True
    cid, glyph = 0xd0ab, "🎯"
    tip = "Naar doel overgaan: kleurt pixels naar de voorgrondkleur met behoud van detail (rechts: achtergrondkleur)"

    def options(self):
        return (self.brush_options() + combo(self.main, "target_mode", "Modus:", ["Kleur", "Kleurtoon", "Verzadiging", "Lichtheid"])
                + check(self.main, "continuous", "Doorlopend"))

    def op(self, a, *_):
        t = self.main.bg if self.right else self.main.fg
        th, ts, tl = t.hslHueF(), t.hslSaturationF(), t.lightnessF()
        th = max(th, 0)
        mode = self.o["target_mode"]
        k = 1.0  # all the way to the target; the opacity determines the strength

        def fn(h, s, l):
            if mode in (0, 1):
                dh = ((th - h + 0.5) % 1) - 0.5
                h = h + dh * k
            if mode in (0, 2):
                s = s + (ts - s) * k
            if mode == 3:
                l = l + (tl - l) * k
            return h, s, l
        return _hsl_op(a, fn)


class ColorReplacerTool(PixelBrush):
    cid, glyph = 0xd0ac, "🔁"
    ctrl_picks = True
    tip = "Vervangt de achtergrondkleur door de voorgrondkleur waar je sleept (rechts: andersom)"

    def options(self):
        return self.brush_options() + spin(self.main, "tolerance", "Tolerantie:", 0, 200)

    def op(self, a, *_):
        src, dst = (self.main.fg, self.main.bg) if self.right else (self.main.bg, self.main.fg)
        s = np.array([src.red(), src.green(), src.blue()], np.float32)
        diff = np.abs(a[..., :3] - s).max(axis=-1)
        m = diff <= self.o["tolerance"] * 1.275
        out = a.copy()
        out[m, 0], out[m, 1], out[m, 2] = dst.red(), dst.green(), dst.blue()
        return out


class BackgroundEraserTool(PixelBrush):
    cid, glyph = 0xd0c0, "🧽"
    tip = "Wist alleen pixels die lijken op de kleur onder het midden van het penseel"
    keep_alpha = False

    def options(self):
        return (self.brush_options() + spin(self.main, "tolerance", "Tolerantie:", 0, 200)
                + combo(self.main, "bg_sampling", "Bemonstering:", ["Doorlopend", "Eenmaal"]))

    def begin(self, cv, pt):
        super().begin(cv, pt)
        self.sample = None

    def op(self, a, r, full, c):
        x, y = ipt(c)
        if not cv_contains(r, x, y):
            return None
        if self.sample is None or self.o["bg_sampling"] == 0:
            self.sample = a[y - r.y(), x - r.x(), :3].copy()
        diff = np.abs(a[..., :3] - self.sample).max(axis=-1)
        tol = max(1.0, self.o["tolerance"] * 1.275)
        sim = np.clip(1 - (diff - tol * 0.6) / (tol * 0.4 + 1e-6), 0, 1)
        out = a.copy()
        out[..., 3] = a[..., 3] * (1 - sim)
        return out


def cv_contains(r, x, y):
    return r.x() <= x < r.x() + r.width() and r.y() <= y < r.y() + r.height()


class CloneTool(PixelBrush):
    cid, glyph = 0xd081, "⎘"
    tip = "Rechtsklik: bron kiezen. Daarna slepen om de bron over te schilderen"
    keep_alpha = False

    def __init__(self, main):
        super().__init__(main)
        self.source = None
        self.offset = None

    def options(self):
        return (self.brush_options() + check(self.main, "clone_aligned", "Uitgelijnde modus")
                + check(self.main, "sample_merged", "Alle lagen gebruiken"))

    def press(self, cv, pt, ev):
        if ev.button() == RB:
            if self.active:  # finish a running stroke properly first
                self.active = False
                self.last_pt = self.prev
                self.end(cv)
                cv.doc.structureChanged.emit()
            self.source = QPointF(pt)
            self.offset = None
            self.main.statusBar().showMessage("Kloonbron ingesteld.", 2500)
            cv.update()
            return
        if self.source is None:
            self.main.statusBar().showMessage("Kies eerst een bron met de rechtermuisknop.", 4000)
            return
        if self.offset is None or not self.o["clone_aligned"]:
            self.offset = QPointF(self.source.x() - pt.x(), self.source.y() - pt.y())
        super().press(cv, pt, ev)

    def begin(self, cv, pt):
        super().begin(cv, pt)
        self.right = False
        self.src_img = QImage(cv.cache if self.o["sample_merged"] else cv.doc.layer().image)

    def op(self, a, r, full, c):
        if self.offset is None:
            return None
        sr = r.translated(round(self.offset.x()), round(self.offset.y()))
        src = ops.qimage_to_rgba(self.src_img.copy(sr)).astype(np.float32)
        have = sr.intersected(self.src_img.rect()).translated(-sr.topLeft())
        out = a.astype(np.float32)  # nothing to clone beyond the edge of the source: leave that as it is
        if not have.isEmpty():
            part = (slice(have.top(), have.bottom() + 1), slice(have.left(), have.right() + 1))
            out[part] = src[part]
        return out

    def overlay(self, cv, p):
        super().overlay(cv, p)
        if self.source is None:
            return
        # at the source a circle the size of the brush that follows along, so you can see what will be cloned
        # (and what will "arrive"); with aligned cloning also for the next stroke
        src = self.source
        follow = self.offset is not None and cv.mouse_doc is not None and (self.active or self.o["clone_aligned"])
        if follow:
            src = QPointF(cv.mouse_doc.x() + self.offset.x(), cv.mouse_doc.y() + self.offset.y())
        c = cv.to_widget(src)
        r = max(3.0, self.o["size"] * cv.zoom / 2)
        p.save()
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.translate(c)
        p.rotate(self.o["rotation"])
        p.scale(1, self.o["thickness"] / 100)
        for col, style in ((QColor(0, 0, 0, 200), Qt.PenStyle.SolidLine), (QColor(255, 255, 255, 230), Qt.PenStyle.DashLine)):
            p.setPen(QPen(col, 1.2, style))
            if self.o["brush_shape"] == 1:
                p.drawRect(QRectF(-r, -r, 2 * r, 2 * r))
            else:
                p.drawEllipse(QPointF(0, 0), r, r)
        p.restore()
        # small cross in the middle of the source
        for col, w_ in ((QColor(0, 0, 0), 3), (QColor(255, 255, 255), 1)):
            p.setPen(QPen(col, w_))
            p.drawLine(c + QPointF(-5, 0), c + QPointF(5, 0))
            p.drawLine(c + QPointF(0, -5), c + QPointF(0, 5))
