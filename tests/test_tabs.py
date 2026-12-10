"""Documents with tabs: after closing an image the next one always fills the whole area, never a loose window:
QT_QPA_PLATFORM=offscreen .venv/bin/python tests/test_tabs.py"""
import os
import sys
import tempfile
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
os.environ["XDG_DATA_HOME"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from PySide6.QtCore import QEvent  # noqa: E402
from PySide6.QtGui import QColor  # noqa: E402
from PySide6.QtWidgets import QApplication, QMdiArea, QTabBar  # noqa: E402

app = QApplication(sys.argv)
from pixelpickle.document import Document  # noqa: E402
from pixelpickle.mainwindow import MainWindow  # noqa: E402

w = MainWindow(); w.resize(1200, 800); w.show()
w.set_tab_mode(True); app.processEvents()
assert w.mdi.viewMode() == QMdiArea.ViewMode.TabbedView


def settle():
    app.processEvents()
    QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete.value)
    app.processEvents()


def fill(n):
    while len(w.mdi.subWindowList()) < n:
        w.add_document(Document(300, 200, QColor(255, 255, 255)))
        settle()


def check(how):
    cur = w.mdi.currentSubWindow()
    assert cur is not None, how
    assert cur.isMaximized() and cur.isVisible(), f"{how}: {cur.windowTitle()} is a loose window"
    assert cur.geometry() == w.mdi.viewport().rect(), f"{how}: {cur.geometry()}"


fill(1)
check("first image")
fill(4)
check("fourth image")

w.mdi.currentSubWindow().close(); settle()
check("closing the current image")

fill(4)
subs = w.mdi.subWindowList()
w.mdi.setActiveSubWindow(subs[1]); settle()
check("switching tabs")
subs[1].close(); settle()
check("closing after switching tabs")

fill(4)
w.mdi.currentSubWindow().close(); settle()
check("closing the current image again")
others = [s for s in w.mdi.subWindowList() if s is not w.mdi.currentSubWindow()]
others[0].close(); settle()
check("closing an image in another tab")

fill(4)
for pick in ("current", "first", "last"):
    bar = w.mdi.findChild(QTabBar)  # the index is computed anew each time: it must exist
    i = {"current": bar.currentIndex(), "first": 0, "last": bar.count() - 1}[pick]
    bar.tabCloseRequested.emit(i); settle()
    check("the close button of a tab")
    fill(3)
print("1 After closing an image the next tab always fills the area")

# switched off and on again: the current image fills the area again
w.set_tab_mode(False); settle()
w.mdi.currentSubWindow().showNormal(); settle()
w.set_tab_mode(True); settle()
check("tabs switched on again")
print("2 Switching tabs back on")
print("OK")
