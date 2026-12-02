"""Flood Fill and Color Changer tools."""
import numpy as np
from PySide6.QtGui import QColor, QImage, QPainter

from .. import imageops as ops
from ..document import CM, TOOL_BLEND_MODES, blend_onto, new_image, paint_layer
from .base import LB, Tool, check, combo, ipt, spin


class FillTool(Tool):
    cid, glyph = 0xd0d1, "🪣"
    tip = "Klik: vullen met voorgrondkleur, rechtsklik: met achtergrondkleur"

    def options(self):
        m = self.main
        # order: Match mode, Tolerance, Use all layers, Blend mode, Opacity
        return (combo(m, "match_mode", "Overeenkomstmodus:", ops.MATCH_MODES)
                + spin(m, "tolerance", "Tolerantie:", 0, 200) + check(m, "sample_merged", "Alle lagen gebruiken")
                + combo(m, "blend", "Mengmodus:", [b[0] for b in TOOL_BLEND_MODES])
                + spin(m, "opacity", "Dekking:", 1, 100))

    contiguous_opt = False  # a flood fill always fills contiguously

    def region(self, cv, pt):
        d = cv.doc
        x, y = ipt(pt)
        if not d.rect().contains(x, y):
            return None, None
        if d.sel is not None and d.sel.pixelColor(x, y).alpha() == 0:
            return None, None
        src = cv.cache if self.o["sample_merged"] else d.layer().image
        mask = ops.region_mask2(ops.qimage_to_rgba(src), x, y, self.o["tolerance"],
                                self.o["contiguous"] if self.contiguous_opt else True, self.o["match_mode"])
        m8 = mask.astype(np.uint8) * 255
        if d.sel is not None:
            m8 = np.minimum(m8, ops.qimage_to_mask(d.sel))
        r = ops.mask_bbox(m8 > 0)
        return (None, None) if r.isEmpty() else (m8, r)

    def press(self, cv, pt, ev):
        m8, r = self.region(cv, pt)
        if m8 is None:
            return
        d = cv.doc
        layer = d.layer()
        fg = ev.button() == LB
        color = QColor(self.main.fg if fg else self.main.bg)
        local = layer.image.copy(r)
        # gradient/pattern: runs over the filled area
        fill = self.main.material_image(fg, r) or new_image(r.width(), r.height(), color)
        blend_onto(local, fill, self.o["blend"], self.o["opacity"] / 100, None, r.topLeft())
        d.push_undo("Vlakvulling")
        paint_layer(layer, r, local, ops.mask_to_qimage(m8))
        d.changed.emit(r)
        d.structureChanged.emit()


class ColorChangerTool(FillTool):
    """Click on a color: all similar colors in the layer (or the selection) get the foreground color, while
    preserving light and shadow. Lightness only counts half when comparing, so the
    shadow sides of the same object are included too; "Randzachtheid" (Edge softness) lets the change fade out
    gradually."""
    cid, glyph = 0xd0d2, "🖍"
    tip = "Klik op een kleur om die overal in de laag te veranderen in de voorgrondkleur, met behoud van schaduw (rechts: achtergrondkleur)"

    def options(self):
        m = self.main
        return (spin(m, "cc_tolerance", "Tolerantie:", 0, 200) + spin(m, "cc_softness", "Randzachtheid:", 0, 100)
                + check(m, "cc_contiguous", "Aaneengesloten") + spin(m, "opacity", "Dekking:", 1, 100))

    @staticmethod
    def weights(a, ref, tol, soft):
        """Weight 0..1 per pixel: how closely the color resembles ref. Mostly the hue is looked at
        (rgb divided by the sum, independent of brightness); lightness only counts slightly, so light and shadow
        of the same object change together."""
        def chroma(c):
            c = c[..., :3] + 10.0  # almost black: do not let the hue jump because of noise
            return c / c.sum(axis=-1, keepdims=True)
        def luma(c):
            return c[..., 0] * 0.299 + c[..., 1] * 0.587 + c[..., 2] * 0.114
        dc = np.abs(chroma(a) - chroma(ref)).sum(axis=-1) * 255
        dist = dc + np.abs(luma(a) - luma(ref)) * 0.15
        t = tol * 0.4
        s = 1.0 + soft * 0.01 * max(t, 15.0)
        return np.clip(1 - (dist - t) / s, 0, 1).astype(np.float32)

    def press(self, cv, pt, ev):
        d = cv.doc
        x, y = ipt(pt)
        if not d.rect().contains(x, y) or (d.sel is not None and d.sel.pixelColor(x, y).alpha() == 0):
            return
        if not self.main.ensure_raster():
            return
        layer = d.layer()
        a = ops.qimage_to_rgba(layer.image).astype(np.float32)
        ref = a[y, x, :3].copy()
        w = self.weights(a, ref, self.o["cc_tolerance"], self.o["cc_softness"])
        if self.o["cc_contiguous"]:
            w = w * ops.connected(w > 0, x, y)
        if d.sel is not None:
            w = w * (ops.qimage_to_mask(d.sel).astype(np.float32) / 255)
        r = ops.mask_bbox(w > 0)
        if r.isEmpty():
            return
        sl = (slice(r.y(), r.y() + r.height()), slice(r.x(), r.x() + r.width()))
        a, w = a[sl], w[sl]
        t = self.main.fg if ev.button() == LB else self.main.bg
        _, _, l0 = ops.rgb_to_hsl(ref[None, None, :])
        th, ts, tl = max(0, t.hslHueF()), t.hslSaturationF(), t.lightnessF()
        _, _, l = ops.rgb_to_hsl(a[..., :3])
        l2 = np.clip(l + (tl - float(l0[0, 0])), 0, 1)
        out = a.copy()
        out[..., :3] = ops.hsl_to_rgb(np.full_like(l, th), np.full_like(l, ts), l2)
        k = (w * (self.o["opacity"] / 100))[..., None]
        res = a + (out - a) * k
        res[..., 3] = a[..., 3]
        d.push_undo("Kleurwisselaar")
        img = QImage(layer.image)
        p = QPainter(img)
        p.setCompositionMode(CM.CompositionMode_Source)
        p.drawImage(r.topLeft(), ops.rgba_to_qimage(np.clip(res, 0, 255)))
        p.end()
        layer.image = img
        d.changed.emit(r)
        d.structureChanged.emit()
