"""Print view: the image on a sheet of paper, what you see is what you get.

The image can be dragged and resized on the sheet with handles, or placed with input fields in millimeters.
With the aspect ratio locked (the default) width and height change together; unlocked they are free.
The image always stays within the printable area of the printer (or the whole sheet when printing
borderless), so nothing on the sheet is cut off and the print matches the preview exactly: both are drawn
by render_page() from the same rectangle in millimeters."""
from PySide6.QtCore import QMarginsF, QPointF, QRectF, QSettings, QSizeF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPageLayout, QPageSize, QPainter, QPainterPath, QPalette, QPen
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QFileDialog, QGridLayout, QGroupBox, QHBoxLayout,
                               QLabel, QMessageBox, QPushButton, QSpinBox, QVBoxLayout, QWidget)

from .i18n import tr
from .printsettings import AdvancedPrintDialog, PrintColors, apply_driver_options
from .tools import SliderDoubleSpinBox
from .tools.base import draw_dashed

MM_PER_INCH = 25.4
MIN_MM = 1.0  # smallest width or height of the image on paper
PAPERS = [(QPageSize.PageSizeId.A3, "A3"), (QPageSize.PageSizeId.A4, "A4"), (QPageSize.PageSizeId.A5, "A5"),
          (QPageSize.PageSizeId.A6, "A6"), (QPageSize.PageSizeId.Letter, "Letter"),
          (QPageSize.PageSizeId.Legal, "Legal")]
PDF = ""  # printer name used for "save as PDF"
BORDERLESS_WORDS = ("borderless", "fullbleed", "full bleed", "randloos", ".fb")

# handles: corners top left, top right, bottom right, bottom left, then the sides top, right, bottom, left
CORNERS = [(0, 0), (1, 0), (1, 1), (0, 1)]
SIDES = [(0.5, 0), (1, 0.5), (0.5, 1), (0, 0.5)]


# ---------------------------------------------------------------- geometry (all in millimeters)
def fit_rect(area, aspect, keep):
    """The largest rectangle within area: with keep the aspect ratio (width / height) is kept and the
    rectangle is centered, otherwise it is the whole area."""
    if not keep:
        return QRectF(area)
    w = min(area.width(), area.height() * aspect)
    h = w / aspect
    return QRectF(area.center().x() - w / 2, area.center().y() - h / 2, w, h)


def clamp_rect(r, area):
    """Move (and if needed shrink) r so that it lies within area."""
    w, h = min(r.width(), area.width()), min(r.height(), area.height())
    x = min(max(r.x(), area.left()), area.right() - w)
    y = min(max(r.y(), area.top()), area.bottom() - h)
    return QRectF(x, y, w, h)


def drag_handle(r, handle, pt, keep, aspect, area):
    """New rectangle when handle (0-3 corners, 4-7 sides) of r is dragged to pt. The opposite corner or side
    stays in place; with keep the aspect ratio is kept (a side then also scales the other direction, around
    the middle). The result stays within area and is never smaller than MIN_MM."""
    if handle < 4:
        fx, fy = CORNERS[handle]
        ax = r.left() if fx else r.right()   # anchor: the opposite corner
        ay = r.top() if fy else r.bottom()
        sx, sy = (1 if fx else -1), (1 if fy else -1)
        maxw = (area.right() - ax) if sx > 0 else (ax - area.left())
        maxh = (area.bottom() - ay) if sy > 0 else (ay - area.top())
        w = max(MIN_MM, (pt.x() - ax) * sx)
        h = max(MIN_MM, (pt.y() - ay) * sy)
        if keep:
            w = max(w, h * aspect)  # follow the direction that was dragged furthest
            w = max(MIN_MM * max(1, aspect), min(w, maxw, maxh * aspect))
            h = w / aspect
        else:
            w, h = min(w, maxw), min(h, maxh)
        x = ax if sx > 0 else ax - w
        y = ay if sy > 0 else ay - h
        return QRectF(x, y, w, h)
    side = handle - 4
    horizontal = side in (1, 3)  # the right or left side changes the width
    if horizontal:
        right = side == 1
        a = r.left() if right else r.right()
        w = max(MIN_MM, (pt.x() - a) if right else (a - pt.x()))
        w = min(w, (area.right() - a) if right else (a - area.left()))
        h = w / aspect if keep else r.height()
        if keep and h > area.height():
            h = area.height()
            w = h * aspect
        x = a if right else a - w
        y = r.center().y() - h / 2
        out = QRectF(x, y, w, h)
    else:
        down = side == 2
        a = r.top() if down else r.bottom()
        h = max(MIN_MM, (pt.y() - a) if down else (a - pt.y()))
        h = min(h, (area.bottom() - a) if down else (a - area.top()))
        w = h * aspect if keep else r.width()
        if keep and w > area.width():
            w = area.width()
            h = w / aspect
        x = r.center().x() - w / 2
        y = a if down else a - h
        out = QRectF(x, y, w, h)
    return clamp_rect(out, area)


def snap_move(r, area, tol):
    """Snap a moved rectangle to the edges and the middle of area when it comes within tol."""
    x, y = r.x(), r.y()
    for edge, target in ((r.left(), area.left()), (r.right(), area.right()), (r.center().x(), area.center().x())):
        if abs(edge - target) < tol:
            x += target - edge
            break
    for edge, target in ((r.top(), area.top()), (r.bottom(), area.bottom()), (r.center().y(), area.center().y())):
        if abs(edge - target) < tol:
            y += target - edge
            break
    return QRectF(x, y, r.width(), r.height())


def render_page(p, px_per_mm, image, place, clip):
    """Draw the image on a painter whose origin is the top left corner of the paper: place is the image
    rectangle in mm, clip the printable area in mm. Used for the preview and for printing alike."""
    p.save()
    p.scale(px_per_mm, px_per_mm)
    p.setClipRect(clip)
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    p.drawImage(place, image)
    p.restore()


# ---------------------------------------------------------------- printers
def borderless_size(info, size_mm):
    """A borderless page size of the printer with the same dimensions as size_mm (portrait), or None.
    Printer drivers offer borderless printing as separate paper sizes, such as "A4 (Borderless)"."""
    if info is None:
        return None
    for ps in info.supportedPageSizes():
        name = (ps.key() + " " + ps.name()).lower()
        if not any(w in name for w in BORDERLESS_WORDS):
            continue
        s = ps.size(QPageSize.Unit.Millimeter)
        a, b = sorted((s.width(), s.height())), sorted((size_mm.width(), size_mm.height()))
        if abs(a[0] - b[0]) < 1.5 and abs(a[1] - b[1]) < 1.5:
            return ps
    return None


class PaperSetup:
    """Paper, orientation and printer together: the sheet and its printable area in mm, and whether
    borderless printing is possible. Without a printer (PDF) the whole sheet is printable."""

    def __init__(self, printer_name, paper_id, landscape, borderless):
        from PySide6.QtPrintSupport import QPrinterInfo
        self.printer_name, self.paper_id, self.landscape = printer_name, paper_id, landscape
        self.info = QPrinterInfo.printerInfo(printer_name) if printer_name else None
        size = QPageSize(paper_id).size(QPageSize.Unit.Millimeter)
        self.paper = QSizeF(size.height(), size.width()) if landscape else QSizeF(size)
        self.borderless_page = borderless_size(self.info, size)
        self.margins = self._minimum_margins()
        self.always_borderless = self.margins.isNull()
        self.can_borderless = self.always_borderless or self.borderless_page is not None
        self.borderless = self.always_borderless or (borderless and self.can_borderless)

    def _minimum_margins(self):
        if self.info is None:
            return QMarginsF()
        from PySide6.QtPrintSupport import QPrinter
        pr = QPrinter(self.info, QPrinter.PrinterMode.HighResolution)
        pr.setPageSize(QPageSize(self.paper_id))
        pr.setPageOrientation(QPageLayout.Orientation.Landscape if self.landscape else QPageLayout.Orientation.Portrait)
        lay = pr.pageLayout()
        m = lay.minimumMargins()
        f = {QPageLayout.Unit.Millimeter: 1.0, QPageLayout.Unit.Point: MM_PER_INCH / 72,
             QPageLayout.Unit.Inch: MM_PER_INCH, QPageLayout.Unit.Cicero: MM_PER_INCH / 72 * 12,
             QPageLayout.Unit.Didot: 0.376}.get(lay.units(), 1.0)
        return QMarginsF(m.left() * f, m.top() * f, m.right() * f, m.bottom() * f)

    def sheet(self):
        return QRectF(0, 0, self.paper.width(), self.paper.height())

    def printable(self):
        """The area the image may cover: the whole sheet when borderless, otherwise within the margins."""
        if self.borderless:
            return self.sheet()
        return self.sheet().marginsRemoved(self.margins)

    def make_printer(self):
        from PySide6.QtPrintSupport import QPrinter
        pr = QPrinter(self.info, QPrinter.PrinterMode.HighResolution) if self.info else \
            QPrinter(QPrinter.PrinterMode.HighResolution)
        if self.info is None:
            pr.setOutputFormat(QPrinter.OutputFormat.PdfFormat)
        self.apply_page(pr)
        return pr

    def apply_page(self, pr):
        page = self.borderless_page if (self.borderless and self.borderless_page is not None) else QPageSize(self.paper_id)
        pr.setPageSize(page)
        pr.setPageOrientation(QPageLayout.Orientation.Landscape if self.landscape else QPageLayout.Orientation.Portrait)
        pr.setFullPage(True)  # painter origin = corner of the paper, so the mm positions are exact


# ---------------------------------------------------------------- the sheet on screen
class PageView(QWidget):
    """The sheet with the image: drag the image to move it, drag the handles to resize it."""
    changed = Signal()
    HS = 5  # handle size, as with the Pick tool
    PAD = 36  # room around the sheet, also for the rulers above and to the left of it
    RULER_GAP = 3  # between the sheet and the ruler ticks

    def __init__(self, dlg):
        super().__init__()
        self.dlg = dlg
        self.drag = None  # ("move" | handle index, start point in mm, start rectangle)
        self.setMinimumSize(360, 360)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._thumb = None
        self._proof = None

    # mm <-> widget
    def _scale(self):
        s = self.dlg.setup.paper
        return min((self.width() - 2 * self.PAD) / s.width(), (self.height() - 2 * self.PAD) / s.height())

    def _origin(self):
        k, s = self._scale(), self.dlg.setup.paper
        return QPointF((self.width() - s.width() * k) / 2, (self.height() - s.height() * k) / 2)

    def to_widget(self, pt):
        k, o = self._scale(), self._origin()
        return QPointF(o.x() + pt.x() * k, o.y() + pt.y() * k)

    def to_mm(self, pt):
        k, o = self._scale(), self._origin()
        return QPointF((pt.x() - o.x()) / k, (pt.y() - o.y()) / k)

    def _handle_points(self):
        r = self.dlg.place
        return [QPointF(r.left() + fx * r.width(), r.top() + fy * r.height()) for fx, fy in CORNERS + SIDES]

    def _hit(self, pos):
        for i, q in enumerate(self._handle_points()):
            w = self.to_widget(q)
            if abs(w.x() - pos.x()) <= self.HS + 2 and abs(w.y() - pos.y()) <= self.HS + 2:
                return i
        return "move" if self.dlg.place.contains(self.to_mm(pos)) else None

    def _cursor(self, hit):
        if hit is None:
            return Qt.CursorShape.ArrowCursor
        if hit == "move":
            return Qt.CursorShape.SizeAllCursor
        diag, anti = Qt.CursorShape.SizeFDiagCursor, Qt.CursorShape.SizeBDiagCursor
        ver, hor = Qt.CursorShape.SizeVerCursor, Qt.CursorShape.SizeHorCursor
        return [diag, anti, diag, anti, ver, hor, ver, hor][hit]

    def mousePressEvent(self, e):
        if e.button() != Qt.MouseButton.LeftButton:
            return
        hit = self._hit(e.position())
        if hit is not None:
            self.drag = (hit, self.to_mm(e.position()), QRectF(self.dlg.place))

    def mouseMoveEvent(self, e):
        if self.drag is None:
            self.setCursor(self._cursor(self._hit(e.position())))
            return
        hit, start, r0 = self.drag
        pt = self.to_mm(e.position())
        area = self.dlg.setup.printable()
        if hit == "move":
            r = r0.translated(pt - start)
            if not (e.modifiers() & Qt.KeyboardModifier.ShiftModifier):  # Shift: no snapping
                r = snap_move(r, area, 6 / self._scale())
            self.dlg.set_place(clamp_rect(r, area))
        else:
            self.dlg.set_place(drag_handle(r0, hit, pt, self.dlg.keep(), self.dlg.aspect, area))

    def mouseReleaseEvent(self, e):
        if self.drag is not None:
            self.drag = None
            self.update()  # the accent lines on the rulers go away

    def keyPressEvent(self, e):
        """Arrow keys move the image by 1 mm, with Shift by 10 mm."""
        step = 10.0 if e.modifiers() & Qt.KeyboardModifier.ShiftModifier else 1.0
        d = {Qt.Key.Key_Left: (-step, 0), Qt.Key.Key_Right: (step, 0),
             Qt.Key.Key_Up: (0, -step), Qt.Key.Key_Down: (0, step)}.get(e.key())
        if d is None:
            return super().keyPressEvent(e)
        self.dlg.set_place(clamp_rect(self.dlg.place.translated(*d), self.dlg.setup.printable()))

    def thumb(self):
        """The image scaled down once for drawing on screen (smooth and fast)."""
        if self._thumb is None:
            img = self.dlg.image
            m = 1600
            self._thumb = img if max(img.width(), img.height()) <= m else img.scaled(
                m, m, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
        colors = self.dlg.colors
        if self._proof is None or self._proof[0] != colors:
            self._proof = (colors, colors.apply(self._thumb))
        return self._proof[1]

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), self.palette().dark())
        setup, k, o = self.dlg.setup, self._scale(), self._origin()
        sheet = QRectF(o, QSizeF(setup.paper.width() * k, setup.paper.height() * k))
        p.fillRect(sheet.translated(3, 3), QColor(0, 0, 0, 70))  # shadow
        p.fillRect(sheet, QColor(255, 255, 255))
        p.save()
        p.translate(o)
        render_page(p, k, self.thumb(), self.dlg.place, setup.printable())
        p.restore()
        if not setup.borderless:  # printable area: a thin dotted line
            pa = setup.printable()
            p.setPen(QPen(QColor(150, 150, 150), 0, Qt.PenStyle.DotLine))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRect(QRectF(self.to_widget(pa.topLeft()), self.to_widget(pa.bottomRight())))
        p.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        self._paint_rulers(p, sheet)
        path = QPainterPath()
        r = self.dlg.place
        path.addRect(QRectF(self.to_widget(r.topLeft()), self.to_widget(r.bottomRight())))
        draw_dashed(p, path)
        p.setPen(QPen(QColor(60, 60, 60), 1))
        p.setBrush(QColor(255, 255, 255))
        for q in self._handle_points():
            w = self.to_widget(q)
            p.drawRect(QRectF(w.x() - self.HS / 2 - 1, w.y() - self.HS / 2 - 1, self.HS + 2, self.HS + 2))
        p.end()

    def ruler_ticks(self, length_mm):
        """(mm, tick length in px, label or None) along one sheet edge: a tick per cm, longer every 5 cm with
        its number, longest every 10 cm. Zero is labeled "0 cm"."""
        out = []
        for mm in range(0, int(length_mm) + 1, 10):
            if mm % 100 == 0:
                ln = 12
            elif mm % 50 == 0:
                ln = 8
            else:
                ln = 4
            label = ("0 cm" if mm == 0 else str(mm // 10)) if mm % 50 == 0 else None
            out.append((mm, ln, label))
        return out

    def _paint_rulers(self, p, sheet):
        """Centimeter rulers above and to the left of the sheet. While the image is dragged or resized, its
        edges light up on the rulers in the accent color, so you see where it ends up."""
        k, paper, gap = self._scale(), self.dlg.setup.paper, self.RULER_GAP
        col = self.palette().color(QPalette.ColorRole.WindowText)
        col.setAlpha(170)
        font = QFont(self.font())
        font.setPointSizeF(max(6.0, font.pointSizeF() * 0.75))
        p.setFont(font)
        fm = p.fontMetrics()
        p.setPen(QPen(col, 1))
        top, left = sheet.top() - gap, sheet.left() - gap
        for mm, ln, label in self.ruler_ticks(paper.width()):
            x = round(sheet.left() + mm * k)
            p.drawLine(QPointF(x, top - ln), QPointF(x, top))
            if label:
                w = fm.horizontalAdvance(label)
                p.drawText(QPointF(x if mm == 0 else x - w / 2, top - ln - 3), label)
        for mm, ln, label in self.ruler_ticks(paper.height()):
            y = round(sheet.top() + mm * k)
            p.drawLine(QPointF(left - ln, y), QPointF(left, y))
            if label and mm:
                w = fm.horizontalAdvance(label)
                p.drawText(QPointF(left - ln - 3 - w, y + fm.capHeight() / 2), label)
        if self.drag is None:
            return
        # the image edges on both rulers, with a faint band in between
        accent = self.palette().color(QPalette.ColorRole.Highlight)
        band = QColor(accent)
        band.setAlpha(60)
        r = self.dlg.place
        x0, x1 = sheet.left() + r.left() * k, sheet.left() + r.right() * k
        y0, y1 = sheet.top() + r.top() * k, sheet.top() + r.bottom() * k
        p.fillRect(QRectF(x0, top - 12, x1 - x0, 12), band)
        p.fillRect(QRectF(left - 12, y0, 12, y1 - y0), band)
        p.setPen(QPen(accent, 2))
        for x in (x0, x1):
            p.drawLine(QPointF(x, top - 14), QPointF(x, top))
        for y in (y0, y1):
            p.drawLine(QPointF(left - 14, y), QPointF(left, y))


# ---------------------------------------------------------------- the window
class PrintPreviewDialog(QDialog):
    def __init__(self, main, doc):
        super().__init__(main)
        self.setWindowTitle(tr("Afdrukweergave"))
        self.main, self.doc = main, doc
        self.image = doc.flattened(QColor(255, 255, 255))
        self.job_settings = {}  # accepted settings by destination for this print session
        self.aspect = self.image.width() / max(1, self.image.height())
        self.dpi = max(1.0, 72 * doc.px_per_pt)
        self._busy = False
        st = self.settings = QSettings("PixelPickle", "PixelPickle")

        from PySide6.QtPrintSupport import QPrinterInfo
        self.printer_box = QComboBox()
        names = QPrinterInfo.availablePrinterNames()
        default = QPrinterInfo.defaultPrinterName()
        for n in names:
            self.printer_box.addItem(n, n)
        self.printer_box.addItem(tr("Opslaan als PDF"), PDF)
        # A CUPS queue can be installed without being the system default.
        fallback = default if default in names else (names[0] if len(names) == 1 else PDF)
        want = st.value("print_printer", fallback)
        i = self.printer_box.findData(want)
        self.printer_box.setCurrentIndex(i if i >= 0 else self.printer_box.findData(fallback))
        self.paper_box = QComboBox()
        for pid, name in PAPERS:
            self.paper_box.addItem(name, pid)
        i = self.paper_box.findText(st.value("print_paper", "A4"))
        self.paper_box.setCurrentIndex(i if i >= 0 else 1)
        self.orient_box = QComboBox()
        self.orient_box.addItems([tr("Staand"), tr("Liggend")])
        self.orient_box.setCurrentIndex(int(st.value("print_landscape", 1 if self.aspect > 1 else 0)))
        self.borderless_box = QCheckBox(tr("Randloos afdrukken"))
        self.borderless_box.setChecked(st.value("print_borderless", "false") == "true")
        self.copies = QSpinBox()
        self.copies.setRange(1, 99)

        def field(suffix, decimals=1):
            s = SliderDoubleSpinBox()
            s.setDecimals(decimals)
            s.setSuffix(suffix)
            s.setAccelerated(True)
            s.setKeyboardTracking(False)
            s.valueChanged.connect(self._fields_changed)
            return s
        self.left, self.top = field(" mm"), field(" mm")
        self.width_f, self.height_f = field(" mm"), field(" mm")
        self.scale_f = field(" %")
        self.lock = QCheckBox(tr("Verhouding ontgrendelen"))
        self.lock.setToolTip(tr("Breedte en hoogte los van elkaar instellen; de afbeelding wordt dan uitgerekt."))
        self.ppi = QLabel()

        self.view = PageView(self)
        b_fill, b_actual, b_center = (QPushButton(tr("Papiervullend")), QPushButton(tr("Ware grootte")),
                                      QPushButton(tr("Centreren")))
        b_fill.clicked.connect(self.fill_paper)
        b_actual.clicked.connect(self.actual_size)
        b_center.clicked.connect(self.center)

        paper = QGroupBox(tr("Papier"))
        g = QGridLayout(paper)
        for row, (label, w) in enumerate(((tr("Printer:"), self.printer_box), (tr("Formaat:"), self.paper_box),
                                          (tr("Afdrukstand:"), self.orient_box))):
            g.addWidget(QLabel(label), row, 0)
            g.addWidget(w, row, 1)
        g.addWidget(self.borderless_box, 3, 0, 1, 2)
        self.advanced = QPushButton(tr("Geavanceerde instellingen"))
        self.advanced.clicked.connect(self._advanced_settings)
        g.addWidget(self.advanced, 4, 0, 1, 2)

        place = QGroupBox(tr("Plaats en afmeting"))
        g = QGridLayout(place)
        # labels above the fields, like in the options bar
        for col, (label, w) in enumerate(((tr("Links:"), self.left), (tr("Boven:"), self.top))):
            g.addWidget(QLabel(label), 0, col)
            g.addWidget(w, 1, col)
        for col, (label, w) in enumerate(((tr("Breedte:"), self.width_f), (tr("Hoogte:"), self.height_f))):
            g.addWidget(QLabel(label), 2, col)
            g.addWidget(w, 3, col)
        g.addWidget(QLabel(tr("Schaal:")), 4, 0)
        g.addWidget(self.scale_f, 5, 0)
        g.addWidget(self.ppi, 5, 1)
        g.addWidget(self.lock, 6, 0, 1, 2)
        buttons = QHBoxLayout()
        for b in (b_fill, b_actual, b_center):
            buttons.addWidget(b)
        g.addLayout(buttons, 7, 0, 1, 2)

        b_print, b_close = QPushButton(tr("Afdrukken")), QPushButton(tr("Sluiten"))
        b_print.setDefault(True)
        b_print.clicked.connect(self.print_now)
        b_close.clicked.connect(self.reject)
        copies = QHBoxLayout()
        copies.addWidget(QLabel(tr("Exemplaren:")))
        copies.addWidget(self.copies)
        copies.addStretch(1)
        end = QHBoxLayout()
        end.addStretch(1)
        end.addWidget(b_print)
        end.addWidget(b_close)

        side = QVBoxLayout()
        side.addWidget(paper)
        side.addWidget(place)
        side.addStretch(1)
        side.addLayout(copies)
        side.addLayout(end)
        lay = QHBoxLayout(self)
        lay.addWidget(self.view, 1)
        lay.addLayout(side)
        self.resize(980, 700)

        self.setup = self._make_setup()
        self._load_job_settings()
        # the placement of the previous time, for this image; only while the paper and the image size are the
        # same (after cropping or resizing the image is placed afresh)
        saved = getattr(doc, "print_place", None)
        if saved and saved[0] == (self.setup.paper_id, self.setup.landscape, self.image.size()):
            self.lock.setChecked(saved[2])
            self.place = clamp_rect(saved[1], self.setup.printable())
        else:
            self.place = fit_rect(self.setup.printable(), self.aspect, True)
        self.lock.toggled.connect(self._lock_toggled)
        for box in (self.printer_box, self.paper_box, self.orient_box):
            box.currentIndexChanged.connect(self._paper_changed)
        self.borderless_box.toggled.connect(self._paper_changed)
        self._sync()

    # ------------------------------------------------ state
    def keep(self):
        return not self.lock.isChecked()

    def _make_setup(self):
        return PaperSetup(self.printer_box.currentData(), self.paper_box.currentData(),
                          self.orient_box.currentIndex() == 1, self.borderless_box.isChecked())

    def _load_job_settings(self):
        from PySide6.QtPrintSupport import QPrinter
        info = self.setup.info
        gray = QPrinter.ColorMode.GrayScale
        self.monochrome = bool(info and set(info.supportedColorModes()) == {gray})
        default = PrintColors(grayscale=self.monochrome or bool(info and info.defaultColorMode() == gray))
        self.colors, self.driver_options = self.job_settings.get(self.setup.printer_name, (default, {}))

    def _preview_colors(self, colors):
        self.colors = colors
        self.view.update()

    def _advanced_settings(self):
        saved = self.colors
        dlg = AdvancedPrintDialog(self, self.setup, saved, self.driver_options, self.monochrome)
        dlg.colorsChanged.connect(self._preview_colors)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self._preview_colors(dlg.colors())
            self.driver_options = dlg.options()
            self.job_settings[self.setup.printer_name] = (self.colors, self.driver_options)
        else:
            self._preview_colors(saved)
        dlg.deleteLater()

    def set_place(self, r):
        self.place = QRectF(r)
        self._sync()

    def actual_mm(self):
        """Size of the image at its own resolution, in mm."""
        return QSizeF(self.image.width() / self.dpi * MM_PER_INCH, self.image.height() / self.dpi * MM_PER_INCH)

    def _sync(self):
        """Put the placement in the fields and redraw the sheet."""
        self._busy = True
        area, r, keep = self.setup.printable(), self.place, self.keep()
        self.left.setRange(area.left(), area.right() - r.width())
        self.top.setRange(area.top(), area.bottom() - r.height())
        if keep:
            maxw = min(area.width(), area.height() * self.aspect)
            self.width_f.setRange(MIN_MM * max(1, self.aspect), maxw)
            self.height_f.setRange(MIN_MM * max(1, 1 / self.aspect), maxw / self.aspect)
        else:
            self.width_f.setRange(MIN_MM, area.width())
            self.height_f.setRange(MIN_MM, area.height())
        a = self.actual_mm()
        self.scale_f.setRange(0.1, max(0.2, self.width_f.maximum() / a.width() * 100))
        for f, v in ((self.left, r.left()), (self.top, r.top()), (self.width_f, r.width()),
                     (self.height_f, r.height()), (self.scale_f, r.width() / a.width() * 100)):
            f.setValue(v)
        self.scale_f.setEnabled(keep)
        ppx = self.image.width() / (r.width() / MM_PER_INCH)
        ppy = self.image.height() / (r.height() / MM_PER_INCH)
        self.ppi.setText(f"{round(ppx)} ppi" if keep or abs(ppx - ppy) < 1
                         else f"{round(ppx)} × {round(ppy)} ppi")
        self.borderless_box.setEnabled(self.setup.can_borderless and not self.setup.always_borderless)
        if self.setup.always_borderless:
            self.borderless_box.setToolTip(tr("Hier wordt altijd tot de rand van het papier afgedrukt."))
        elif not self.setup.can_borderless:
            self.borderless_box.setToolTip(tr("Deze printer kan niet randloos afdrukken op dit papierformaat."))
        else:
            self.borderless_box.setToolTip("")
        self._busy = False
        self.doc.print_place = ((self.setup.paper_id, self.setup.landscape, self.image.size()), QRectF(r),
                                self.lock.isChecked())
        self.view.update()

    def _fields_changed(self):
        if self._busy:
            return
        area, keep = self.setup.printable(), self.keep()
        r = QRectF(self.place)
        s = self.sender()
        if s is self.left or s is self.top:
            r.moveTo(self.left.value(), self.top.value())
        elif s is self.width_f:
            w = self.width_f.value()
            r.setSize(QSizeF(w, w / self.aspect if keep else r.height()))
        elif s is self.height_f:
            h = self.height_f.value()
            r.setSize(QSizeF(h * self.aspect if keep else r.width(), h))
        elif s is self.scale_f:
            a = self.actual_mm()
            f = self.scale_f.value() / 100
            r.setSize(QSizeF(a.width() * f, a.height() * f))
        self.set_place(clamp_rect(r, area))

    def _lock_toggled(self, unlocked):
        if not unlocked:  # locked again: back to the aspect ratio of the image, around the middle
            c = self.place.center()
            w = self.place.width()
            r = QRectF(0, 0, w, w / self.aspect)
            r.moveCenter(c)
            area = self.setup.printable()
            if r.height() > area.height():
                r = fit_rect(area, self.aspect, True)
                r.moveCenter(QPointF(c.x(), area.center().y()))
            self.place = clamp_rect(r, area)
        self._sync()

    def _paper_changed(self):
        old = self.setup.printable()
        rel = QPointF((self.place.center().x() - old.left()) / old.width(),
                      (self.place.center().y() - old.top()) / old.height())
        filled = abs(self.place.width() - fit_rect(old, self.aspect, self.keep()).width()) < 0.05 and \
            abs(self.place.height() - fit_rect(old, self.aspect, self.keep()).height()) < 0.05
        self.setup = self._make_setup()
        self._load_job_settings()
        area = self.setup.printable()
        if filled:  # was paper-filling: stays paper-filling on the new sheet
            self.place = fit_rect(area, self.aspect, self.keep())
        else:  # same size (smaller if it no longer fits), at the same relative place
            r = QRectF(self.place)
            if r.width() > area.width() or r.height() > area.height():
                k = min(area.width() / r.width(), area.height() / r.height())
                r.setSize(QSizeF(r.width() * k, r.height() * k))
            r.moveCenter(QPointF(area.left() + rel.x() * area.width(), area.top() + rel.y() * area.height()))
            self.place = clamp_rect(r, area)
        st = self.settings
        st.setValue("print_printer", self.printer_box.currentData())
        st.setValue("print_paper", self.paper_box.currentText())
        st.setValue("print_landscape", self.orient_box.currentIndex())
        st.setValue("print_borderless", "true" if self.borderless_box.isChecked() else "false")
        self._sync()

    # ------------------------------------------------ buttons
    def fill_paper(self):
        """As large as the printable area allows; with the aspect ratio unlocked the whole area."""
        self.set_place(fit_rect(self.setup.printable(), self.aspect, self.keep()))

    def actual_size(self):
        """Size according to the resolution of the image (smaller if that does not fit), centered."""
        area, a = self.setup.printable(), self.actual_mm()
        k = min(1.0, area.width() / a.width(), area.height() / a.height())
        r = QRectF(0, 0, a.width() * k, a.height() * k)
        r.moveCenter(area.center())
        self.set_place(r)

    def center(self):
        r = QRectF(self.place)
        r.moveCenter(self.setup.printable().center())
        self.set_place(r)

    def paint_on(self, printer):
        """Print the page as shown."""
        p = QPainter()
        if not p.begin(printer):
            return False
        render_page(p, printer.resolution() / MM_PER_INCH, self.colors.apply(self.image), self.place, self.setup.printable())
        return p.end()

    def print_now(self):
        from PySide6.QtPrintSupport import QPrinter
        pr = self.setup.make_printer()
        options = self.driver_options.copy()
        show_properties = options.pop("system-properties", False)
        if self.setup.info is not None:
            if self.setup.info.isNull() or not pr.isValid() or pr.outputFormat() != QPrinter.OutputFormat.NativeFormat:
                QMessageBox.warning(self, tr("Afdrukweergave"), tr("De printer is niet beschikbaar."))
                return
            if not apply_driver_options(pr, options):
                QMessageBox.warning(self, tr("Afdrukweergave"), tr("De printer accepteert deze instellingen niet."))
                return
            pr.setColorMode(QPrinter.ColorMode.GrayScale if self.colors.grayscale else QPrinter.ColorMode.Color)
        pr.setCopyCount(self.copies.value())
        pr.setDocName(self.doc.title().removesuffix(" *"))
        if self.setup.info is not None and show_properties:
            from PySide6.QtPrintSupport import QPrintDialog
            native = QPrintDialog(pr, self)
            native.setOptions(QPrintDialog.PrintDialogOption(0))
            if native.exec() != QDialog.DialogCode.Accepted:
                return
            if pr.printerName() != self.setup.printer_name or pr.outputFileName():
                QMessageBox.information(self, tr("Afdrukweergave"), tr("Kies de gewenste printer in de afdrukweergave."))
                return
            self.setup.apply_page(pr)
        if self.setup.info is None:
            import os
            from .paths import pictures_dir
            base = os.path.splitext(os.path.basename(self.doc.path))[0] if self.doc.path else self.doc.untitled
            path, _ = QFileDialog.getSaveFileName(self, tr("Opslaan als PDF"),
                                                  os.path.join(pictures_dir(), base + ".pdf"), "PDF (*.pdf)")
            if not path:
                return
            if not path.lower().endswith(".pdf"):
                path += ".pdf"
            pr.setOutputFileName(path)
        if not pr.isValid():
            QMessageBox.warning(self, tr("Afdrukweergave"), tr("De printer is niet beschikbaar."))
            return
        if self.paint_on(pr):
            self.accept()
        else:
            QMessageBox.warning(self, tr("Afdrukweergave"), tr("Afdrukken mislukt."))
