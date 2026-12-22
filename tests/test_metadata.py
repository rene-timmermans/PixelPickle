"""Photo data (EXIF) and color profile: kept from opening to saving, in every format that can hold them:
QT_QPA_PLATFORM=offscreen .venv/bin/python tests/test_metadata.py"""
import os
import sys
import tempfile
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
os.environ["XDG_DATA_HOME"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from PIL import Image  # noqa: E402
from PySide6.QtCore import QSettings  # noqa: E402
from PySide6.QtGui import QColorSpace  # noqa: E402
from PySide6.QtWidgets import QApplication, QFileDialog  # noqa: E402

app = QApplication(sys.argv)
from pixelpickle import dialogs, fileio, metadata as M  # noqa: E402
from pixelpickle.mainwindow import MainWindow  # noqa: E402

tmp = tempfile.mkdtemp()
icc = bytes(QColorSpace(QColorSpace.NamedColorSpace.DisplayP3).iccProfile())
assert M.rgb_profile(icc) == icc and M.rgb_profile(b"") is None and M.rgb_profile(b"x" * 200) is None

# a "phone photo": lying on its side, with date, camera, location and a maker note
ex = Image.Exif()
ex[271], ex[272], ex[274], ex[306] = "Pickle", "Phone 1", 6, "2026:12:22 10:00:00"
ex[256], ex[257] = 60, 40
ex[M.EXIF_IFD] = {0x9003: "2026:12:22 10:00:00", 0x829A: 0.01, M.WIDTH: 60, M.HEIGHT: 40, M.MAKER_NOTE: b"maker" * 20}
ex[M.GPS_IFD] = {1: "N", 2: (52.0, 5.0, 30.0), 3: "E", 4: (4.0, 20.0, 10.0)}
photo = os.path.join(tmp, "photo.jpg")
Image.new("RGB", (60, 40), (200, 60, 30)).save(photo, exif=ex.tobytes(), icc_profile=icc)


def check(path, location=True, size=(40, 60), exif=True):
    basic = path.endswith(".tif")  # LZW-compressed TIFF holds only camera, date and the like
    with Image.open(path) as im:
        assert im.size == size, (path, im.size)
        assert im.info.get("icc_profile") == icc, (path, "profile")
        e = im.getexif()
        sub, gps = e.get_ifd(M.EXIF_IFD), e.get_ifd(M.GPS_IFD)
        assert e.get(274, 1) == 1, (path, "orientation")
        if not exif:
            assert 272 not in e and not sub and not gps, (path, dict(e))
            return
        assert (e[271], e[272], e[306]) == ("Pickle", "Phone 1", "2026:12:22 10:00:00"), path
        if basic:
            return
        assert sub[0x9003] == "2026:12:22 10:00:00" and abs(float(sub[0x829A]) - 0.01) < 1e-6, path
        assert (sub[M.WIDTH], sub[M.HEIGHT]) == size, (path, sub[M.WIDTH], sub[M.HEIGHT])
        assert bool(gps) == location, (path, dict(gps))
        if location:
            assert gps[1] == "N" and [float(v) for v in gps[2]] == [52.0, 5.0, 30.0], path


doc = fileio.load(photo)
assert (doc.w, doc.h) == (40, 60) and doc.exif and doc.icc == icc
exts = [".jpg", ".png", ".webp", ".tif"]
exts += [e for e in (".avif", ".heic") if fileio._pillow_has(e, Image.SAVE)]  # Qt cannot pass on the EXIF block
settings = QSettings("PixelPickle", "PixelPickle")
for ext in exts:
    path = os.path.join(tmp, "uit" + ext)
    for mode in (M.ALL, M.NO_LOCATION, M.NONE):
        settings.setValue("exif_mode", mode); settings.sync()
        fileio.save(doc, path)
        check(path, location=mode == M.ALL, exif=mode != M.NONE)
    settings.setValue("exif_mode", M.ALL); settings.sync()
    fileio.save(doc, path); check(path)
    again = fileio.load(path); second = os.path.join(tmp, "tweede" + ext); fileio.save(again, second); check(second)
print("1 Kept, without location and left out:", *exts)
if fileio.can_write(".heic") and ".heic" not in exts:
    path = os.path.join(tmp, "qt.heic"); fileio.save(doc, path)
    assert fileio.load(path).icc, "color profile through Qt"
    print("  HEIC through Qt: color profile only")
for ext in (".gif", ".bmp", ".tga"):
    path = os.path.join(tmp, "uit" + ext); fileio.save(doc, path); assert fileio.load(path).w == 40
print("2 Formats without photo data still save")
ora = os.path.join(tmp, "lagen.ora"); fileio.save(doc, ora); back = fileio.load(ora)
assert back.icc == icc
fileio.save(back, os.path.join(tmp, "via_ora.jpg")); check(os.path.join(tmp, "via_ora.jpg"))
print("3 Kept through OpenRaster")

w = MainWindow(); w.show()
w.open_path(photo); d = w.doc(); d.resize_image(20, 30)
QFileDialog.getSaveFileName = staticmethod(lambda *a, **k: (os.path.join(tmp, "export" + a[3][a[3].index("*.") + 1:-1]), ""))
dialogs.JpegExportDialog.exec = lambda self: True
dialogs.PngOptimizerDialog.exec = lambda self: True
w.export_jpeg(); check(os.path.join(tmp, "export.jpg"), size=(20, 30))
w.export_png(); check(os.path.join(tmp, "export.png"), size=(20, 30))
w.duplicate_image(); assert w.doc() is not d and w.doc().exif == d.exif and w.doc().icc == icc
print("4 Export, resized dimensions and duplicate")

# the same photo through Qt, when Pillow has no codec for it: upright as well
real_open = Image.open
Image.open = lambda *a, **k: (_ for _ in ()).throw(OSError("no codec"))
via_qt = fileio.load(photo); Image.open = real_open
assert (via_qt.w, via_qt.h) == (40, 60) and via_qt.icc
print("  Rotated phone photo is upright through Qt too")

# damaged or oversized data must never prevent opening or saving
doc.exif = b"Exif\0\0rubbish"; fileio.save(doc, os.path.join(tmp, "stuk.jpg")); assert fileio.load(os.path.join(tmp, "stuk.jpg")).w == 40
Image.new("RGB", (9, 9)).save(os.path.join(tmp, "stuk2.png"), exif=b"Exif\0\0MM\0*\0\0\xff\xff")
assert fileio.load(os.path.join(tmp, "stuk2.png")).w == 9
big = fileio.load(photo); base, ifds = M._unpack(big.exif); ifds[M.EXIF_IFD][M.MAKER_NOTE] = b"x" * 70000
big.exif = M._pack(base, ifds); path = os.path.join(tmp, "groot.jpg"); fileio.save(big, path); check(path)
grey = os.path.join(tmp, "grijs.jpg"); Image.new("CMYK", (9, 9)).save(grey, icc_profile=icc[:16] + b"CMYK" + icc[20:])
assert fileio.load(grey).icc is None
print("5 Damaged and oversized data")
for s in w.mdi.subWindowList():
    s.canvas.doc.set_modified(False)
print("ALL OK")
