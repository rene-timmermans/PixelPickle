"""HEIC, AVIF and JPEG XL: only offered where a codec is present, and then treated like every other format:
QT_QPA_PLATFORM=offscreen .venv/bin/python tests/test_codecs.py"""
import os
import sys
import tempfile
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
os.environ["XDG_DATA_HOME"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from PIL import Image  # noqa: E402
from PySide6.QtGui import QColor, QImage, QPainter  # noqa: E402
from PySide6.QtWidgets import QApplication, QDialog, QFileDialog, QInputDialog, QMessageBox  # noqa: E402

app = QApplication(sys.argv)
from pixelpickle import dialogs, fileio, imageops as ops, userdata  # noqa: E402
from pixelpickle.document import Document  # noqa: E402
from pixelpickle.mainwindow import MainWindow  # noqa: E402

QMessageBox.information = staticmethod(lambda *a, **k: None)
QMessageBox.warning = staticmethod(lambda *a, **k: (_ for _ in ()).throw(AssertionError(a[-1])))
tmp = tempfile.mkdtemp()
w = MainWindow(); w.show()


def picture(alpha=255):
    d = Document(64, 48, QColor(200, 30, 30, alpha))
    q = QPainter(d.layers[0].image); q.fillRect(0, 0, 32, 48, QColor(20, 60, 200)); q.end()
    return d


# what is offered follows from the codecs that are present
real = (fileio.QImageReader, fileio.QImageWriter, fileio._pillow_has)


def pretend(read, write):
    fileio.QImageReader = type("R", (), {"supportedImageFormats": staticmethod(lambda: read)})
    fileio.QImageWriter = type("W", (), {"supportedImageFormats": staticmethod(lambda: write)})
    fileio._pillow_has = lambda ext, handlers: False


pretend([b"png"], [b"png"])
assert not any(x in f() for x in ("heic", "avif", "jxl") for f in (fileio.open_filter, fileio.save_filter, fileio.image_filter))
assert fileio.writable(".png") and not fileio.writable(".heic") and "heic" not in w._image_ext()
assert len(dialogs.BatchDialog(w).formats) == len(dialogs.BatchDialog.FORMATS)
try:
    fileio.save(picture(), os.path.join(tmp, "geen.heic"))
    raise AssertionError("wrote something else under the name .heic")
except fileio.FileError:
    assert not os.listdir(tmp)
heic = os.path.join(tmp, "foto.heic")
with open(heic, "wb") as f:
    f.write(b"\0\0\0\x18ftypheic")
release, read = fileio.platform.freedesktop_os_release, fileio._read_image
fileio._read_image = lambda path: (QImage(), None, None, 1)
for info, ext, packages in (({"ID": "ubuntu", "ID_LIKE": "debian"}, ".heic", "kimageformat6-plugins"),
                            ({"ID": "debian"}, ".avif", "kimageformat6-plugins"),
                            ({"ID": "fedora"}, ".heic", "kf6-kimageformats + libheif-freeworld (RPM Fusion)"),
                            ({"ID": "fedora"}, ".jxl", "kf6-kimageformats"),
                            ({"ID": "manjaro", "ID_LIKE": "arch"}, ".heic", "python-pillow-heif"),
                            ({"ID": "other"}, ".heic", "")):
    fileio.platform.freedesktop_os_release = lambda info=info: info
    assert fileio._codec_packages(ext) == packages, (info, ext)
    if ext == ".heic":
        try:
            fileio.load(heic)
            raise AssertionError("opened without a codec")
        except fileio.FileError as e:
            assert "HEIC" in str(e) and packages in str(e) and "{}" not in str(e), e
fileio.platform.freedesktop_os_release, fileio._read_image = release, read
os.remove(heic)
print("  Opening says which package is missing")
print("1 Nothing offered without codecs, and no other format under that name")
pretend([b"heic", b"heif", b"jxl"], [b"jxl"])
assert "*.heic *.heif *.jxl)" in fileio.open_filter() and "HEIC" not in fileio.save_filter()
assert {"heic", "heif", "jxl"} <= w._image_ext() and not fileio.writable(".heic")
print("2 Read-only codec: open, but do not offer to save")
pretend([b"heic", b"heif", b"avif"], [b"heic", b"heif", b"avif"])
assert "WebP (*.webp);;HEIC (*.heic *.heif);;AVIF (*.avif);;GIF" in fileio.save_filter()
assert [e for _, e in dialogs.BatchDialog(w).formats][2:6] == [".webp", ".heic", ".avif", ".tif"]
fileio.QImageReader, fileio.QImageWriter, fileio._pillow_has = real
print("3 Full codec: in the save list and in batch processing")
if b"heic" in [bytes(f) for f in fileio.QImageWriter.supportedImageFormats()]:  # a codec that writes the wrong size
    from PySide6.QtCore import QSize  # noqa: E402
    Reader = fileio.QImageReader
    fileio.QImageReader = lambda *a: type("R", (), {"size": lambda self: QSize(48, 64)})()
    try:
        fileio._save_with_qt(ops.qimage_to_rgba(picture().flattened()), os.path.join(tmp, "klein"), ".heic", 90)
        raise AssertionError("wrong size not noticed")
    except OSError:
        print("  Wrong size from the codec is reported")
    fileio.QImageReader = Reader

# real files, for every codec and backend present here
Image.init()  # load every Pillow plugin before keeping the list
pillow_save = dict(Image.SAVE)
for name, exts in fileio.codec_write_formats():
    for backend in ("Pillow", "Qt"):
        if backend == "Qt":
            Image.SAVE.pop(Image.registered_extensions().get(exts[0]), None)
            if not fileio.can_write(exts[0]):
                continue
        elif not fileio._pillow_has(exts[0], Image.SAVE):
            continue
        for ext in exts:
            for alpha in (255, 128):
                path = os.path.join(tmp, f"{backend}{alpha}{ext}")
                fileio.save(picture(alpha), path, 90)
                arr = ops.qimage_to_rgba(fileio.load(path).layers[0].image)
                assert arr.shape == (48, 64, 4)
                assert abs(arr[24, 10].astype(int) - (20, 60, 200, 255)).max() < 12, arr[24, 10]
                assert abs(arr[24, 54].astype(int) - (200, 30, 30, alpha)).max() < 12, arr[24, 54]
                with open(path, "rb") as f:
                    assert f.read(12)[4:8] == b"ftyp", path
        sizes = []
        for quality in (20, 95):
            noise = Document(256, 256); img = noise.layers[0].image
            for y in range(0, 256, 4):
                for x in range(0, 256, 4):
                    img.setPixelColor(x, y, QColor((x * y) % 256, (x * 7) % 256, (y * 13) % 256))
            path = os.path.join(tmp, f"q{quality}{exts[0]}"); fileio.save(noise, path, quality); sizes.append(os.path.getsize(path))
        assert sizes[0] < sizes[1], (name, backend, sizes)
        print(f"4 {name} through {backend}: color, transparency and quality")
    Image.SAVE.clear(); Image.SAVE.update(pillow_save)

    # in the program: open, save in place with a quality question, Save As, batch, mask and brush
    path = os.path.join(tmp, "foto" + exts[0]); fileio.save(picture(), path)
    w.open_path(path); doc = w.doc(); assert doc.path == path
    asked = []
    QInputDialog.getInt = staticmethod(lambda *a, **k: (asked.append(a[1]), (80, True))[1])
    QFileDialog.getSaveFileName = staticmethod(lambda *a, **k: (_ for _ in ()).throw(AssertionError("asked for a name")))
    doc.layers[0].image.fill(QColor(0, 160, 0)); doc.set_modified(True)
    assert w.save_doc(doc) and asked and not doc.modified
    assert fileio.load(path).layers[0].image.pixelColor(5, 5).green() > 140
    chosen = [f for f in fileio.save_filter().split(";;") if f.startswith(name)][0]
    QFileDialog.getSaveFileName = staticmethod(lambda *a, **k: (os.path.join(tmp, "zonder"), chosen))
    assert w.save_doc(doc, ask=True) and doc.path == os.path.join(tmp, "zonder" + exts[0]) and os.path.exists(doc.path)
    QFileDialog.getOpenFileName = staticmethod(lambda *a, **k: (path, ""))
    QFileDialog.getOpenFileNames = staticmethod(lambda *a, **k: ([path], ""))
    w.load_mask(); assert doc.layer().kind == "mask"
    QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Yes)  # replaces the previous "foto"
    w.import_brush(); assert "foto" in userdata.brush_names()
    out = os.path.join(tmp, "uit" + name); os.makedirs(out)
    dialogs.BatchDialog.exec = lambda self: QDialog.DialogCode.Accepted
    dialogs.BatchDialog.values = lambda self: dict(files=[path], ext=exts[0], quality=80, maxsize=20, outdir=out, overwrite=False)
    w.batch_process()
    assert os.listdir(out) == ["foto" + exts[0]] and fileio.load(os.path.join(out, "foto" + exts[0])).w == 20
    print(f"5 {name} in the program: save, Save As, mask, brush and batch")
for s in w.mdi.subWindowList():
    s.canvas.doc.set_modified(False)
print("codecs here:", [n for n, _ in fileio.codec_write_formats()], "| ALL OK")
