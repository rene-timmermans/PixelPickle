"""Print view: placing the image on paper (dragging, handles, input fields, aspect ratio lock, paper-filling),
borderless printing and printing exactly as shown:
QT_QPA_PLATFORM=offscreen .venv/bin/python tests/test_printpreview.py"""
import os
import sys
import tempfile
from types import SimpleNamespace
from unittest.mock import Mock, patch
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
os.environ["XDG_DATA_HOME"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from PySide6.QtCore import QEvent, QPointF, QRect, QRectF, QSize, QSizeF, Qt, QTimer  # noqa: E402
from PySide6.QtGui import QColor, QImage, QMouseEvent, QPageSize, QPainter, QPalette  # noqa: E402
from PySide6.QtPrintSupport import QPrinter  # noqa: E402
from PySide6.QtWidgets import QApplication, QFileDialog  # noqa: E402

app = QApplication(sys.argv)
from pixelpickle import printpreview as pp  # noqa: E402
from pixelpickle.document import Document  # noqa: E402
from pixelpickle.mainwindow import MainWindow  # noqa: E402
from pixelpickle import printsettings  # noqa: E402
from pixelpickle.printdriver import name_media, ppd_options, queue_options  # noqa: E402
from pixelpickle.printsettings import PrintColors, apply_driver_options  # noqa: E402

tmp = tempfile.mkdtemp()


def near(a, b, tol=0.05):
    return abs(a - b) <= tol


def same(r, x, y, w, h, tol=0.05):
    return near(r.x(), x, tol) and near(r.y(), y, tol) and near(r.width(), w, tol) and near(r.height(), h, tol)


# ---------------------------------------------------------------- geometry
area = QRectF(5, 5, 200, 287)
r = pp.fit_rect(area, 2.0, True)
assert same(r, 5, 148.5 - 50, 200, 100), r
assert same(pp.fit_rect(area, 2.0, False), 5, 5, 200, 287)
assert same(pp.clamp_rect(QRectF(-10, 280, 50, 50), area), 5, 242, 50, 50)
assert same(pp.clamp_rect(QRectF(0, 0, 300, 20), area), 5, 5, 200, 20), "too wide: shrinks to the area"
print("1 Paper-filling and staying within the printable area")

r0 = QRectF(50, 50, 100, 50)  # aspect 2
# bottom right corner, locked: the top left stays, the ratio stays
r = pp.drag_handle(r0, 2, QPointF(170, 70), True, 2.0, area)
assert same(r, 50, 50, 120, 60), r
# unlocked: width and height free
r = pp.drag_handle(r0, 2, QPointF(170, 70), False, 2.0, area)
assert same(r, 50, 50, 120, 20), r
# top left corner, unlocked: the bottom right stays
r = pp.drag_handle(r0, 0, QPointF(40, 30), False, 2.0, area)
assert same(r, 40, 30, 110, 70), r
# right side unlocked: only the width; locked: the height follows around the middle
r = pp.drag_handle(r0, 5, QPointF(180, 0), False, 2.0, area)
assert same(r, 50, 50, 130, 50), r
r = pp.drag_handle(r0, 5, QPointF(180, 0), True, 2.0, area)
assert same(r, 50, 42.5, 130, 65), r
# bottom side unlocked: only the height
r = pp.drag_handle(r0, 6, QPointF(0, 120), False, 2.0, area)
assert same(r, 50, 50, 100, 70), r
# never beyond the printable area, never smaller than the minimum, never flipped
r = pp.drag_handle(r0, 2, QPointF(900, 900), True, 2.0, area)
assert r.right() <= area.right() + 1e-6 and near(r.width() / r.height(), 2.0), r
r = pp.drag_handle(r0, 2, QPointF(900, 900), False, 2.0, area)
assert same(r, 50, 50, 155, 242), r
r = pp.drag_handle(r0, 2, QPointF(0, 0), False, 2.0, area)
assert r.width() >= pp.MIN_MM and r.height() >= pp.MIN_MM and same(r, 50, 50, 1, 1), r
print("2 Handles: corners and sides, with and without a fixed aspect ratio")

r = pp.snap_move(QRectF(7, 120, 50, 50), area, 3)
assert same(r, 5, 120, 50, 50), r
r = pp.snap_move(QRectF(79, 40, 50, 50), area, 3)
assert near(r.center().x(), area.center().x()), r
print("3 Snapping to the edges and the middle when moving")


# ---------------------------------------------------------------- borderless page sizes
class FakeInfo:
    def __init__(self, sizes):
        self.sizes = sizes

    def supportedPageSizes(self):
        return self.sizes


a4 = QPageSize(QPageSize.PageSizeId.A4).size(QPageSize.Unit.Millimeter)
bl = QPageSize(QSizeF(210, 297), QPageSize.Unit.Millimeter, "A4 (Borderless)")
assert pp.borderless_size(FakeInfo([QPageSize(QPageSize.PageSizeId.A4), bl]), a4) is bl
assert pp.borderless_size(FakeInfo([QPageSize(QPageSize.PageSizeId.A4)]), a4) is None
bl5 = QPageSize(QSizeF(148, 210), QPageSize.Unit.Millimeter, "A5 Borderless")
assert pp.borderless_size(FakeInfo([bl5]), a4) is None, "another size does not count"
assert pp.borderless_size(None, a4) is None
print("4 Borderless paper sizes of the printer are recognized")

# ---------------------------------------------------------------- the window
w = MainWindow(); w.show()
d = Document(400, 200, QColor(255, 255, 255))  # aspect 2
q = QPainter(d.layers[0].image); q.fillRect(0, 0, 400, 200, QColor(200, 0, 0)); q.end()
d.px_per_pt = 100 / 72  # 100 dpi: actual size 101.6 x 50.8 mm
w.add_document(d); app.processEvents()
tb = w.std_toolbar.actions()
assert w.actions_by_id[0x82ec] in tb and 0x812e not in w.actions_by_id, "only Print, no separate print view"

# A fresh profile with an installed queue but no system default must open the physical printer.
from PySide6.QtPrintSupport import QPrinterInfo  # noqa: E402
from PySide6.QtCore import QSettings  # noqa: E402
settings = QSettings("PixelPickle", "PixelPickle")
with patch.object(QPrinterInfo, "availablePrinterNames", return_value=["Studio"]), \
     patch.object(QPrinterInfo, "defaultPrinterName", return_value=""), \
     patch.object(QPrinterInfo, "printerInfo", return_value=None):
    fresh = pp.PrintPreviewDialog(w, d)
    assert fresh.printer_box.currentData() == "Studio"
    fresh.close()
    settings.setValue("print_printer", pp.PDF)
    saved_pdf = pp.PrintPreviewDialog(w, d)
    assert saved_pdf.printer_box.currentData() == pp.PDF
    saved_pdf.close()
    settings.remove("print_printer")

dlg = pp.PrintPreviewDialog(w, d)
dlg.printer_box.setCurrentIndex(dlg.printer_box.findData(pp.PDF))
dlg.paper_box.setCurrentIndex(dlg.paper_box.findText("A4"))
dlg.orient_box.setCurrentIndex(0)
dlg.show(); app.processEvents()
assert [dlg.paper_box.itemText(i) for i in range(dlg.paper_box.count())] == ["A3", "A4", "A5", "A6", "Letter", "Legal"]
assert dlg.setup.always_borderless and not dlg.borderless_box.isEnabled(), "PDF: always to the edge"
sheet = dlg.setup.sheet()
assert near(sheet.width(), 210, 0.5) and near(sheet.height(), 297, 0.5)

dlg.fill_paper()
assert near(dlg.place.width(), sheet.width()) and near(dlg.place.height(), sheet.width() / 2), dlg.place
assert near(dlg.place.center().y(), sheet.height() / 2)
dlg.actual_size()
assert near(dlg.place.width(), 101.6) and near(dlg.place.height(), 50.8) and near(dlg.scale_f.value(), 100)
assert dlg.ppi.text() == "100 ppi", dlg.ppi.text()
print("5 Paper-filling and actual size in the window")

# input fields: locked, width changes the height as well
dlg.width_f.setValue(150)
assert near(dlg.place.height(), 75) and near(dlg.height_f.value(), 75)
dlg.left.setValue(20); dlg.top.setValue(30)
assert same(dlg.place, 20, 30, 150, 75)
dlg.scale_f.setValue(50)
assert near(dlg.place.width(), 50.8) and near(dlg.place.height(), 25.4)
# the fields cannot go past the paper: maximum width while locked = paper-filling
assert near(dlg.width_f.maximum(), sheet.width())
assert not dlg.lock.isChecked() and dlg.keep()
print("6 Input fields with a fixed aspect ratio")

# unlocked: width and height free, and with the fields the image can be made paper-filling
dlg.lock.setChecked(True)
assert not dlg.scale_f.isEnabled()
dlg.height_f.setValue(100)
assert near(dlg.place.height(), 100) and near(dlg.place.width(), 50.8), dlg.place
dlg.width_f.setValue(dlg.width_f.maximum()); dlg.height_f.setValue(dlg.height_f.maximum())
dlg.left.setValue(dlg.left.minimum()); dlg.top.setValue(dlg.top.minimum())
assert same(dlg.place, 0, 0, sheet.width(), sheet.height(), 0.06), dlg.place
assert "×" in dlg.ppi.text()
dlg.fill_paper()
assert same(dlg.place, 0, 0, sheet.width(), sheet.height(), 0.06)
# lock again: back to the ratio of the image
dlg.lock.setChecked(False)
assert near(dlg.place.width() / dlg.place.height(), 2.0, 0.01)
print("7 Unlocked aspect ratio: width and height free, paper-filling by hand or with the button")


# dragging on the sheet
def mouse(t, pos, mods=Qt.KeyboardModifier.NoModifier):
    btn = Qt.MouseButton.LeftButton
    buttons = btn if t != QEvent.Type.MouseButtonRelease else Qt.MouseButton.NoButton
    return QMouseEvent(t, QPointF(pos), QPointF(pos), btn, buttons, mods)


def drag(view, a, b, mods=Qt.KeyboardModifier.NoModifier):
    view.mousePressEvent(mouse(QEvent.Type.MouseButtonPress, a, mods))
    view.mouseMoveEvent(mouse(QEvent.Type.MouseMove, b, mods))
    view.mouseReleaseEvent(mouse(QEvent.Type.MouseButtonRelease, b, mods))


v = dlg.view
dlg.set_place(QRectF(40, 60, 100, 50))
k = v._scale()
drag(v, v.to_widget(QPointF(90, 85)), v.to_widget(QPointF(90, 85)) + QPointF(20 * k, 10 * k),
     Qt.KeyboardModifier.ShiftModifier)
assert same(dlg.place, 60, 70, 100, 50, 0.2), dlg.place
assert near(dlg.left.value(), dlg.place.left()), "the fields follow"
br = v.to_widget(dlg.place.bottomRight())
drag(v, br, br + QPointF(40 * k, 0))  # locked: the height follows
assert near(dlg.place.width(), 140, 0.3) and near(dlg.place.height(), 70, 0.3), dlg.place
dlg.lock.setChecked(True)
rm = v.to_widget(QPointF(dlg.place.right(), dlg.place.center().y()))
h0 = dlg.place.height()
drag(v, rm, rm - QPointF(60 * k, 0))  # unlocked, right side: only the width
assert near(dlg.place.width(), 80, 0.3) and near(dlg.place.height(), h0), dlg.place
drag(v, v.to_widget(QPointF(100, 100)), v.to_widget(QPointF(900, 900)))
assert sheet.contains(dlg.place), "dragging never takes the image off the paper"
print("8 Dragging and handles on the sheet")

# rulers: a tick per cm, a number every 5 cm; the image edges light up on them only while dragging
ticks = v.ruler_ticks(210)
assert len(ticks) == 22 and [t[2] for t in ticks if t[2]] == ["0 cm", "5", "10", "15", "20"], ticks
assert [t[1] for t in ticks[:11]] == [12, 4, 4, 4, 4, 8, 4, 4, 4, 4, 12]
dlg.lock.setChecked(False)
dlg.set_place(QRectF(60, 80, 80, 80))
k, o = v._scale(), v._origin()
accent = v.palette().color(QPalette.ColorRole.Highlight)
probe = QPointF(o.x() + 60 * k, o.y() - v.RULER_GAP - 1)  # left image edge on the top ruler


def accent_at(img):
    c = img.pixelColor(round(probe.x() * img.devicePixelRatio()), round(probe.y() * img.devicePixelRatio()))
    return abs(c.red() - accent.red()) + abs(c.green() - accent.green()) + abs(c.blue() - accent.blue()) < 40


assert not accent_at(v.grab().toImage()), "no accent line without dragging"
c0 = v.to_widget(dlg.place.center())
v.mousePressEvent(mouse(QEvent.Type.MouseButtonPress, c0))
v.mouseMoveEvent(mouse(QEvent.Type.MouseMove, c0, Qt.KeyboardModifier.ShiftModifier))
assert accent_at(v.grab().toImage()), "accent line on the ruler while dragging"
v.mouseReleaseEvent(mouse(QEvent.Type.MouseButtonRelease, c0))
assert v.drag is None and not accent_at(v.grab().toImage())
print("8b Centimeter rulers, with the image edges marked while dragging")

# other paper and orientation: paper-filling stays paper-filling, otherwise the size stays
dlg.lock.setChecked(False)
dlg.fill_paper()
dlg.orient_box.setCurrentIndex(1)
s2 = dlg.setup.sheet()
assert s2.width() > s2.height() and near(dlg.place.width(), s2.width(), 0.1), dlg.place
dlg.width_f.setValue(80)
dlg.paper_box.setCurrentIndex(dlg.paper_box.findText("A6"))
assert near(dlg.place.width(), 80, 0.1) and dlg.setup.sheet().contains(dlg.place)
dlg.paper_box.setCurrentIndex(dlg.paper_box.findText("A4"))
dlg.orient_box.setCurrentIndex(0)
print("9 Other paper or orientation")

# ---------------------------------------------------------------- what you see is what you get
dlg.set_place(QRectF(50, 100, 60, 30))
px = 4.0  # 4 pixels per mm, render as on a printer
page = QImage(round(210 * px), round(297 * px), QImage.Format.Format_RGB32); page.fill(QColor(255, 255, 255))
q = QPainter(page); pp.render_page(q, px, dlg.image, dlg.place, dlg.setup.printable()); q.end()
assert page.pixelColor(round(52 * px), round(102 * px)) == QColor(200, 0, 0)
assert page.pixelColor(round(108 * px), round(128 * px)) == QColor(200, 0, 0)
assert page.pixelColor(round(48 * px), round(102 * px)) == QColor(255, 255, 255)
assert page.pixelColor(round(112 * px), round(128 * px)) == QColor(255, 255, 255)
assert page.pixelColor(round(80 * px), round(132 * px)) == QColor(255, 255, 255)
# the printable area cuts off, as on screen
q = QPainter(page); page.fill(QColor(255, 255, 255))
pp.render_page(q, px, dlg.image, QRectF(0, 0, 210, 297), QRectF(10, 10, 190, 277)); q.end()
assert page.pixelColor(round(5 * px), round(5 * px)) == QColor(255, 255, 255)
assert page.pixelColor(round(15 * px), round(15 * px)) == QColor(200, 0, 0)
print("10 Print and preview are drawn from the same rectangle in mm")

# Edit through the preview button. Cancel rolls back the live image; OK keeps the job settings.
original = dlg.view.thumb().pixelColor(0, 0)
placement = QRectF(dlg.place)


def edit_colors(accept):
    child = app.activeModalWidget()
    assert isinstance(child, pp.AdvancedPrintDialog)
    assert not child.boxes and child.status.isVisible() and "printer" in child.status.text()
    child.fields[0].setValue(12)
    child.gray.setChecked(True)
    assert dlg.view.thumb().allGray() and not child.fields[-1].isEnabled()
    child.accept() if accept else child.reject()


for accept in (False, True):
    QTimer.singleShot(0, lambda: edit_colors(accept))
    dlg.advanced.click()
    assert dlg.place == placement and dlg.image.pixelColor(0, 0) == original
    assert dlg.view.thumb().allGray() == accept
assert dlg.colors.apply(dlg.image).pixelColor(0, 0) == dlg.view.thumb().pixelColor(0, 0)
assert PrintColors(brightness=10).apply(dlg.image).pixelColor(0, 0).green() > original.green()
assert PrintColors(contrast=10).apply(dlg.image).pixelColor(0, 0).red() > original.red()
assert PrintColors(saturation=-100).apply(dlg.image).allGray()

# Two unrelated printer capabilities: a standardized IPP queue and a resolution-only backend.
def choice(keyword, text):
    return SimpleNamespace(keyword=keyword, text=text, defchoice="Low", choices=[{"text": s, "choice": s} for s in ["Low", "High"]])


driver = SimpleNamespace(optionGroups=[SimpleNamespace(subgroups=[], options=[choice("VendorPrintQuality", "Fine detail"),
                                                                              choice("PageSize", "Page size")])])
assert ppd_options(driver) == [("VendorPrintQuality", "Fine detail", [("Low", "Low"), ("High", "High")], "Low")]
server = SimpleNamespace(getPrinterAttributes=lambda name, requested_attributes: {
    "print-quality-supported": [3, 4, 5], "print-quality-default": 4,
    "media-type-supported": ["stationery", "photographic-glossy"], "media-type-default": "stationery",
    "printer-resolution-supported": [(300, 300, 3), (600, 1200, 3)], "printer-resolution-default": (300, 300, 3)})
cups = SimpleNamespace(Connection=lambda: server, IPPError=RuntimeError, HTTPError=RuntimeError)
with patch.dict(sys.modules, {"cups": cups}):
    ipp_options = queue_options("Office")
assert [key for key, _, _, _ in ipp_options] == ["media-type", "print-quality", "printer-resolution"]
# A driverless queue names its papers by code; the names come from the printer, or else in English from the PPD.
ppd_text = """*cupsStringsURI: "http://printer/strings/en.txt"
*cupsStringsURI nl: "http://printer/strings/nl.txt"
*MediaType Com.vendor.gloss: "<</MediaType(Com.vendor.gloss)>>setpagedevice"
*en_US.MediaType Com.vendor.gloss/Glossy Paper: ""
*en_US.MediaType Com.vendor.0780/Iron-on Transfers: ""
*en_US.MediaType Stationery/Stationery: ""
"""
codes = ["Com.vendor.gloss", "Com.vendor.0780", "Stationery", "PhotographicGlossy", "Auto"]
raw = [("MediaType", "Media Type", [(c, c) for c in codes] + [("Eigen naam", "Com.vendor.own")], "Stationery"),
       ("cupsPrintQuality", "cupsPrintQuality", [(c, c) for c in ("Draft", "Normal", "High")], "Normal")]
printdriver = sys.modules["pixelpickle.printdriver"]
for lang, reply, expected in (("nl", '"media-type.com.vendor.gloss" = "Glans \\"A\\"";\r\n', ['Glans "A"', "Iron-on Transfers"]),
                              ("nl", "", ["Glossy Paper", "Iron-on Transfers"]),
                              ("fr", None, ["Glossy Paper", "Iron-on Transfers"])):
    with patch.object(printdriver, "fetch_strings", return_value=reply) as fetch:
        named = name_media(raw, ppd_text, lang)
    assert fetch.called == (reply is not None)
    assert [text for text, _ in named[0][2]] == expected + codes[2:] + ["Eigen naam"], named
    assert [value for _, value in named[0][2]] == [value for _, value in raw[0][2]], "the job keeps the driver's codes"
advanced = pp.AdvancedPrintDialog(dlg, dlg.setup, PrintColors(), {}, False)
advanced._show_options(named)
media, quality = advanced.boxes["MediaType"], advanced.boxes["cupsPrintQuality"]
assert [media.itemText(i) for i in range(3, 6)] == ["Gewoon papier", "Glanzend fotopapier", "Automatisch"]
assert [quality.itemText(i) for i in range(1, 4)] == ["Conceptkwaliteit", "Normaal", "Hoog"]
media.setCurrentText("Glossy Paper")
assert advanced.options() == {"MediaType": "Com.vendor.gloss"}
advanced.deleteLater()
printer = SimpleNamespace(info=SimpleNamespace(supportedResolutions=lambda: [600, 300, 600]), printer_name="Laser")
with patch.object(printsettings.sys, "platform", "win32"):
    advanced = pp.AdvancedPrintDialog(dlg, printer, PrintColors(), {}, False)
resolution = advanced.boxes["qt-resolution"]
assert [resolution.itemText(i) for i in (1, 2)] == ["300 dpi", "600 dpi"]
resolution.setCurrentIndex(2)
printer_job = dlg.setup.make_printer()
assert apply_driver_options(printer_job, advanced.options()) and printer_job.resolution() == 600
advanced.system_properties.setChecked(True)
assert advanced.options()["system-properties"]
# The Windows driver owns its media modes. Accepting its settings uses the same printer for painting.
win_printer = Mock(spec=QPrinter)
win_printer.isValid.return_value = True
win_printer.outputFormat.return_value = QPrinter.OutputFormat.NativeFormat
win_printer.outputFileName.return_value = ""
win_printer.printerName.return_value = printer.printer_name
win_printer.resolution.return_value = 600
win_setup = SimpleNamespace(printer_name=printer.printer_name, info=SimpleNamespace(isNull=lambda: False),
                            make_printer=lambda: win_printer, apply_page=Mock())
with patch.object(dlg, "setup", win_setup), patch.object(dlg, "driver_options", advanced.options()), \
     patch("PySide6.QtPrintSupport.QPrintDialog") as native, patch.object(dlg, "paint_on", return_value=True) as paint, \
     patch.object(dlg, "accept"):
    native.return_value.exec.return_value = pp.QDialog.DialogCode.Rejected
    dlg.print_now()
    paint.assert_not_called()
    native.return_value.exec.return_value = pp.QDialog.DialogCode.Accepted
    dlg.print_now()
    win_setup.apply_page.assert_called_once_with(win_printer)
    paint.assert_called_once_with(win_printer)
advanced.deleteLater()

advanced = pp.AdvancedPrintDialog(dlg, dlg.setup, PrintColors(), {"print-quality": "4"}, False)
advanced._show_options(ipp_options)
quality = advanced.boxes["print-quality"]
assert quality.currentText() == "Normaal"
quality.setCurrentText("Hoog")
assert advanced.boxes["media-type"].currentText() == "Gewoon papier"
advanced.boxes["media-type"].setCurrentText("Glanzend fotopapier")
advanced.boxes["printer-resolution"].setCurrentText("600 × 1200 dpi")
assert advanced.options() == {"print-quality": "5", "media-type": "photographic-glossy", "printer-resolution": "600x1200dpi"}
quality.setCurrentText("Conceptkwaliteit")
assert advanced.options()["print-quality"] == "3"
assert not apply_driver_options(printer_job, advanced.options()), "a PDF engine cannot apply CUPS options"
advanced.deleteLater()

# Combined presets form dependent paper/quality lists, while the job gets the driver's single value.
presets = [("Gewoon papier-Standaard", "PLAIN_N"), ("Gewoon papier-Hoog", "PLAIN_H"),
           ("Glanzend fotopapier-Hoog", "PHOTO_H"), ("Glanzend fotopapier-Fijn", "PHOTO_F")]
def combined(saved):
    editor = pp.AdvancedPrintDialog(dlg, dlg.setup, PrintColors(), saved, False)
    editor._show_options([("MediaType", "Afdrukkwaliteit", presets, "PLAIN_N")])
    return editor


advanced = combined({})
quality = advanced.boxes["MediaType"]
assert advanced.media_box.currentText() == "Gewoon papier" and quality.currentText() == "Standaard"
assert advanced.options() == {}, "leave the driver's defaults alone until a choice is made"
advanced.media_box.setCurrentText("Glanzend fotopapier")
assert [quality.itemText(i) for i in range(quality.count())] == ["Hoog", "Fijn"]
quality.setCurrentText("Fijn")
assert advanced.options() == {"MediaType": "PHOTO_F"}
reopened = combined(advanced.options())
assert reopened.media_box.currentText() == "Glanzend fotopapier" and reopened.boxes["MediaType"].currentText() == "Fijn"
assert reopened.options() == {"MediaType": "PHOTO_F"}
reopened.deleteLater()
advanced.deleteLater()

# Switching destinations restores only that destination's settings, including a mono-only printer.
pdf_setup = dlg.setup
for name, modes in (("Color", [QPrinter.ColorMode.Color]), ("Laser", [QPrinter.ColorMode.GrayScale])):
    dlg.setup = SimpleNamespace(printer_name=name, info=SimpleNamespace(supportedColorModes=lambda: modes,
                                                                       defaultColorMode=lambda: modes[0]))
    dlg._load_job_settings()
    assert dlg.driver_options == {} and dlg.colors.grayscale == (name == "Laser")
    assert dlg.monochrome == (name == "Laser")
dlg.setup = pdf_setup
dlg._load_job_settings()
assert dlg.colors == PrintColors(grayscale=True, brightness=12) and not dlg.driver_options
print("11 Live print corrections, cancellation, geometry, and driver-specific choices")

out = os.path.join(tmp, "afdruk.pdf")
QFileDialog.getSaveFileName = staticmethod(lambda *a, **k: (out[:-4], ""))
dlg.print_now()
assert os.path.getsize(out) > 500 and not dlg.isVisible()
assert d.print_place[1] == QRectF(50, 100, 60, 30)
dlg2 = pp.PrintPreviewDialog(w, d)
assert dlg2.printer_box.currentData() == pp.PDF and dlg2.place == QRectF(50, 100, 60, 30), "remembered"
dlg2.close()
# after cropping the image is placed afresh with its new proportions, not in the old frame
d.crop(QRect(0, 0, d.w // 2, d.h))
dlg3 = pp.PrintPreviewDialog(w, d)
assert dlg3.image.size() == QSize(d.w, d.h), dlg3.image.size()
assert abs(dlg3.place.width() / dlg3.place.height() - d.w / d.h) < 0.01, (dlg3.place, d.w, d.h)
dlg3.close()
d.undo()
print("12 Printing to PDF; the placement and paper are remembered, a cropped image is placed afresh")

# the menu item opens the window
from PySide6.QtWidgets import QDialog  # noqa: E402
opened = []
QDialog.exec = lambda self: opened.append(type(self).__name__) or 0
w.actions_by_id[0x82ec].trigger()
assert opened == ["PrintPreviewDialog"], opened
print("13 File > Print (Ctrl+P) opens the window")
print("OK")
