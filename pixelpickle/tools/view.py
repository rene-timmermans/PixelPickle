"""Pan, Zoom and Dropper tools."""
from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QColor

from .. import imageops as ops
from .base import LB, RB, Tool, button, check, combo, ipt


class PanTool(Tool):
    context_menu = True
    edits_pixels = False
    cid, glyph = 0xd001, "✋"
    tip = "Sleep om het beeld te verschuiven (ook: spatie of middelste muisknop)"
    cursor = Qt.CursorShape.OpenHandCursor
    is_pan = True


class ZoomTool(Tool):
    edits_pixels = False
    cid, glyph = 0xd002, "🔍"
    tip = "Klik om in te zoomen, rechtsklik om uit te zoomen"

    def options(self):
        return (button("100%", lambda: self.main.canvas() and self.main.canvas().actual_size())
                + button("Passend", lambda: self.main.canvas() and self.main.canvas().fit()))

    def press(self, cv, pt, ev):
        cv.zoom_step(ev.button() == LB, ev.position())


class DropperTool(Tool):
    edits_pixels = False
    cid, glyph = 0xd030, "💧"
    tip = "Klik: voorgrondkleur kiezen, rechtsklik: achtergrondkleur kiezen"

    def options(self):
        return (combo(self.main, "sample_size", "Proefgrootte:", ["1 × 1", "3 × 3", "5 × 5", "7 × 7", "9 × 9", "11 × 11"])
                + check(self.main, "sample_merged", "Alle lagen gebruiken"))

    def pick(self, cv, pt, foreground):
        x, y = ipt(pt)
        d = cv.doc
        if not d.rect().contains(x, y):
            return
        img = cv.cache if self.o["sample_merged"] else d.layer().image
        r = self.o["sample_size"]
        if r == 0:
            c = img.pixelColor(x, y)
        else:
            a = ops.qimage_to_rgba(img.copy(QRect(x - r, y - r, 2 * r + 1, 2 * r + 1).intersected(d.rect())))
            m = a.reshape(-1, 4).mean(axis=0)
            c = QColor(int(m[0]), int(m[1]), int(m[2]))
        c.setAlpha(255)
        self.main.set_color(c, foreground)

    def press(self, cv, pt, ev):
        self.pick(cv, pt, ev.button() == LB)

    def move(self, cv, pt, ev):
        if ev.buttons() & (LB | RB):
            self.pick(cv, pt, bool(ev.buttons() & LB))
