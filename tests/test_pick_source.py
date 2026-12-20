"""Pick and Move keep pixels that go past the canvas edge: moving or scaling back restores them.
QT_QPA_PLATFORM=offscreen .venv/bin/python tests/test_pick_source.py"""
import os
import sys
import tempfile
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np  # noqa: E402
from PySide6.QtCore import QEvent, QPointF, Qt  # noqa: E402
from PySide6.QtGui import QColor, QMouseEvent, QPainter  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

app = QApplication(sys.argv)
from pixelpickle import imageops as ops  # noqa: E402
from pixelpickle.document import Document, Layer  # noqa: E402
from pixelpickle.mainwindow import MainWindow  # noqa: E402

L = Qt.MouseButton.LeftButton
w = MainWindow(); w.show()
d = Document(200, 120, QColor(255, 255, 255)); cv = w.add_document(d).canvas; app.processEvents()
cv.zoom, cv.ox, cv.oy = 1, 0, 0


def ev(t, pos=QPointF(0, 0), mods=Qt.KeyboardModifier.NoModifier):
    return QMouseEvent(t, pos, pos, L, L if t != QEvent.Type.MouseButtonRelease else Qt.MouseButton.NoButton, mods)


def stroke(tool, a, b):
    tool.press(cv, QPointF(*a), ev(QEvent.Type.MouseButtonPress))
    tool.move(cv, QPointF(*b), ev(QEvent.Type.MouseMove))
    tool.release(cv, QPointF(*b), ev(QEvent.Type.MouseButtonRelease))
    app.processEvents()


rng = np.random.default_rng(3)
lay = Layer("foto", ops.rgba_to_qimage(np.dstack([rng.integers(0, 256, (120, 200, 3)), np.full((120, 200), 255)])))
d.add_layer(lay)
orig = ops.qimage_to_rgba(lay.image)
pick = w.tools[0xd011]; w.select_tool(pick); app.processEvents()

# move far to the right (most of it past the edge) and back: everything is there again
stroke(pick, (100, 60), (250, 60))
assert ops.qimage_to_rgba(d.layer().image)[:, :150, 3].max() == 0
stroke(pick, (180, 60), (30, 60))
assert np.array_equal(ops.qimage_to_rgba(d.layer().image), orig), "move back"

# scale down to half via the bottom-right corner and back up: the edges are back, not cut off
pick._stale = True; cv.update(); app.processEvents()
pick._handles(cv)
stroke(pick, (199, 119), (99, 59))
small = ops.qimage_to_rgba(d.layer().image)
assert small[70:, :, 3].max() == 0 and small[:, 110:, 3].max() == 0, "scaled down"
pick._handles(cv)
box = pick._bbox(d)
stroke(pick, (box.right(), box.bottom()), (box.right() * 2, box.bottom() * 2))
big = ops.qimage_to_rgba(d.layer().image)
assert big[..., 3].min() == 255, "scaled back: no cut-off edges"
assert np.abs(big.astype(int) - orig).mean() < 2, np.abs(big.astype(int) - orig).mean()

# painting on the layer makes the result the new original
p = QPainter(d.layer().image); p.fillRect(0, 0, 10, 10, QColor(0, 0, 0)); p.end()
from pixelpickle.document import layer_source  # noqa: E402
src, T = layer_source(d.layer())
assert T.isIdentity() and src.pixelColor(5, 5) == QColor(0, 0, 0)

# Move tool: past the edge and back
mv = w.tools[0xd006] if 0xd006 in w.tools else next(t for t in w.tools.values() if type(t).__name__ == "MoveTool")
w.select_tool(mv); app.processEvents()
before = ops.qimage_to_rgba(d.layer().image)
stroke(mv, (50, 50), (50, -60))
stroke(mv, (50, 50), (50, 160))
assert np.array_equal(ops.qimage_to_rgba(d.layer().image), before), "move tool back"

# undo still gives the earlier pixels
d.undo()
assert ops.qimage_to_rgba(d.layer().image)[100:, :, 3].max() == 0
# paste a larger image as a new layer: nothing is cut off, the Pick frame covers the whole pasted image
big_img = ops.rgba_to_qimage(np.dstack([rng.integers(0, 256, (300, 400, 3)), np.full((300, 400), 255)]))
QApplication.clipboard().setImage(big_img)
w.paste_new_layer(); app.processEvents()
w.select_tool(pick); pick._stale = True; pick._handles(cv)
box = pick._bbox(d)
assert (box.x(), box.y(), box.width(), box.height()) == (-100, -90, 400, 300), box
# move the pasted layer so its far corner comes into view: the pixels there are the pasted ones
stroke(pick, (100, 60), (-100, -90))  # layer now starts at (-300, -240)
got = ops.qimage_to_rgba(d.layer().image)
want = ops.qimage_to_rgba(big_img)
assert np.array_equal(got[:60, :100], want[240:300, 300:400]), "far corner of the pasted image"
assert got[60:, :, 3].max() == 0 and got[:, 100:, 3].max() == 0
print("pick/move keep pixels past the canvas edge ok")
