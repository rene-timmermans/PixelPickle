"""Every menu command in every kind of layer context: QT_QPA_PLATFORM=offscreen .venv/bin/python tests/test_menu_contexts.py
(PP_CONTEXTS="mask,text" runs only those contexts)

smoke.py runs each command once on a raster layer. Many commands only reach their real code on another kind of
layer (vector objects, text, masks, groups, adjustment layers), so a fault there stays hidden. This test runs
every command from the menus in each of those contexts, on a fresh document each time, with all dialogs
confirmed with their default values. A command fails when it reports an error or raises one in a slot.
"""
import faulthandler
import os
import sys
import tempfile
import time
import traceback

os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()  # do not touch the real settings
os.environ["XDG_DATA_HOME"] = tempfile.mkdtemp()    # own brushes, shapes and frames in a temporary folder
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from PySide6.QtCore import QEvent, QPointF, QRect  # noqa: E402
from PySide6.QtGui import QColor, QDesktopServices, QImage, QPainter  # noqa: E402
from PySide6.QtWidgets import (QApplication, QColorDialog, QDialog, QFileDialog, QInputDialog,  # noqa: E402
                               QMessageBox)

app = QApplication(sys.argv)
_TMP = tempfile.mkdtemp()

# --- confirm every dialog with its default values; nothing may leave the test
QDialog.exec = lambda self: (self.accept() if hasattr(self, "accept") else None) or 1
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Yes)
for _name in ("information", "warning", "critical", "about"):
    setattr(QMessageBox, _name, staticmethod(lambda *a, **k: QMessageBox.StandardButton.Ok))
QInputDialog.getInt = staticmethod(lambda *a, **k: (3, True))
QInputDialog.getDouble = staticmethod(lambda *a, **k: (15.0, True))
QInputDialog.getText = staticmethod(lambda *a, **k: ("test", True))
QInputDialog.getMultiLineText = staticmethod(lambda *a, **k: ("Hello\nworld", True))
QInputDialog.getItem = staticmethod(lambda *a, **k: (a[3][0] if len(a) > 3 and a[3] else "", True))
QColorDialog.getColor = staticmethod(lambda *a, **k: QColor(10, 20, 30))
_OPEN = os.path.join(_TMP, "open.png")
_img = QImage(40, 30, QImage.Format.Format_ARGB32)
_img.fill(QColor(0, 128, 255))
_img.save(_OPEN)
_save_count = [0]


def _save_name(*a, **k):
    _save_count[0] += 1
    return os.path.join(_TMP, f"save{_save_count[0]}.png"), ""


QFileDialog.getSaveFileName = staticmethod(_save_name)
QFileDialog.getOpenFileName = staticmethod(lambda *a, **k: (_OPEN, ""))
QFileDialog.getOpenFileNames = staticmethod(lambda *a, **k: ([_OPEN], ""))
QFileDialog.getExistingDirectory = staticmethod(lambda *a, **k: _TMP)
opened_urls = []
QDesktopServices.openUrl = staticmethod(lambda url: opened_urls.append(url.toString()) or True)

from pixelpickle import vectorlayer as V  # noqa: E402
from pixelpickle.document import Document, Layer, new_image  # noqa: E402
from pixelpickle.mainwindow import MainWindow  # noqa: E402
from pixelpickle.textlayer import new_text  # noqa: E402

# commands with consequences outside the test: quitting, printing to the real printer, a screen capture with
# the desktop program, clearing the preferences
SKIP = {0xe141: "Exit", 0x82ec: "Print", 0x80e1: "Screen capture", 0x8204: "Reset preferences"}

errors = []          # (context, cid, traceback)
current = [None, None]


def record(text):
    errors.append((current[0], current[1], text))


w = MainWindow()
w.report_error = lambda e: record(traceback.format_exc())
sys.excepthook = lambda t, v, tb: record("".join(traceback.format_exception(t, v, tb)))
w.show()
app.processEvents()


# --- contexts: each builds a fresh document and makes one kind of layer active
def base_document():
    d = Document(160, 120)
    lay = Layer("Raster", new_image(160, 120))
    p = QPainter(lay.image)
    p.fillRect(QRect(20, 20, 80, 60), QColor(200, 30, 30))
    p.end()
    d.add_layer(lay)
    w.add_document(d)
    app.processEvents()
    return d


def ctx_none():
    pass


def ctx_raster():
    d = base_document()
    w.select_all()
    return d


def ctx_vector():
    d = base_document()
    d.new_vector_layer()
    P = QPointF
    black, blue = V.color_list(QColor(0, 0, 0)), V.color_list(QColor(0, 0, 255))
    d.layer().vector += [
        V.make_object([[P(30, 30), None, None], [P(90, 30), None, None], [P(90, 80), None, None]], True,
                      black, blue, 2),
        V.make_object([[P(20, 100), None, None], [P(140, 90), P(100, 70), None]], False, black, None, 4),
    ]
    d.render_vector(d.layer())
    d.vsel = [0, 1]
    return d


def ctx_text():
    d = base_document()
    tl = Layer("Text", new_image(d.w, d.h))
    w.opts.update(font_size=30, text_units=1, text_stroke=0)
    tl.text = new_text("Ok", 20, 90, w.opts, QColor(0, 0, 0), QColor(0, 0, 200))
    d.add_layer(tl)
    d.render_text(tl)
    return d


def ctx_mask():
    d = base_document()
    w.select_all()
    d.add_mask("show_sel")
    assert d.layer().kind == "mask", "mask layer was not made"
    return d


def ctx_group():
    d = base_document()
    d.new_group()
    return d


def ctx_adjustment():
    d = base_document()
    w.new_adjustment_layer(0x8052)
    assert d.layer().adjust is not None, "adjustment layer was not made"
    return d


CONTEXTS = [("no document", ctx_none), ("raster + selection", ctx_raster), ("vector objects", ctx_vector),
            ("text", ctx_text), ("mask", ctx_mask), ("group", ctx_group), ("adjustment", ctx_adjustment)]


def menu_paths():
    out = {}

    def walk(menu, prefix):
        for a in menu.actions():
            if a.menu():
                walk(a.menu(), prefix + [a.text().replace("&", "")])
            elif not a.isSeparator():
                out.setdefault(id(a), " > ".join(prefix + [a.text().replace("&", "")]))
    for a in w.menuBar().actions():
        if a.menu():
            walk(a.menu(), [a.text().replace("&", "")])
    return out


def clean_up():
    """Close every document and every extra window, so the next run starts from scratch. Closed dialogs are
    deleted by the program itself (MainWindow._run); the check after each context makes sure of that."""
    for top in QApplication.topLevelWidgets():
        if top is not w and top.isVisible() and top.isWindow() and top.parent() is None:
            top.close()
    for sw in list(w.mdi.subWindowList()):
        sw.canvas.doc.set_modified(False)
        sw.canvas.doc.flat_saved = False  # no question about layers when closing
        sw.close()
    app.processEvents()
    QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)


def leftovers():
    """Closed dialogs and parentless hidden widgets that are still in memory: what the program leaks."""
    dialogs = [d for d in w.findChildren(QDialog) if not d.isVisible()]
    loose = [x for x in QApplication.topLevelWidgets()
             if type(x).__name__ == "QWidget" and x.parent() is None and not x.isVisible()]
    return dialogs, loose


MAX_LEFT = 10  # a few hidden helpers are made once (6 today); anything that grows per command is a leak


HANG_LIMIT = 120  # seconds for one command; beyond that the test dumps where it hangs and stops
SLOW = 3.0        # commands slower than this are listed (in seconds)
t0 = time.time()
paths = menu_paths()
ran = skipped_disabled = 0
slow = []
only = os.environ.get("PP_CONTEXTS")  # e.g. PP_CONTEXTS="mask,text" runs only those contexts
for name, make in CONTEXTS:
    if only and not any(o.strip() and o.strip() in name for o in only.split(",")):
        continue
    for cid, action in sorted(w.actions_by_id.items()):
        if cid in SKIP:
            continue
        current[:] = [name, cid]
        try:
            make()
        except Exception:
            record("context setup failed:\n" + traceback.format_exc())
            clean_up()
            break
        w.update_actions()
        if action.isEnabled():
            faulthandler.dump_traceback_later(HANG_LIMIT, exit=True)
            t1 = time.time()
            action.trigger()
            app.processEvents()
            faulthandler.cancel_dump_traceback_later()
            if time.time() - t1 > SLOW:
                slow.append((time.time() - t1, name, cid))
                print(f"  slow: {time.time() - t1:5.1f} s {cid:#06x} {paths.get(id(action), '?')}", flush=True)
            ran += 1
        else:
            skipped_disabled += 1
        clean_up()
    dialogs, loose = leftovers()
    print(f"{name}: done ({round(time.time() - t0)} s, {len(QApplication.allWidgets())} widgets, "
          f"{len(dialogs)} closed dialogs, {len(loose)} loose widgets kept)", flush=True)
    if len(dialogs) > MAX_LEFT or len(loose) > MAX_LEFT:
        current[:] = [name, None]
        record(f"memory leak: {len(dialogs)} closed dialogs ({sorted({type(d).__name__ for d in dialogs})}) and "
               f"{len(loose)} hidden parentless widgets are still in memory")

print(f"commands run: {ran}, disabled in that context: {skipped_disabled}, skipped on purpose: {len(SKIP)}"
      f" ({', '.join(SKIP.values())})")
print(f"slow commands (> {SLOW:.0f} s): {len(slow)}, together {sum(s for s, _, _ in slow):.0f} s")
if errors:
    print(f"\n{len(errors)} ERRORS")
    for ctx, cid, text in errors:
        path = paths.get(id(w.actions_by_id.get(cid)), "?") if cid is not None else "-"
        last = [l for l in text.strip().splitlines() if l.strip()][-1]
        print(f"- [{ctx}] {cid if cid is None else format(cid, '#06x')} {path}: {last}")
    print("\nTracebacks:")
    for ctx, cid, text in errors:
        print(f"--- [{ctx}] {cid if cid is None else format(cid, '#06x')}\n{text}")
w.close()
sys.exit(1 if errors else 0)
