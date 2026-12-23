"""Straighten, Perspective Correction and Crop tools."""
import math

from PySide6.QtCore import QPoint, QPointF, QRect, QRectF, Qt
from PySide6.QtGui import QColor, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import QCheckBox, QComboBox, QLabel, QSpinBox, QToolButton

from .. import imageops as ops
from .base import LB, Tool, button, check, combo, spin


class StraightenTool(Tool):
    snaps = True  # align points to grid and guides (when enabled)
    context_menu = True
    edits_pixels = False
    cid, glyph = 0xd051, "📐"
    tip = "Sleep een lijn langs een rand die recht moet staan. Dubbelklik, Enter of Toepassen om recht te zetten"

    def __init__(self, main):
        super().__init__(main)
        self.a = self.b = None
        self.drag = None

    def options(self):
        return (combo(self.main, "straighten_mode", "Modus:", ["Automatisch", "Horizontaal maken", "Verticaal maken"])
                + check(self.main, "straighten_crop", "Afbeelding bijsnijden")
                + button("Toepassen", lambda: self.apply(self.main.canvas())))

    def press(self, cv, pt, ev):
        if ev.button() != LB:
            return
        tol = 8 / cv.zoom
        for name in ("a", "b"):
            q = getattr(self, name)
            if q is not None and math.hypot(q.x() - pt.x(), q.y() - pt.y()) < tol:
                self.drag = name
                return
        self.a, self.b, self.drag = pt, pt, "b"

    def move(self, cv, pt, ev):
        if self.drag and ev.buttons() & LB:
            setattr(self, self.drag, pt)
            cv.update()

    def release(self, cv, pt, ev):
        self.drag = None

    def double_click(self, cv, pt, ev):
        self.apply(cv)

    def leave_image(self):
        self.a = self.b = self.drag = None

    def angle(self):
        dx, dy = self.b.x() - self.a.x(), self.b.y() - self.a.y()
        ang = math.degrees(math.atan2(dy, dx))
        mode = self.o["straighten_mode"]
        if mode == 0:
            mode = 1 if abs(dx) >= abs(dy) else 2
        if mode == 1:
            target = 0 if abs(ang) <= 90 else math.copysign(180, ang)
        else:
            target = math.copysign(90, ang)
        return target - ang

    def context_actions(self, cv):
        return [("Rechttrekken toepassen", lambda: self.apply(cv))] if self.a is not None else []

    def hover_cursor(self, cv, pt):
        for q in (self.a, self.b):
            if q is not None and math.hypot(q.x() - pt.x(), q.y() - pt.y()) < 8 / cv.zoom:
                return Qt.CursorShape.SizeAllCursor
        return None

    def apply(self, cv):
        if cv is None or self.a is None or self.a == self.b:
            return
        ang = self.angle()
        if abs(ang) > 0.01:
            cv.doc.rotate_free(ang, self.o["straighten_crop"], self.main.bg)
        self.a = self.b = None
        cv.update()

    def key(self, cv, ev):
        if ev.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.apply(cv)
            return True
        if ev.key() == Qt.Key.Key_Escape:
            self.a = self.b = None
            cv.update()
            return True
        return False

    def overlay(self, cv, p):
        if self.a is None:
            return
        a, b = cv.to_widget(self.a), cv.to_widget(self.b)
        p.setPen(QPen(QColor(0, 0, 0), 3))
        p.drawLine(a, b)
        p.setPen(QPen(QColor(255, 255, 0), 1))
        p.drawLine(a, b)
        p.setBrush(QColor(255, 255, 255))
        p.setPen(QPen(QColor(0, 0, 0), 1))
        for q in (a, b):
            p.drawRect(QRectF(q.x() - 4, q.y() - 4, 8, 8))


class PerspectiveTool(Tool):
    snaps = True  # align points to grid and guides (when enabled)
    """Perspectiefcorrectie: sleep de vier hoeken van het kader langs de randen van iets dat recht
    hoort te zijn (een gebouw, een schuin gefotografeerd document); toepassen trekt het recht."""
    context_menu = True
    edits_pixels = False
    cid, glyph = 0xd052, "⏢"
    tip = ("Sleep de hoeken van het kader langs randen die recht moeten zijn. Dubbelklik in het kader, "
           "Enter of Toepassen om recht te trekken; Esc zet het kader terug")
    HANDLE = 5

    def __init__(self, main):
        super().__init__(main)
        self.quad = None   # [top left, top right, bottom right, bottom left] in document coordinates
        self.doc = None
        self.drag = None   # ("corner", i) or ("move", start, quad0)

    def options(self):
        m = self.main
        return (spin(m, "persp_grid", "Rasterlijnen:", 0, 30)
                + check(m, "persp_crop", "Afbeelding bijsnijden")
                + button("Toepassen", lambda: self.apply(m.canvas()))
                + button("Herstellen", lambda: self.reset(m.canvas())))

    def _ensure(self, cv):
        if self.quad is None or self.doc is not cv.doc:
            self.reset(cv, update=False)

    def reset(self, cv, update=True):
        if cv is None:
            return
        d = cv.doc
        mx, my = d.w * 0.15, d.h * 0.15
        self.quad = [QPointF(mx, my), QPointF(d.w - mx, my), QPointF(d.w - mx, d.h - my), QPointF(mx, d.h - my)]
        self.doc = d
        if update:
            cv.update()

    def _corner(self, cv, pt):
        tol = (self.HANDLE + 4) / cv.zoom
        for i, q in enumerate(self.quad):
            if abs(q.x() - pt.x()) <= tol and abs(q.y() - pt.y()) <= tol:
                return i
        return None

    def _inside(self, pt):
        return QPolygonF(self.quad).containsPoint(pt, Qt.FillRule.OddEvenFill)

    def press(self, cv, pt, ev):
        if ev.button() != LB:
            return
        self._ensure(cv)
        i = self._corner(cv, pt)
        if i is not None:
            self.drag = ("corner", i)
        elif self._inside(pt):
            self.drag = ("move", QPointF(pt), [QPointF(q) for q in self.quad])

    def move(self, cv, pt, ev):
        if not self.drag or not (ev.buttons() & LB):
            return
        if self.drag[0] == "corner":
            self.quad[self.drag[1]] = QPointF(pt)
        else:
            _, start, q0 = self.drag
            d = pt - start
            self.quad = [q + d for q in q0]
        cv.update()

    def release(self, cv, pt, ev):
        self.drag = None

    def double_click(self, cv, pt, ev):
        self._ensure(cv)
        if self._inside(pt):
            self.apply(cv)

    def hover_cursor(self, cv, pt):
        self._ensure(cv)
        if self._corner(cv, pt) is not None:
            return Qt.CursorShape.CrossCursor
        if self._inside(pt):
            return Qt.CursorShape.SizeAllCursor
        return None

    def context_actions(self, cv):
        return [("Perspectiefcorrectie toepassen", lambda: self.apply(cv)),
                ("Kader herstellen", lambda: self.reset(cv))]

    def apply(self, cv):
        if cv is None:
            return
        self._ensure(cv)
        if cv.doc.perspective(self.quad, self.o["persp_crop"], self.main.bg):
            self.reset(cv)
            cv.update()

    def key(self, cv, ev):
        if ev.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.apply(cv)
            return True
        if ev.key() == Qt.Key.Key_Escape:
            self.reset(cv)
            return True
        return False

    def overlay(self, cv, p):
        self._ensure(cv)
        pts = [cv.to_widget(q) for q in self.quad]
        poly = QPolygonF(pts + [pts[0]])
        p.setBrush(Qt.BrushStyle.NoBrush)
        # grid: lines between corresponding points on opposite sides
        n = self.o["persp_grid"]
        lerp = lambda a, b, t: QPointF(a.x() + (b.x() - a.x()) * t, a.y() + (b.y() - a.y()) * t)
        lines = []
        for k in range(1, n + 1):
            t = k / (n + 1)
            lines.append((lerp(pts[0], pts[1], t), lerp(pts[3], pts[2], t)))
            lines.append((lerp(pts[0], pts[3], t), lerp(pts[1], pts[2], t)))
        for col, w in ((QColor(0, 0, 0, 150), 2.5), (QColor(255, 255, 255, 200), 1)):
            p.setPen(QPen(col, w))
            for a, b in lines:
                p.drawLine(a, b)
        for col, w in ((QColor(0, 0, 0), 3), (QColor(255, 255, 0), 1.2)):
            p.setPen(QPen(col, w))
            p.drawPolyline(poly)
        p.setPen(QPen(QColor(0, 0, 0), 1))
        p.setBrush(QColor(255, 255, 255))
        h = self.HANDLE
        for q in pts:
            p.drawRect(QRectF(q.x() - h, q.y() - h, 2 * h, 2 * h))

    def deactivate(self):
        self.drag = None


class CropTool(Tool):
    snaps = True  # align points to grid and guides (when enabled)
    """Bijsnijden: kader met grepen op hoeken en zijden, zwevend balkje (toepassen, kantelen,
    verhouding), optiebalk met maten en uitlijnen. Dubbelklik in het kader snijdt bij."""
    context_menu = True
    edits_pixels = False
    cid, glyph = 0xd040, "⛶"
    tip = ("Sleep een rechthoek; versleep de grepen om de grootte aan te passen en binnen het kader om het "
           "te verplaatsen. Dubbelklik in het kader, Enter of ✓ om bij te snijden. Esc annuleert")
    HANDLE = 4
    RATIOS = [("Vrije vorm", None), ("1 × 1", 1.0), ("4 × 3", 4 / 3), ("3 × 2", 3 / 2), ("16 × 9", 16 / 9),
              ("5 × 4", 5 / 4), ("7 × 5", 7 / 5), ("A4 (1 × 1,41)", 1 / 1.4142)]

    def __init__(self, main):
        super().__init__(main)
        self.r = None
        self.drag = None
        self.spins = {}
        self.ratio = None   # width / height, or None (free form)
        self.bars = {}      # floating bar per workspace

    # ---------------------------------------------------------------- option bar
    def options(self):
        out = []
        self.spins = {}
        for key, label in (("w", "Breedte:"), ("h", "Hoogte:"), ("l", "Links:"), ("t", "Boven:"),
                           ("r", "Rechts:"), ("b", "Onder:")):
            sp = QSpinBox()
            sp.setRange(0, 100000)
            sp.setKeyboardTracking(False)
            sp.valueChanged.connect(lambda _v, k=key: self._from_spins(k))
            self.spins[key] = sp
            out += [QLabel(label), sp]
        self.keep = QCheckBox("Verhouding behouden")
        self.keep.setChecked(self.ratio is not None)
        self.keep.toggled.connect(self._keep_toggled)
        out.append(self.keep)
        out.append(QLabel("Bijsnijkader uitlijnen op:"))
        for glyph, tip, mode in (("⬚", "Huidige afbeelding", "image"), ("▣", "Dekkende delen van de laag", "layer"),
                                 ("◼", "Dekkende delen van alle lagen", "merged")):
            b = QToolButton(text=glyph)
            b.setToolTip(tip)
            b.clicked.connect(lambda _=False, m=mode: self.snap(m))
            out.append(b)
        self._to_spins()
        return out

    def _keep_toggled(self, on):
        if on and self.r is not None and self.ratio is None:
            self.ratio = self.r.width() / max(1, self.r.height())
        elif not on:
            self.ratio = None
        self._sync_bar_combo()

    def _to_spins(self):
        if not self.spins:
            return
        for sp in self.spins.values():
            sp.blockSignals(True)
        r = self.r or QRect()
        vals = dict(w=r.width(), h=r.height(), l=r.x(), t=r.y(), r=r.x() + r.width(), b=r.y() + r.height())
        for k, v in vals.items():
            self.spins[k].setValue(v)
        for sp in self.spins.values():
            sp.blockSignals(False)

    def _from_spins(self, key):
        cv = self.main.canvas()
        if cv is None:
            return
        v = {k: sp.value() for k, sp in self.spins.items()}
        if key in ("w", "h"):
            w, h = v["w"], v["h"]
            if self.ratio:
                if key == "w":
                    h = round(w / self.ratio)
                else:
                    w = round(h * self.ratio)
            r = QRect(v["l"], v["t"], max(1, w), max(1, h))
        else:
            r = QRect(QPoint(v["l"], v["t"]), QPoint(max(v["l"] + 1, v["r"]) - 1, max(v["t"] + 1, v["b"]) - 1))
        self.r = r.intersected(cv.doc.rect())
        self._to_spins()
        cv.update()

    def snap(self, mode):
        cv = self.main.canvas()
        if cv is None:
            return
        d = cv.doc
        if mode == "image":
            r = d.rect()
        else:
            img = d.layer().image if mode == "layer" else cv.cache
            r = ops.mask_bbox(ops.qimage_to_rgba(img)[..., 3] > 0)
            if r.isEmpty():
                return
        self.ratio = None
        self.r = r
        self._to_spins()
        self._sync_bar_combo()
        cv.update()

    def context_actions(self, cv):
        if self.r is None:
            return []
        return [("Bijsnijden toepassen", lambda: self.apply(cv)), ("Bijsnijrechthoek wissen", self.clear)]

    def clear(self):
        self.r = None
        self._to_spins()
        cv = self.main.canvas()
        if cv:
            cv.update()
        self._hide_bars()

    # ---------------------------------------------------------------- floating bar below the frame
    def _bar(self, cv):
        bar = self.bars.get(id(cv))
        if bar is None:
            from PySide6.QtWidgets import QFrame, QHBoxLayout
            bar = QFrame(cv)
            bar.setFrameShape(QFrame.Shape.StyledPanel)
            bar.setAutoFillBackground(True)
            h = QHBoxLayout(bar)
            h.setContentsMargins(3, 2, 3, 2)
            h.setSpacing(3)
            ok = QToolButton(text="✓")
            ok.setToolTip("Toepassen")
            ok.setStyleSheet("color: #2e9e3e; font-weight: bold;")
            ok.clicked.connect(lambda: self.apply(cv))
            turn = QToolButton(text="⇄")
            turn.setToolTip("Bijsnijkader kantelen (liggend / staand)")
            turn.clicked.connect(lambda: self.rotate_frame(cv))
            combo = QComboBox()
            combo.addItems([n for n, _ in self.RATIOS])
            combo.setToolTip("Verhouding")
            combo.activated.connect(lambda i: self.set_ratio(cv, self.RATIOS[i][1]))
            for wdg in (ok, turn, combo):
                h.addWidget(wdg)
            bar.combo = combo
            bar.adjustSize()
            self.bars[id(cv)] = bar
            bar.destroyed.connect(lambda *_a, k=id(cv): self.bars.pop(k, None))
        return bar

    def _sync_bar_combo(self):
        for bar in self.bars.values():
            idx = 0
            for i, (_, rt) in enumerate(self.RATIOS):
                if rt and self.ratio and (abs(rt - self.ratio) < 1e-3 or abs(1 / rt - self.ratio) < 1e-3):
                    idx = i
            bar.combo.setCurrentIndex(idx)
        if hasattr(self, "keep") and self.keep is not None:
            try:
                self.keep.blockSignals(True)
                self.keep.setChecked(self.ratio is not None)
                self.keep.blockSignals(False)
            except RuntimeError:
                pass

    def _place_bar(self, cv):
        bar = self._bar(cv)
        show = (getattr(cv, "view", None) or {}).get("crop_bar", True)  # preferences: show floating toolbar
        if not show or self.r is None or self.drag is not None and self.drag[0] == "new":
            bar.hide()
            return
        hs = self._handles(cv)
        x, y = int(hs[3].x()) + 10, int(hs[3].y()) + 6
        if y + bar.height() > cv.height():
            y = int(hs[0].y()) - bar.height() - 6
        x = max(2, min(cv.width() - bar.width() - 2, x))
        y = max(2, min(cv.height() - bar.height() - 2, y))
        if bar.pos() != QPoint(x, y):
            bar.move(x, y)
        if not bar.isVisible():
            bar.show()

    def _hide_bars(self):
        for bar in list(self.bars.values()):
            try:
                bar.hide()
            except RuntimeError:
                pass

    def set_ratio(self, cv, ratio):
        """Pick a fixed ratio; the frame adjusts around the center, within the image."""
        if ratio is not None and self.r is not None and self.r.height() > self.r.width():
            ratio = 1 / ratio  # the frame is set: keep the ratio portrait
        self.ratio = ratio
        if ratio and self.r is not None:
            c = QRectF(self.r).center()
            w, h = self.r.width(), self.r.height()
            if w / h > ratio:
                w = h * ratio
            else:
                h = w / ratio
            self.r = QRectF(c.x() - w / 2, c.y() - h / 2, w, h).toRect().intersected(cv.doc.rect())
        self._to_spins()
        self._sync_bar_combo()
        cv.update()

    def rotate_frame(self, cv):
        """Rotate the frame around the center (swap width and height)."""
        if self.r is None:
            return
        c = QRectF(self.r).center()
        w, h = self.r.height(), self.r.width()
        d = cv.doc
        if w > d.w or h > d.h:  # does not fit: scale down proportionally
            f = min(d.w / w, d.h / h)
            w, h = w * f, h * f
        x = min(max(c.x() - w / 2, 0), d.w - w)
        y = min(max(c.y() - h / 2, 0), d.h - h)
        self.r = QRectF(x, y, w, h).toRect()
        if self.ratio:
            self.ratio = 1 / self.ratio
        self._to_spins()
        cv.update()

    # ---------------------------------------------------------------- handles
    def _handles(self, cv):
        """0-3 corners (LB, RB, RO, LO), 4-7 sides (top, right, bottom, left), in screen coordinates."""
        r = self.r
        tl = cv.to_widget(QPointF(r.x(), r.y()))
        br = cv.to_widget(QPointF(r.x() + r.width(), r.y() + r.height()))
        cx, cy = (tl.x() + br.x()) / 2, (tl.y() + br.y()) / 2
        return [QPointF(tl.x(), tl.y()), QPointF(br.x(), tl.y()), QPointF(br.x(), br.y()), QPointF(tl.x(), br.y()),
                QPointF(cx, tl.y()), QPointF(br.x(), cy), QPointF(cx, br.y()), QPointF(tl.x(), cy)]

    def _hit(self, cv, pt):
        if self.r is None:
            return None
        w = cv.to_widget(pt)
        for i, h in enumerate(self._handles(cv)):
            if abs(h.x() - w.x()) <= self.HANDLE + 3 and abs(h.y() - w.y()) <= self.HANDLE + 3:
                return ("handle", i)
        if QRectF(self.r).contains(pt):
            return ("inside", None)
        return None

    def hover_cursor(self, cv, pt):
        hit = self._hit(cv, pt)
        if hit is None:
            return None
        if hit[0] == "inside":
            return Qt.CursorShape.SizeAllCursor
        return [Qt.CursorShape.SizeFDiagCursor, Qt.CursorShape.SizeBDiagCursor, Qt.CursorShape.SizeFDiagCursor,
                Qt.CursorShape.SizeBDiagCursor, Qt.CursorShape.SizeVerCursor, Qt.CursorShape.SizeHorCursor,
                Qt.CursorShape.SizeVerCursor, Qt.CursorShape.SizeHorCursor][hit[1]]

    # ---------------------------------------------------------------- mouse
    def press(self, cv, pt, ev):
        if ev.button() != LB:
            return
        hit = self._hit(cv, pt)
        p = QPointF(round(pt.x()), round(pt.y()))
        if hit and hit[0] == "handle":
            self.drag = ("handle", hit[1], QRect(self.r))
        elif hit and hit[0] == "inside":
            self.drag = ("move", p, QRect(self.r))
        else:
            self.drag = ("new", p)
            self.r = None
        self._place_bar(cv)

    @staticmethod
    def _corner_ratio(ax, ay, px, py, ratio):
        """Rectangle from anchor point (ax, ay) to (px, py) with a fixed ratio."""
        w, h = abs(px - ax), abs(py - ay)
        if h == 0 or w / max(h, 1e-6) > ratio:
            h = w / ratio
        else:
            w = h * ratio
        x1 = ax + (w if px >= ax else -w)
        y1 = ay + (h if py >= ay else -h)
        return QRectF(QPointF(ax, ay), QPointF(x1, y1)).normalized()

    def move(self, cv, pt, ev):
        if self.drag is None or not ev.buttons() & LB:
            return
        d = cv.doc
        p = QPointF(min(max(round(pt.x()), 0), d.w), min(max(round(pt.y()), 0), d.h))
        kind = self.drag[0]
        if kind == "new":
            a = self.drag[1]
            rf = self._corner_ratio(a.x(), a.y(), p.x(), p.y(), self.ratio) if self.ratio else QRectF(a, p).normalized()
            self.r = rf.toRect().intersected(d.rect())
        elif kind == "move":
            r0 = self.drag[2]
            dx = int(p.x() - self.drag[1].x())
            dy = int(p.y() - self.drag[1].y())
            dx = max(-r0.x(), min(d.w - (r0.x() + r0.width()), dx))
            dy = max(-r0.y(), min(d.h - (r0.y() + r0.height()), dy))
            self.r = r0.translated(dx, dy)
        else:
            i, r0 = self.drag[1], self.drag[2]
            x0, y0, x1, y1 = r0.x(), r0.y(), r0.x() + r0.width(), r0.y() + r0.height()
            if self.ratio and i < 4:  # corner with fixed ratio: the opposite corner stays in place
                ax, ay = [(x1, y1), (x0, y1), (x0, y0), (x1, y0)][i]
                self.r = self._corner_ratio(ax, ay, p.x(), p.y(), self.ratio).toRect().intersected(d.rect())
            elif self.ratio:  # side with fixed ratio: the other dimension grows along around the center
                cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
                if i in (4, 6):
                    h = abs((y1 if i == 4 else y0) - p.y())
                    w = h * self.ratio
                    top = p.y() if i == 4 else y0
                    self.r = QRectF(cx - w / 2, min(top, top + h), w, h).toRect().intersected(d.rect())
                else:
                    w = abs((x1 if i == 7 else x0) - p.x())
                    h = w / self.ratio
                    left = p.x() if i == 7 else x0
                    self.r = QRectF(left, cy - h / 2, w, h).toRect().intersected(d.rect())
            else:
                px, py = int(p.x()), int(p.y())
                if i in (0, 3, 7):
                    x0 = px
                if i in (1, 2, 5):
                    x1 = px
                if i in (0, 1, 4):
                    y0 = py
                if i in (2, 3, 6):
                    y1 = py
                self.r = QRect(min(x0, x1), min(y0, y1), max(1, abs(x1 - x0)), max(1, abs(y1 - y0)))
        self._to_spins()
        cv.update()
        if self.r is not None:
            self.main.statusBar().showMessage(f"Bijsnijden: {self.r.width()} × {self.r.height()} px")

    def release(self, cv, pt, ev):
        if self.drag and self.drag[0] == "new" and (self.r is None or self.r.width() < 2 or self.r.height() < 2):
            self.r = None
        self.drag = None
        self._to_spins()
        self._place_bar(cv)
        cv.update()

    def double_click(self, cv, pt, ev):
        if self.r is not None and QRectF(self.r).contains(pt):  # double-click in the frame
            self.apply(cv)

    def apply(self, cv):
        if cv is None or self.r is None or self.r.width() < 1 or self.r.height() < 1:
            return
        cv.doc.crop(self.r)
        self.r = None
        self._to_spins()
        self._hide_bars()

    def key(self, cv, ev):
        if ev.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.apply(cv)
            return True
        if ev.key() == Qt.Key.Key_Escape:
            self.clear()
            return True
        return False

    def overlay(self, cv, p):
        if self.r is None:
            self._hide_bars()
            return
        full = QRectF(cv.to_widget(QPointF(0, 0)), cv.to_widget(QPointF(cv.doc.w, cv.doc.h)))
        hs = self._handles(cv)
        inner = QRectF(hs[0], hs[2])
        vs = getattr(cv, "view", None) or {}
        if vs.get("shade", True):  # outside the frame shaded (color and opacity from the preferences)
            path = QPainterPath()
            path.addRect(full)
            path.addRect(inner)
            c = QColor(vs.get("shade_color", "#000000"))
            c.setAlpha(round(255 * vs.get("shade_opacity", 35) / 100))
            p.fillPath(path, c)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(0, 0, 0, 160), 3))
        p.drawRect(inner)
        p.setPen(QPen(QColor(235, 235, 235), 1))
        p.drawRect(inner)
        k = self.HANDLE
        for h in hs:  # hollow squares
            sq = QRectF(h.x() - k, h.y() - k, 2 * k, 2 * k)
            p.setPen(QPen(QColor(0, 0, 0, 180), 3))
            p.drawRect(sq)
            p.setPen(QPen(QColor(240, 240, 240), 1))
            p.drawRect(sq)
        if self.drag is None:
            self._place_bar(cv)

    def deactivate(self):
        self.r = None
        self.drag = None
        self._hide_bars()

    def leave_image(self):
        self.deactivate()
        try:
            self._to_spins()
        except RuntimeError:  # the option bar of another tool is showing
            pass
