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

# progress: name and number visible, window alive during a slow file, cancel stops after the current file
real_convert, labels, ticks, in_main = MainWindow._convert_file, [], [], []


def slow(source, target, v):
    in_main.append(threading.current_thread() is threading.main_thread())
    time.sleep(0.3); real_convert(source, target, v)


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
print("7 Progress per file, responsive meanwhile, cancel finishes the current file")
print("ALL OK")
