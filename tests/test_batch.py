"""Batch processing: progress, cancel, and removing originals only when that is safe:
QT_QPA_PLATFORM=offscreen .venv/bin/python tests/test_batch.py"""
import os
import sys
import tempfile
import threading
import time
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
os.environ["XDG_DATA_HOME"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from PySide6.QtCore import QEvent, QFile, QTimer  # noqa: E402
from PySide6.QtGui import QColor  # noqa: E402
from PySide6.QtWidgets import QApplication, QMessageBox, QProgressDialog  # noqa: E402

app = QApplication(sys.argv)
from pixelpickle import dialogs, fileio  # noqa: E402
from pixelpickle.document import Document  # noqa: E402
from pixelpickle.mainwindow import MainWindow  # noqa: E402

messages, trashed = [], []
QMessageBox.information = staticmethod(lambda *a, **k: messages.append(a[2]))
trash_works = True


def fake_trash(path):  # keep the real trash out of the tests
    if trash_works:
        trashed.append(os.path.basename(path)); os.remove(path)
    return trash_works


QFile.moveToTrash = staticmethod(fake_trash)
w = MainWindow(); w.show()


def folder(*names):
    d = tempfile.mkdtemp()
    for i, n in enumerate(names):
        fileio.save(Document(40 + i, 30, QColor(200, 30 * i, 0)), os.path.join(d, n))
    return d, [os.path.join(d, n) for n in names]


def run(files, ext=".jpg", outdir="", overwrite=False, remove=True):
    messages.clear(); trashed.clear()
    w._run_batch(dict(files=files, ext=ext, quality=80, maxsize=0, outdir=outdir, overwrite=overwrite, remove=remove))
    assert len(messages) == 1
    return messages[0]


dlg = dialogs.BatchDialog(w); assert dlg.values()["remove"] is False
dlg.remove.setChecked(True); assert dlg.values()["remove"] is True
d, files = folder("a.png", "b.png")
run(files, remove=False); assert sorted(os.listdir(d)) == ["a.jpg", "a.png", "b.jpg", "b.png"] and not trashed
print("1 Originals stay by default")
d, files = folder("a.png", "b.png")
msg = run(files + files[:1]); assert sorted(os.listdir(d)) == ["a.jpg", "b.jpg"] and trashed == ["a.png", "b.png"]
assert "2 originelen" in msg and "Niet gelukt" not in msg
print("2 Originals to the trash, a file listed twice counts once")
d, files = folder("a.jpg"); run(files, overwrite=True); assert os.listdir(d) == ["a.jpg"] and not trashed
print("3 A file saved over itself is not removed")
d, files = folder("a.png", "a.bmp", "a.webp"); run(files, overwrite=True)
assert sorted(fileio.load(os.path.join(d, f)).w for f in os.listdir(d)) == [40, 41, 42], os.listdir(d)
d, files = folder("a.png", "a.jpg"); run(files, overwrite=True, remove=False)
assert fileio.load(os.path.join(d, "a.jpg")).w == 41, "a file waiting its turn was overwritten"
print("4 Same names never overwrite each other within one batch")
d, files = folder("a.png", "b.png")
with open(files[0], "wb") as f:
    f.write(b"no image")
msg = run(files); assert trashed == ["b.png"] and os.path.exists(files[0]) and "a.png" in msg
real_save = fileio.save
d, files = folder("a.png")


def broken_save(doc, path, quality=90):
    with open(path, "wb") as f:
        f.write(b"half")


fileio.save = broken_save
msg = run(files); fileio.save = real_save
assert os.path.exists(files[0]) and not trashed and "a.png" in msg
print("5 Unreadable source or result: original kept")
trash_works = False; d, files = folder("a.png"); msg = run(files); trash_works = True
assert os.path.exists(files[0]) and "Originelen behouden" in msg
d, files = folder("a.png", "b.png")
for p in files:
    w.open_path(p)
docs = {os.path.basename(s.canvas.doc.path): s.canvas.doc for s in w.mdi.subWindowList()}
docs["a.png"].set_modified(True); msg = run(files)
QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
assert trashed == ["b.png"] and "a.png" in msg
assert [os.path.basename(s.canvas.doc.path) for s in w.mdi.subWindowList()] == ["a.png"]
docs["a.png"].set_modified(False)
print("6 No trash, or open with unsaved changes: original kept; otherwise its window closes")

# date and location: the original only goes when they made it into the new file
from PIL import Image  # noqa: E402
from pixelpickle import metadata as M  # noqa: E402
ex = Image.Exif(); ex[306] = "2026:12:22 10:00:00"; ex[M.EXIF_IFD] = {0x9003: "2026:12:22 10:00:00"}
plain = ex.tobytes(); ex[M.GPS_IFD] = {1: "N", 2: (52.0, 5.0, 30.0)}; located = ex.tobytes()


Button = QMessageBox.StandardButton
asked, answer = [], Button.No


def fake_warning(parent, title, text, buttons, default):
    assert default == Button.No and os.path.exists(path_in_use), "the original must still be there while asking"
    asked.append(text)
    return answer


QMessageBox.warning = staticmethod(fake_warning)


def convert(exif, ext, mode=M.ALL, source="foto.jpg"):
    global path_in_use
    asked.clear()
    d = tempfile.mkdtemp(); path = path_in_use = os.path.join(d, source)
    Image.new("RGB", (40, 30)).save(path, **({"exif": exif} if exif else {}))
    w.settings.setValue("exif_mode", mode); w.settings.sync()
    msg = run([path], ext); w.settings.setValue("exif_mode", M.ALL); w.settings.sync()
    gone = not os.path.exists(path)
    assert gone == (trashed == [source]) and gone != ("Datum of locatie" in msg), msg
    assert not asked or (len(asked) == 1 and source in asked[0])
    return gone


assert convert(located, ".png") and convert(plain, ".tif") and convert(None, ".bmp") and not asked
assert not convert(located, ".tif") and asked and not convert(plain, ".bmp") and asked
answer = Button.Yes; assert convert(located, ".tif") and asked and convert(plain, ".bmp") and asked; answer = Button.No
assert convert(located, ".tif", M.NO_LOCATION) and not asked and convert(located, ".bmp", M.NONE) and not asked
for reply, left in ((Button.No, 24), (Button.Yes, 12)):  # one question for the whole batch, at the end
    d = tempfile.mkdtemp(); many = [os.path.join(d, f"f{i:02}.png") for i in range(12)]; asked.clear(); answer = reply
    for p in many:
        Image.new("RGB", (9, 9)).save(p, exif=plain)
    path_in_use = many[0]; msg = run(many, ".bmp")
    assert len(asked) == 1 and "12" in asked[0] and "(+2)" in asked[0] and len(os.listdir(d)) == left, (asked, os.listdir(d))
answer = Button.No
if fileio._pillow_has(".heic", Image.SAVE):
    assert convert(located, ".jpg", source="foto.heic")
    d = tempfile.mkdtemp(); path = os.path.join(d, "x.heic"); Image.new("RGB", (64, 64)).save(path, exif=located)
    assert M.unread(path, ".heic"); Image.new("RGB", (64, 64)).save(path); assert not M.unread(path, ".heic")
doc = fileio.load(folder("a.png")[1][0]); doc.exif_unread = True
assert M.lost(doc, doc)
with open(os.path.join(d, "last.heic"), "wb") as f:  # index at the end of the file, as Samsung phones do
    f.write(b"\0" * 3000000 + b"infe\x02\0\0\x01\x003\0\0Exif")
assert M.unread(os.path.join(d, "last.heic"), ".heic")
print("7 Warning when date or location cannot come along; the original only goes with permission")

# progress: name and number visible, window alive during a slow file, cancel stops after the current file
real_convert, labels, ticks, in_main = MainWindow._convert_file, [], [], []


def slow(source, target, v):
    in_main.append(threading.current_thread() is threading.main_thread())
    time.sleep(0.3); return real_convert(source, target, v)


MainWindow._convert_file = staticmethod(slow)


def look():
    for p in w.findChildren(QProgressDialog):
        if p.isVisible():
            ticks.append(p.value())
            if p.labelText() not in labels:
                labels.append(p.labelText())
            if cancel_at is not None and p.value() == cancel_at:
                p.cancel()


timer = QTimer(); timer.timeout.connect(look); timer.start(20)
cancel_at = None; d, files = folder("a.png", "b.png", "c.png"); run(files)
assert labels == [f"Bestand {i} van 3: {n}" for i, n in ((1, "a.png"), (2, "b.png"), (3, "c.png"))], labels
assert len(ticks) > 15 and not any(in_main), (len(ticks), in_main)
cancel_at = 1; d, files = folder("a.png", "b.png", "c.png"); msg = run(files)
left = sorted(os.listdir(d))  # the click can land just before or during the second file
assert left in (["a.jpg", "b.jpg", "c.png"], ["a.jpg", "b.png", "c.png"]), left
assert trashed == [n[0] + ".png" for n in left if n.endswith(".jpg")]
timer.stop()
print("8 Progress per file, responsive meanwhile, cancel finishes the current file")
print("ALL OK")
