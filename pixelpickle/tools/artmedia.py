"""Art media tools: chalk, pastel, crayon, coloured pencil, oil brush, marker and palette knife."""
import math

import numpy as np
from PySide6.QtGui import QColor, QImage, QPainter

from .. import imageops as ops
from ..document import TOOL_BLEND_MODES, new_image
from .base import _AliasOpts, spin
from .paint import PaintBrushTool


_GRAIN = {}


def paper_grain(kind, n=256):
    """Seamless paper grain (0..1) for chalk, pastel, crayon and colored pencil."""
    if kind not in _GRAIN:
        from ..material import _fbm, _smooth_noise
        rng = np.random.default_rng({"chalk": 1, "pastel": 2, "crayon": 3, "pencil": 4}[kind])
        fine = rng.random((n, n)).astype(np.float32)
        if kind == "chalk":
            g = _fbm(n, 11) * 0.45 + _smooth_noise(n, 64, 12) * 0.35 + fine * 0.2
        elif kind == "pastel":
            g = _fbm(n, 21) * 0.6 + _smooth_noise(n, 48, 22) * 0.3 + fine * 0.1
        elif kind == "crayon":
            # waxy: coarse grain that is slightly stretched in one direction
            g = _smooth_noise(n, 32, 31) * 0.5 + np.roll(_smooth_noise(n, 96, 32), 1, axis=1) * 0.3 + fine * 0.2
        else:  # pencil: fine grain with diagonal hatching
            yy, xx = np.mgrid[0:n, 0:n]
            hatch = (np.sin((xx + yy) * 2 * math.pi / 4) + 1) / 2
            g = _smooth_noise(n, 128, 41) * 0.45 + hatch.astype(np.float32) * 0.25 + fine * 0.3
        g = (g - g.min()) / max(float(g.max() - g.min()), 1e-6)
        _GRAIN[kind] = g.astype(np.float32)
    return _GRAIN[kind]


class ArtMediaTool(PaintBrushTool):
    """Base for the art media: draws on a normal layer with its own stroke."""
    grain = None          # type of paper grain, or None
    threshold = 0.5       # where the grain starts to accept pigment (0..1)
    softness = 0.2        # softness of that transition
    flow = 0.6            # opacity per stamp
    hardness = 60
    default_size = 20
    step = 15

    @property
    def o(self):
        k = f"am{self.cid:04x}"
        m = self.main.opts
        m.setdefault(k + "_size", self.default_size)
        m.setdefault(k + "_opacity", 100)
        m.setdefault(k + "_grain", 60)
        return _AliasOpts(m, {"size": k + "_size", "opacity": k + "_opacity", "grain": k + "_grain"},
                          {"hardness": self.hardness, "step": self.step, "density": 100, "brush_shape": 0,
                           "thickness": 100, "rotation": 0, "blend": self.blend_mode})

    blend_mode = 0  # index in TOOL_BLEND_MODES (Markering: multiply)

    def options(self):
        k = f"am{self.cid:04x}"
        self.o  # set default values
        w = spin(self.main, k + "_size", "Grootte:", 1, 500) + spin(self.main, k + "_opacity", "Dekking:", 1, 100)
        if self.grain:
            w += spin(self.main, k + "_grain", "Korrel:", 0, 100)
        return w + self.extra_options()

    def extra_options(self):
        return []

    def begin(self, cv, pt):
        self.color = QColor(self.main.bg if self.right else self.main.fg)
        self.make_stamp(self.color)
        d = cv.doc
        self.base = QImage(d.layer().image)
        self.stroke = new_image(d.w, d.h)
        self.mat_img = None
        self.grain_map = paper_grain(self.grain) if self.grain else None

    def line(self, cv, a, b):
        if math.hypot(b.x() - a.x(), b.y() - a.y()) > 0:
            self.direction = math.degrees(math.atan2(b.y() - a.y(), b.x() - a.x()))
        super().line(cv, a, b)

    direction = 0.0

    def dab_color(self, cv, r):
        return self.color

    def dab_alpha(self, r, full):
        """Opacity (0..1) of this stamp per pixel."""
        w = self.weights[r.y() - full.y(): r.y() - full.y() + r.height(),
                         r.x() - full.x(): r.x() - full.x() + r.width()] * self.flow
        if self.grain_map is not None:
            g = self.grain_map
            n = g.shape[0]
            ys = np.arange(r.y(), r.y() + r.height()) % n
            xs = np.arange(r.x(), r.x() + r.width()) % n
            gr = g[np.ix_(ys, xs)]
            amount = self.o["grain"] / 100
            th = self.threshold * amount
            k = np.clip((gr - th) / max(self.softness, 1e-3) + 0.5, 0, 1)
            w = w * (k * amount + (1 - amount))
        return w

    def dab(self, cv, c):
        full = self.stamp_rect(c)
        r = full.intersected(cv.doc.rect())
        if r.isEmpty():
            return
        a = self.dab_alpha(r, full)
        if not a.any():
            return
        col = self.dab_color(cv, r)
        if not isinstance(col, np.ndarray):
            col = np.array([col.red(), col.green(), col.blue()], np.float32)
        # within one stroke the strongest stamp counts (no build-up), so the grain stays visible;
        # a new stroke over the same spot makes it fuller
        cur = ops.qimage_to_rgba(self.stroke.copy(r)).astype(np.float32)
        old = cur[..., 3] / 255
        new = np.maximum(old, a)
        take = (a > old)[..., None]
        mix = self.color_mix
        rgb = np.where(take, cur[..., :3] * (1 - mix) + col * mix if mix < 1 else col, cur[..., :3])
        rgb = np.where((old <= 0)[..., None], col, rgb)
        out = np.dstack([rgb, new * 255])
        p = QPainter(self.stroke)
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
        p.drawImage(r.topLeft(), ops.rgba_to_qimage(np.clip(np.rint(out), 0, 255)))
        p.end()
        self.compose(cv, r)

    color_mix = 1.0  # how strongly a new stamp takes over the color in the stroke


class ChalkTool(ArtMediaTool):
    cid, glyph = 0xd132, "chalk"
    tip = "Krijt: korrelige, droge streek; meer drukken (vaker overgaan) geeft meer dekking"
    grain, threshold, softness, flow, hardness, default_size, step = "chalk", 0.5, 0.1, 0.92, 45, 30, 12


class PastelTool(ArtMediaTool):
    cid, glyph = 0xd133, "pastel"
    tip = "Pastel: zachte, dekkende streek met een fijne korrel"
    grain, threshold, softness, flow, hardness, default_size, step = "pastel", 0.3, 0.25, 0.95, 35, 30, 10


class CrayonTool(ArtMediaTool):
    cid, glyph = 0xd134, "crayon_wax"
    tip = "Kleurkrijt: wasachtige streek met grove korrel en onregelmatige randen"
    grain, threshold, softness, flow, hardness, default_size, step = "crayon", 0.5, 0.08, 0.9, 80, 18, 8

    def dab_color(self, cv, r):
        # wax gives a slightly varying color
        j = (np.random.rand() - 0.5) * 18
        c = self.color
        return np.array([c.red() + j, c.green() + j, c.blue() + j], np.float32)


class ColoredPencilTool(ArtMediaTool):
    cid, glyph = 0xd135, "pencil"
    tip = "Kleurpotlood: fijne lijnen met papierkorrel en arcering"
    grain, threshold, softness, flow, hardness, default_size, step = "pencil", 0.45, 0.15, 0.8, 85, 4, 20


class OilBrushTool(ArtMediaTool):
    cid, glyph = 0xd131, "oil"
    tip = ("Olieverfpenseel: dikke verf met haarsporen die mengt met wat er al ligt; de verf raakt in de loop "
           "van een streek op")
    grain, flow, hardness, default_size, step = None, 0.9, 70, 30, 8
    color_mix = 0.6

    def extra_options(self):
        k = f"am{self.cid:04x}"
        self.main.opts.setdefault(k + "_load", 70)
        self.main.opts.setdefault(k + "_visc", 50)
        return (spin(self.main, k + "_load", "Lading:", 1, 100) + spin(self.main, k + "_visc", "Viscositeit:", 0, 100))

    def begin(self, cv, pt):
        super().begin(cv, pt)
        k = f"am{self.cid:04x}"
        self.paint = 1.0  # how much paint is still on the brush
        self.load = self.main.opts.get(k + "_load", 70) / 100
        self.visc = self.main.opts.get(k + "_visc", 50) / 100
        self.carried = np.array([self.color.red(), self.color.green(), self.color.blue()], np.float32)
        # bristles: a fixed pattern of parallel stripes, rotated per stamp in the stroke direction
        s = self.stamp_size
        rng = np.random.default_rng(7)
        rows = rng.random(s).astype(np.float32)
        self.bristles = (0.7 + 0.3 * np.clip(rows * 1.6 - 0.3, 0, 1))[:, None] * np.ones((1, s), np.float32)
        self._bcache = {}

    def dab_alpha(self, r, full):
        w = super().dab_alpha(r, full)
        sub = self._bristle_mask()[r.y() - full.y(): r.y() - full.y() + r.height(),
                                   r.x() - full.x(): r.x() - full.x() + r.width()]
        return w * sub * (0.55 + 0.45 * self.paint)

    def _bristle_mask(self):
        """Bristle traces (0..1) rotated along the stroke direction, cached per 15 degrees."""
        key = int(round(self.direction / 15)) % 24
        cache = self.__dict__.setdefault("_bcache", {})
        if key not in cache:
            s = self.stamp_size
            src = np.ascontiguousarray(np.clip(self.bristles * 255, 0, 255).astype(np.uint8))
            img = QImage(src.data, s, s, s, QImage.Format.Format_Grayscale8).copy()
            out = QImage(s, s, QImage.Format.Format_Grayscale8)
            out.fill(0)
            q = QPainter(out)
            q.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            q.translate(s / 2, s / 2)
            q.rotate(key * 15)
            q.scale(1.5, 1.5)  # rotate larger, so the corners have bristles too
            q.translate(-s / 2, -s / 2)
            q.drawImage(0, 0, img)
            q.end()
            arr = np.frombuffer(out.constBits(), np.uint8, count=out.bytesPerLine() * s)
            cache[key] = arr.reshape(s, out.bytesPerLine())[:, :s].astype(np.float32) / 255
        return cache[key]

    def dab_color(self, cv, r):
        # pick up the color under the brush (viscosity) and let the paint slowly run out (load)
        under = ops.qimage_to_rgba(self.base.copy(r)).astype(np.float32)
        al = under[..., 3:4] / 255
        if al.sum() > 0:
            mean = (under[..., :3] * al).sum(axis=(0, 1)) / al.sum()
            pick = self.visc * 0.25 * (1 - self.paint * 0.5)
            self.carried = self.carried * (1 - pick) + mean * pick
        self.paint = max(0.0, self.paint - (1 - self.load) * 0.008)
        fresh = np.array([self.color.red(), self.color.green(), self.color.blue()], np.float32)
        return self.carried * (1 - self.paint) + fresh * self.paint


def _blend_index(name):
    return next(i for i, m in enumerate(TOOL_BLEND_MODES) if m[0] == name)


class MarkerTool(ArtMediaTool):
    """Marker (felt-tip): translucent ink with a fairly hard edge. Within one stroke the color does
    not build up; where a new stroke crosses an old one, it gets darker (like real marker ink)."""
    cid, glyph = 0xd136, "marker"
    tip = "Markering: doorschijnende stiftinkt; waar streken elkaar overlappen wordt de kleur donkerder"
    grain, flow, hardness, default_size, step = None, 0.55, 85, 14, 8
    blend_mode = _blend_index("Vermenigvuldigen")


class PaletteKnifeTool(OilBrushTool):
    """Palette knife: thick paint with a flat blade. The blade stands across the stroke direction, leaves ridges
    and smears the paint that is already there (like the oil brush, but flatter and fuller)."""
    cid, glyph = 0xd137, "knife"
    tip = "Paletmes: dikke verf met een plat mes; smeert de verf die er al ligt mee"
    grain, flow, hardness, default_size, step = None, 0.97, 95, 30, 5
    color_mix = 0.85

    def _bristle_mask(self):
        """Flat blade across the stroke direction, with ridges along the length of the stroke."""
        key = int(round(self.direction / 15)) % 24
        cache = self.__dict__.setdefault("_bcache", {})
        if key not in cache:
            s = self.stamp_size
            yy, xx = np.mgrid[0:s, 0:s].astype(np.float32) + 0.5 - s / 2
            a = math.radians(key * 15)
            along = xx * math.cos(a) + yy * math.sin(a)       # along the stroke
            across = -xx * math.sin(a) + yy * math.cos(a)     # across the stroke (width of the blade)
            blade = np.clip(s * 0.16 - np.abs(along) + 0.5, 0, 1) * np.clip(s * 0.5 - np.abs(across), 0, 1)
            # ridges in the paint: alternately slightly lighter and darker (light falls on the ridges)
            ridges = 0.88 + 0.2 * np.sin(across * 2 * math.pi / max(3.0, s / 5)) ** 2
            cache[key] = (blade.astype(np.float32), ridges.astype(np.float32))
        return cache[key]

    def dab_alpha(self, r, full):
        # no round brush shape: the blade itself determines the shape; the paint is opaque
        blade, ridges = self._bristle_mask()
        sl = (slice(r.y() - full.y(), r.y() - full.y() + r.height()), slice(r.x() - full.x(), r.x() - full.x() + r.width()))
        self._ridges = ridges[sl]
        return blade[sl] * self.flow * (0.85 + 0.15 * self.paint)

    def dab_color(self, cv, r):
        col = super().dab_color(cv, r)
        return np.clip(col[None, None, :] * self._ridges[..., None], 0, 255)

    def extra_options(self):
        # a knife carries more paint than a brush and picks up less of what is underneath
        k = f"am{self.cid:04x}"
        self.main.opts.setdefault(k + "_load", 90)
        self.main.opts.setdefault(k + "_visc", 35)
        return super().extra_options()
