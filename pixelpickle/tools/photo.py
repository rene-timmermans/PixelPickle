"""Photo repair tools: Red Eye, Makeover and Object Remover."""
import numpy as np
from PySide6.QtCore import QLineF, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPen, QPolygonF

from .. import imageops as ops
from ..document import paint_layer
from .base import LB, Tool, _AliasOpts, button, combo, spin
from .retouch import PixelBrush


class RedEyeTool(Tool):
    cid, glyph = 0xd060, "👁"
    tip = "Klik op een rood oog om het te corrigeren"
    wants_cursor_overlay = True

    def options(self):
        return spin(self.main, "size", "Grootte:", 2, 500) + spin(self.main, "redeye_strength", "Sterkte:", 1, 100)

    def press(self, cv, pt, ev):
        d = cv.doc
        rad = self.o["size"] / 2
        r = QRectF(pt.x() - rad, pt.y() - rad, 2 * rad, 2 * rad).toAlignedRect().intersected(d.rect())
        if r.isEmpty():
            return
        layer = d.layer()
        a = ops.qimage_to_rgba(layer.image.copy(r)).astype(np.float32)
        yy, xx = np.mgrid[r.y():r.y() + r.height(), r.x():r.x() + r.width()]
        dist = np.hypot(xx + 0.5 - pt.x(), yy + 0.5 - pt.y()) / max(rad, 1)
        circle = np.clip((1 - dist) * 4, 0, 1)
        R, G, B = a[..., 0], a[..., 1], a[..., 2]
        redness = np.clip((R - np.maximum(G, B)) / (R + 1) * 2.5, 0, 1)
        k = circle * redness * self.o["redeye_strength"] / 100
        newR = (G + B) / 2 * 0.8
        out = a.copy()
        out[..., 0] = R + (newR - R) * k
        out[..., 1] = G * (1 - 0.2 * k)
        out[..., 2] = B * (1 - 0.2 * k)
        d.push_undo("Rode ogen")
        paint_layer(layer, r, ops.rgba_to_qimage(np.clip(out, 0, 255)), d.sel)
        d.changed.emit(r)
        d.structureChanged.emit()

    def overlay(self, cv, p):
        if cv.mouse_doc is not None:
            c = cv.to_widget(cv.mouse_doc)
            r = self.o["size"] * cv.zoom / 2
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(QColor(255, 255, 255, 200), 0, Qt.PenStyle.DashLine))
            p.drawEllipse(c, r, r)


class MakeoverTool(PixelBrush):
    """Makeover: quick portrait retouching with five modes.
    Blemish remover: fills a pimple or spot from the skin around it.
    Toothbrush: whitens teeth (only light, non-red pixels, so not the gums or lips).
    Eye drop: removes red veins from the whites of the eyes and makes them slightly brighter.
    Suntan: gives the skin a tanned tint while preserving light and shadow.
    Thinner: click in the middle of a person; the image becomes slightly narrower horizontally around that point."""
    cid, glyph = 0xd070, "makeover"
    tip = "Makeover: vlekken verwijderen, tanden witter, oogwit helderder, zonnebruin of slanker maken"
    snapshot = True
    MODES = ["Vlekken verwijderen", "Tandenborstel", "Oogdruppel", "Zonnebruin", "Slanker maken"]

    @property
    def o(self):
        m = self.main.opts
        m.setdefault("mk_mode", 0)
        m.setdefault("mk_size", 20)
        m.setdefault("mk_strength", 50)
        return _AliasOpts(m, {"size": "mk_size", "opacity": "mk_strength"},
                          {"hardness": 50 if m["mk_mode"] else 70, "step": 15, "density": 100, "brush_shape": 0,
                           "thickness": 100, "rotation": 0, "continuous": False})

    def options(self):
        self.o
        m = self.main
        return (combo(m, "mk_mode", "Modus:", self.MODES) + spin(m, "mk_size", "Grootte:", 1, 500)
                + spin(m, "mk_strength", "Sterkte:", 1, 100))

    def press(self, cv, pt, ev):
        if self.o["mk_mode"] == 4:
            if ev.button() == LB:
                self.thinify(cv.doc, pt)
            return
        super().press(cv, pt, ev)

    def op(self, a, r, full, c):
        mode = self.o["mk_mode"]
        rgb = a[..., :3]
        if mode == 0:
            return self._blemish(a, r, c)
        h, s, l = ops.rgb_to_hsl(rgb)
        if mode in (1, 2):
            # red = hue close to red/pink (lips, gums, veins), not yellow (teeth)
            hd = np.minimum(h, 1 - h) * 360
            redness = np.clip((30 - hd) / 15, 0, 1) * np.clip(s * 3, 0, 1)
            if mode == 1:  # teeth: light and not red (lips and gums stay)
                k = np.clip((l - 0.35) / 0.2, 0, 1) * (1 - redness)
                s2, l2 = s * (1 - 0.85 * k), np.clip(l + 0.12 * k * (1 - l) * 2, 0, 1)
            else:  # eye whites: red veins gone and slightly brighter, the iris (dark) stays
                k = np.clip((l - 0.3) / 0.25, 0, 1)
                s2, l2 = s * (1 - 0.8 * k * np.maximum(redness, 0.4)), np.clip(l + 0.06 * k, 0, 1)
            out = a.copy()
            out[..., :3] = ops.hsl_to_rgb(h, s2, l2)
            return out
        # suntan: warm brown tint, lightness slightly lower, shadow stays
        tan_h, tan_s = 25 / 360, 0.45
        out = a.copy()
        out[..., :3] = ops.hsl_to_rgb(np.full_like(h, tan_h), np.maximum(s, tan_s) * 0.9 + s * 0.1,
                                      np.clip(l * 0.88, 0, 1))
        return out

    def _blemish(self, a, r, c):
        """Each pixel in the circle gets the mix of two opposite points on the ring around it,
        weighted by distance: this makes the spot disappear and the skin tones flow on smoothly."""
        from ..effects.common import remap
        R = max(self.o["size"] / 2, 1.5)
        snap = self.snap if self.snap is not None else a
        yy, xx = np.mgrid[r.y():r.y() + r.height(), r.x():r.x() + r.width()].astype(np.float32) + 0.5
        dx, dy = xx - c.x(), yy - c.y()
        rho = np.hypot(dx, dy)
        ux, uy = dx / np.maximum(rho, 1e-6), dy / np.maximum(rho, 1e-6)
        ring = R * 1.15 + 1
        A = remap(snap, c.x() + ux * ring - 0.5, c.y() + uy * ring - 0.5).astype(np.float32)
        B = remap(snap, c.x() - ux * ring - 0.5, c.y() - uy * ring - 0.5).astype(np.float32)
        t = np.clip((ring - rho) / (2 * ring), 0, 1)[..., None]  # close to A: more A
        fillc = A * (1 - t) + B * t
        out = a.copy()
        out[..., :3] = fillc[..., :3]
        return out

    def thinify(self, d, pt):
        """Compress horizontally around the clicked point; the edges of the image stay in place."""
        from ..effects.common import remap
        layer = d.layer()
        if layer.kind == "group" or layer.adjust is not None or not self.main.ensure_raster():
            return
        a = ops.qimage_to_rgba(layer.image)
        h, w = a.shape[:2]
        cx = pt.x()
        k = self.o["mk_strength"] / 100 * 0.12   # at most 12% narrower in the middle
        xs = np.arange(w, dtype=np.float32) + 0.5
        # target position -> source position: in the middle look further away (compress), toward the edges
        # smoothly back to 0, so the edges of the image stay in place
        span = np.where(xs < cx, max(cx, 1.0), max(w - cx, 1.0))
        u = (xs - cx) / span                       # -1 .. 1
        src = cx + (xs - cx) * (1 + k * (1 - np.abs(u)) ** 2 * 2)
        src = np.clip(src - 0.5, 0, w - 1)
        mx = np.broadcast_to(src[None, :], (h, w))
        my = np.broadcast_to(np.arange(h, dtype=np.float32)[:, None], (h, w))
        out = remap(a, mx, my)
        d.push_undo(self.name)
        paint_layer(layer, d.rect(), ops.rgba_to_qimage(np.clip(np.rint(out), 0, 255)), d.sel)
        d.changed.emit(d.rect())
        d.structureChanged.emit()

    def overlay(self, cv, p):
        if self.o["mk_mode"] == 4:
            if cv.mouse_doc is not None:
                x = cv.to_widget(cv.mouse_doc).x()
                p.setPen(QPen(QColor(255, 255, 255, 200), 0, Qt.PenStyle.DashLine))
                p.drawLine(QPointF(x, 0), QPointF(x, cv.height()))
            return
        super().overlay(cv, p)


class ObjectRemoverTool(Tool):
    """Object remover: draw a line around the object ("Selecteren" mode), then move the source frame
    to a spot with a suitable background ("Bron" mode) and click Apply or press Enter. The
    object is replaced by the source; color and brightness are matched to the surroundings, so
    that no visible seam appears."""
    cid, glyph = 0xd083, "object_remover"
    tip = "Trek een lijn om het object, verschuif het bronkader naar passende achtergrond en klik op Toepassen"
    wants_cursor_overlay = True

    def __init__(self, main):
        super().__init__(main)
        self.poly = []      # outline of the object (document coordinates)
        self.src = None     # source frame (QRectF)
        self.drag = None    # ("lasso",) | ("move", start, rect) | ("size", corner, rect)
        self.cv = None

    def options(self):
        m = self.main
        m.opts.setdefault("or_mode", 0)
        m.opts.setdefault("or_blend", 10)
        return (combo(m, "or_mode", "Modus:", ["Object selecteren", "Bron"]) + spin(m, "or_blend", "Overgang:", 0, 50)
                + button("Toepassen", self.apply))

    def _corner(self, cv, pt):
        if self.src is None:
            return None
        tol = 6 / cv.zoom
        r = self.src
        for name, q in (("tl", r.topLeft()), ("tr", r.topRight()), ("bl", r.bottomLeft()), ("br", r.bottomRight())):
            if abs(q.x() - pt.x()) <= tol and abs(q.y() - pt.y()) <= tol:
                return name
        return None

    def press(self, cv, pt, ev):
        if ev.button() != LB:
            return
        self.cv = cv
        if self.o["or_mode"] == 1 and self.src is not None:
            corner = self._corner(cv, pt)
            if corner:
                self.drag = ("size", corner, QRectF(self.src))
            elif self.src.contains(pt):
                self.drag = ("move", QPointF(pt), QRectF(self.src))
            return
        self.poly = [QPointF(pt)]
        self.src = None
        self.drag = ("lasso",)
        cv.update()

    def move(self, cv, pt, ev):
        if not self.drag or not (ev.buttons() & LB):
            return
        if self.drag[0] == "lasso":
            if not self.poly or QLineF(self.poly[-1], pt).length() >= 1.5 / max(cv.zoom, 0.01):
                self.poly.append(QPointF(pt))
        elif self.drag[0] == "move":
            _, start, r0 = self.drag
            self.src = r0.translated(pt.x() - start.x(), pt.y() - start.y())
        else:
            _, corner, r0 = self.drag
            r = QRectF(r0)
            if "l" in corner:
                r.setLeft(min(pt.x(), r.right() - 4))
            else:
                r.setRight(max(pt.x(), r.left() + 4))
            if "t" in corner:
                r.setTop(min(pt.y(), r.bottom() - 4))
            else:
                r.setBottom(max(pt.y(), r.top() + 4))
            self.src = r
        cv.update()

    def release(self, cv, pt, ev):
        if not self.drag:
            return
        kind = self.drag[0]
        self.drag = None
        if kind == "lasso":
            if len(self.poly) < 3 or QPolygonF(self.poly).boundingRect().width() * \
                    QPolygonF(self.poly).boundingRect().height() < 4:
                self.poly = []
            else:
                self.src = self._default_source(cv.doc)
                self.main.opts["or_mode"] = 1
                self.main._build_options(self)  # update the option bar ("Bron" mode)
        cv.update()

    def _default_source(self, d):
        """Source frame the same size as the object, next to it (left, right, above or below: whichever fits inside
        the image and is closest)."""
        b = QPolygonF(self.poly).boundingRect()
        gap = 2 * (int(self.o["or_blend"]) + 3) + 4  # the transition edge of the source must not touch the object
        for dx, dy in ((-(b.width() + gap), 0), (b.width() + gap, 0), (0, -(b.height() + gap)), (0, b.height() + gap)):
            r = b.translated(dx, dy)
            if QRectF(d.rect()).contains(r):
                return r
        return b.translated(-(b.width() + gap), 0)

    def key(self, cv, ev):
        if ev.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and self.poly and self.src is not None:
            self.apply()
            return True
        if ev.key() == Qt.Key.Key_Escape and (self.poly or self.src is not None):
            self.poly, self.src = [], None
            cv.update()
            return True
        return False

    def apply(self, cv=None):
        if not hasattr(cv, "doc"):  # from the button (which passes a bool) or without a canvas
            cv = self.cv or self.main.canvas()
        if cv is None or len(self.poly) < 3 or self.src is None:
            return
        d = cv.doc
        layer = d.layer()
        if layer.kind == "group" or layer.adjust is not None or not self.main.ensure_raster():
            return
        layer = d.layer()
        feather = int(self.o["or_blend"])
        poly = QPolygonF(self.poly)
        tb = poly.boundingRect()
        pad = feather + 3
        T = tb.toAlignedRect().adjusted(-pad, -pad, pad, pad)  # target area with margin
        Tc = T.intersected(d.rect())
        if Tc.isEmpty():
            return
        # mask of the object (softly falling off over "Overgang" (Transition) pixels outward)
        m = QImage(Tc.width(), Tc.height(), QImage.Format.Format_Alpha8)
        m.fill(QColor(0, 0, 0, 0))
        p = QPainter(m)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.translate(-Tc.x(), -Tc.y())
        p.setPen(QPen(QColor(0, 0, 0, 255), 2))
        p.setBrush(QColor(0, 0, 0, 255))
        p.drawPolygon(poly)
        p.end()
        core = ops.qimage_to_mask(m).astype(np.float32) / 255
        if feather > 0:
            grown = ops.box_blur(core, max(1, feather // 2), passes=2)
            mask = np.clip(np.maximum(core, grown * 2), 0, 1)
        else:
            mask = core
        # source: the source frame scaled to the object frame, with the same margin around it
        from ..effects.common import remap
        full = ops.qimage_to_rgba(layer.image)
        sx = self.src.width() / max(tb.width(), 1e-6)
        sy = self.src.height() / max(tb.height(), 1e-6)
        yy, xx = np.mgrid[Tc.y():Tc.y() + Tc.height(), Tc.x():Tc.x() + Tc.width()].astype(np.float32) + 0.5
        mx = self.src.x() + (xx - tb.x()) * sx - 0.5
        my = self.src.y() + (yy - tb.y()) * sy - 0.5
        S = remap(full, mx, my).astype(np.float32)
        cur = full[Tc.y():Tc.y() + Tc.height(), Tc.x():Tc.x() + Tc.width()].astype(np.float32)
        # color adjustment: the difference between surroundings and source on a ring just outside the mask,
        # smoothly extended inward (normalized blur)
        outer = ops.box_blur((mask > 0.01).astype(np.float32), 2, passes=1)
        ring = ((outer > 0.01) & (mask <= 0.01)).astype(np.float32)
        if ring.sum() >= 4:
            dim = max(tb.width(), tb.height())
            delta = (cur[..., :3] - S[..., :3]) * ring[..., None]

            def spread(rad):
                wsum = ops.box_blur(ring, rad, passes=3)
                return np.dstack([ops.box_blur(delta[..., c], rad, passes=3) for c in range(3)]) / \
                    (wsum[..., None] + 1e-6), wsum

            # coarse (reaches into the middle) and fine (follows the edge accurately), smoothly merged
            coarse, _ = spread(max(2, int(dim / 2)))
            fine, wf = spread(max(2, int(dim / 10)))
            k = np.clip(wf * 6, 0, 1)[..., None]
            S[..., :3] += coarse * (1 - k) + fine * k
        out = cur + (S - cur) * mask[..., None]
        out[..., 3] = np.maximum(cur[..., 3], S[..., 3] * mask)
        d.push_undo(self.name)
        paint_layer(layer, Tc, ops.rgba_to_qimage(np.clip(np.rint(out), 0, 255)), d.sel)
        self.poly, self.src = [], None
        self.main.opts["or_mode"] = 0
        self.main._build_options(self)
        d.changed.emit(Tc)
        d.structureChanged.emit()
        cv.update()

    def overlay(self, cv, p):
        p.setBrush(Qt.BrushStyle.NoBrush)
        if len(self.poly) >= 2:
            pts = [cv.to_widget(q) for q in self.poly]
            poly = QPolygonF(pts + ([pts[0]] if self.drag is None else []))
            for col, wd, st in ((QColor(0, 0, 0), 3, Qt.PenStyle.SolidLine), (QColor(255, 255, 255), 1, Qt.PenStyle.DashLine)):
                p.setPen(QPen(col, wd, st))
                p.drawPolyline(poly)
        if self.src is not None:
            r = QRectF(cv.to_widget(self.src.topLeft()), cv.to_widget(self.src.bottomRight()))
            for col, wd in ((QColor(0, 0, 0), 3), (QColor(80, 200, 255), 1)):
                p.setPen(QPen(col, wd))
                p.drawRect(r)
            p.setBrush(QColor(80, 200, 255))
            p.setPen(QPen(QColor(0, 0, 0), 1))
            for q in (r.topLeft(), r.topRight(), r.bottomLeft(), r.bottomRight()):
                p.drawRect(QRectF(q.x() - 3.5, q.y() - 3.5, 7, 7))

    def hover_cursor(self, cv, pt):
        if self.o.get("or_mode") == 1 and self.src is not None:
            c = self._corner(cv, pt)
            if c in ("tl", "br"):
                return Qt.CursorShape.SizeFDiagCursor
            if c in ("tr", "bl"):
                return Qt.CursorShape.SizeBDiagCursor
            if self.src.contains(pt):
                return Qt.CursorShape.SizeAllCursor
        return None

    def deactivate(self):
        self.drag = None

    def leave_image(self):
        self.poly, self.src, self.drag, self.cv = [], None, None, None
