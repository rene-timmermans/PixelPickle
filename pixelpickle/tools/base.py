"""Shared building blocks of the tools: option widgets, cursors and the Tool base class."""
import collections.abc
import math

from PySide6.QtCore import QRect, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPen
from PySide6.QtWidgets import QCheckBox, QComboBox, QDoubleSpinBox, QLabel, QPushButton, QSpinBox, QWidget

from ..psplayout import TOOL_NAMES


LB = Qt.MouseButton.LeftButton
RB = Qt.MouseButton.RightButton
SHIFT = Qt.KeyboardModifier.ShiftModifier
CTRL = Qt.KeyboardModifier.ControlModifier

DEFAULT_OPTS = dict(
    size=25, hardness=100, step=10, density=100, thickness=100, rotation=0, brush_shape=0,
    opacity=100, blend=0, rate=10, tolerance=20, contiguous=True, sample_merged=False,
    cc_tolerance=40, cc_softness=30, cc_contiguous=False,
    sel_shape=0, sel_mode=0, feather=0, antialias=True, lasso_type=0, line_width=3,
    shape_fill=True, shape_stroke=True, radius=0, sym_sides=5, sym_star=True, sym_inner=50,
    preset=0, pen_vector=True, shape_vector=True, pen_mode=1, pen_tracking=10, pen_connect=True, pen_nodes=True, pen_style=0, pen_join=0,
    pen_miter=15, font="Sans Serif", font_size=48, bold=False, italic=False,
    sample_size=0, clone_aligned=True, bg_sampling=0, straighten_mode=0, straighten_crop=False, persp_grid=5, persp_crop=False, scratch_width=10, scratch_ends=0, warp_mode=0, warp_strength=50, warp_edge=0,
    mesh_cols=6, mesh_rows=6, continuous=False,
    target_mode=0, redeye_strength=80, zoom_step=0, match_mode=1, aa_where=0, lasso_range=10,
    lasso_smooth=0, text_units=0, underline=False, text_align=0, text_stroke=0, leading=0, tracking=0,
)


# ---------------------------------------------------------------- option widgets
_RECORD = []  # which options a tool shows (for presets)


def _rec(key):
    _RECORD.append(key)


def recorded_keys(tool):
    _RECORD.clear()
    widgets = tool.options()
    return widgets, list(dict.fromkeys(_RECORD))


class _SpinSlider(QWidget):
    """The strip at the bottom of a SliderSpinBox: draws the bar and sets the value on click and drag.
    Sits on top of the text box so the mouse always reaches the bar."""
    BAR = 3

    def __init__(self, box):
        super().__init__(box)
        self.box = box
        self.setCursor(Qt.CursorShape.SizeHorCursor)
        self._sliding = False

    def _track(self):
        return QRect(0, self.height() - self.BAR, self.width(), self.BAR)

    def paintEvent(self, e):
        b = self._track()
        p = QPainter(self)
        pal = self.box.palette()
        groove = QColor(pal.mid().color())
        groove.setAlpha(110)
        p.fillRect(b, groove)
        fill = QColor(pal.highlight().color())
        if not self.box.isEnabled():
            fill.setAlpha(90)
        n = round(b.width() * self.box.fraction())
        rtl = self.box.layoutDirection() == Qt.LayoutDirection.RightToLeft
        p.fillRect(QRect(b.right() - n + 1 if rtl else b.left(), b.top(), n, b.height()), fill)
        p.end()

    def _set(self, x):
        if self.box.layoutDirection() == Qt.LayoutDirection.RightToLeft:
            x = self.width() - 1 - x
        self.box.set_fraction(max(0.0, min(1.0, x / max(1, self.width() - 1))))

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and self.box.isEnabled():
            self._sliding = True
            self._set(e.position().x())

    def mouseMoveEvent(self, e):
        if self._sliding:
            self._set(e.position().x())

    def mouseReleaseEvent(self, e):
        self._sliding = False


class _SliderMixin:
    """Shared part of SliderSpinBox and SliderDoubleSpinBox: the thin slider bar along the bottom shows the
    value within the range, and clicking or dragging on that strip sets the value immediately (handy for big
    changes). For large ranges (such as size 1 to 999) the bar is quadratic so small values are easy to pick
    as well. The bar sits inside the border of the field, so the height stays the same."""
    GRAB = 6  # height of the strip at the bottom

    def _init_slider(self):
        self.slider = _SpinSlider(self)
        self.valueChanged.connect(self.slider.update)

    def _curve(self):
        return 2.0 if self.maximum() - self.minimum() > 300 else 1.0

    def fraction(self):
        span = self.maximum() - self.minimum()
        t = (self.value() - self.minimum()) / span if span else 0
        return max(0.0, min(1.0, t)) ** (1 / self._curve())

    def _from_fraction(self, t):
        return self.minimum() + (self.maximum() - self.minimum()) * t ** self._curve()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        from PySide6.QtWidgets import QStyle, QStyleOptionSpinBox
        opt = QStyleOptionSpinBox()
        self.initStyleOption(opt)
        up = self.style().subControlRect(QStyle.ComplexControl.CC_SpinBox, opt, QStyle.SubControl.SC_SpinBoxUp, self)
        right = up.left() - 1 if up.isValid() and up.left() > self.width() // 2 else self.width() - 3
        if self.layoutDirection() == Qt.LayoutDirection.RightToLeft and up.isValid() and up.right() < self.width() // 2:
            left, right = up.right() + 2, self.width() - 3
        else:
            left = 3
        self.slider.setGeometry(left, self.height() - self.GRAB - 2, max(4, right - left), self.GRAB)
        self.slider.raise_()


class SliderSpinBox(_SliderMixin, QSpinBox):
    """Whole-number input field with a slider bar along the bottom (see _SliderMixin)."""

    def __init__(self, *a):
        super().__init__(*a)
        self._init_slider()

    def set_fraction(self, t):
        self.setValue(round(self._from_fraction(t)))


class SliderDoubleSpinBox(_SliderMixin, QDoubleSpinBox):
    """Decimal input field with a slider bar along the bottom (see _SliderMixin)."""

    def __init__(self, *a):
        super().__init__(*a)
        self._init_slider()

    def set_fraction(self, t):
        self.setValue(self._from_fraction(t))


def spin(main, key, label, lo, hi, suffix=""):
    _rec(key)
    w = SliderSpinBox()
    w.setRange(lo, hi)
    w.setValue(main.opts[key])
    w.setSuffix(suffix)
    w.setAccelerated(True)
    w.valueChanged.connect(lambda v: main.opts.__setitem__(key, v))
    return [QLabel(label), w]


def combo(main, key, label, items):
    _rec(key)
    w = QComboBox()
    w.addItems(items)
    w.setCurrentIndex(min(main.opts[key], len(items) - 1))
    w.currentIndexChanged.connect(lambda v: main.opts.__setitem__(key, v))
    return ([QLabel(label)] if label else []) + [w]


def check(main, key, label):
    _rec(key)
    w = QCheckBox(label)
    w.setChecked(main.opts[key])
    w.toggled.connect(lambda v: main.opts.__setitem__(key, v))
    return [w]


def button(text, fn):
    b = QPushButton(text)
    b.clicked.connect(fn)
    return [b]


def ipt(pt):
    return int(math.floor(pt.x())), int(math.floor(pt.y()))


def sel_mode_from(ev, default):
    m = ev.modifiers()
    if m & CTRL:
        return "sub"
    if m & SHIFT:
        return "add"
    return ["replace", "add", "sub"][default]


_CURSORS = {}


def tool_cursor(glyph):
    """Cursor: crosshair (the center is the click point) with the tool icon at the bottom right."""
    if glyph in _CURSORS:
        return _CURSORS[glyph]
    from PySide6.QtGui import QCursor, QPixmap
    # 1. draw the icon separately: black line icon in the same style as the toolbar (icons.py);
    #    without a drawing, only the character itself
    from .. import icons
    icon = QImage(20, 20, QImage.Format.Format_ARGB32_Premultiplied)
    icon.fill(Qt.GlobalColor.transparent)
    q = QPainter(icon)
    if glyph in icons.ICONS:
        q.drawPixmap(1, 1, icons.render(glyph, 18, QColor(0, 0, 0)))
    else:
        f = QFont()
        f.setPixelSize(15)
        q.setFont(f)
        q.setPen(QColor(0, 0, 0))
        q.drawText(QRectF(0, 0, 20, 20), Qt.AlignmentFlag.AlignCenter, glyph)
    q.end()
    # 2. white silhouette of the icon, for an outline that is visible on any background
    halo = QImage(icon)
    q = QPainter(halo)
    q.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
    q.fillRect(halo.rect(), QColor(255, 255, 255))
    q.end()
    pm = QPixmap(34, 34)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    c = 8
    for col, w in ((QColor(255, 255, 255), 3), (QColor(0, 0, 0), 1)):
        p.setPen(QPen(col, w))
        p.drawLine(c, 0, c, c - 3)
        p.drawLine(c, c + 3, c, 2 * c)
        p.drawLine(0, c, c - 3, c)
        p.drawLine(c + 3, c, 2 * c, c)
    for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (1, 1), (-1, 1), (1, -1)):
        p.drawImage(13 + dx, 13 + dy, halo)
    p.drawImage(13, 13, icon)
    p.end()
    _CURSORS[glyph] = QCursor(pm, c, c)
    return _CURSORS[glyph]


class Tool:
    edits_pixels = True  # False for tools that do not change pixels of the layer
    cid = 0
    glyph = "?"
    tip = ""

    @property
    def cursor(self):
        # default: crosshair + own icon; tools with a fixed Qt cursor override this
        return tool_cursor(self.glyph)
    is_pan = False
    wants_cursor_overlay = False
    available = True

    def __init__(self, main):
        self.main = main

    @property
    def name(self):
        from ..i18n import tr
        return tr(TOOL_NAMES.get(self.cid, "?"))

    @property
    def o(self):
        return self.main.opts

    def options(self):
        return []

    def press(self, cv, pt, ev): pass
    def move(self, cv, pt, ev): pass
    def release(self, cv, pt, ev): pass
    def double_click(self, cv, pt, ev): pass
    def overlay(self, cv, p): pass
    def key(self, cv, ev): return False
    def deactivate(self): pass

    def leave_image(self):
        """Another image becomes active: forget what was drawn for the previous one."""

    def hover_cursor(self, cv, pt): return None

    # Auto-scroll at the edge while dragging (off for tools where that gets in the way)
    autoscroll = False  # scroll along at the edge: only where needed (point-by-point selecting)

    # Right-click without dragging opens the context menu for tools that do not use the right button themselves
    context_menu = False

    def wants_context_menu(self, cv):
        return self.context_menu

    def context_actions(self, cv):
        """Extra commands at the top of the context menu: [(text, function)]."""
        return []

    def right_click(self, cv, pt):
        """Right-click without dragging; True = handled (then no context menu)."""
        return False


class PlaceholderTool(Tool):
    available = False
    tip = "Dit gereedschap volgt in een volgende versie van PixelPickle."

    def __init__(self, main, cid, glyph):
        super().__init__(main)
        self.cid, self.glyph = cid, glyph

    def press(self, cv, pt, ev):
        self.main.statusBar().showMessage(f"{self.name}: nog niet beschikbaar in deze versie.", 4000)


def draw_dashed(p, path):
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(QColor(255, 255, 255), 0))
    p.drawPath(path)
    p.setPen(QPen(QColor(0, 0, 0), 0, Qt.PenStyle.DashLine))
    p.drawPath(path)


class _AliasOpts(collections.abc.MutableMapping):
    """The normal tool options, but with own keys for a few values (for example a
    separate size per art medium, so a pencil does not take over the size of the brush) and
    fixed values that belong to the medium."""

    def __init__(self, base, alias, fixed):
        self.base, self.alias, self.fixed = base, alias, fixed

    def __getitem__(self, k):
        if k in self.fixed:
            return self.fixed[k]
        return self.base[self.alias.get(k, k)]

    def __setitem__(self, k, v):
        if k not in self.fixed:
            self.base[self.alias.get(k, k)] = v

    def __delitem__(self, k):
        del self.base[self.alias.get(k, k)]

    def __iter__(self):
        return iter(self.base)

    def __len__(self):
        return len(self.base)
